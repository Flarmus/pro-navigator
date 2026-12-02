"""Офлайн-оценка качества ИИ-компонент на размеченных синтетических данных.

Три блока, по одному на каждую ИИ-часть продукта:

* **гипотезы** — попадают ли 3–5 гипотез в профессии, которые эксперт счёл бы разумными
  (hit@1, precision@k), и насколько они разнообразны по отраслям;
* **поиск ассистента** — находит ли гибридный поиск (векторы + полнотекст + рёбра графа)
  нужную профессию (recall@3, MRR) и относятся ли найденные события к теме вопроса;
* **маршруты** — покрывают ли они все стадии, разнообразны ли по организациям, доступны ли
  ученику по месту и классу.

Абляция показывает вклад каждой компоненты скоринга гипотез: метрика пересчитывается
с обнулённым весом одной компоненты.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path
from statistics import mean
from typing import Any

import yaml
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.embeddings import Embedder, get_embedder
from app.assistant.rag import retrieve
from app.diagnostics import hypotheses as hyp
from app.diagnostics.questionnaire import score_answers
from app.models.graph import Municipality, Opportunity, opportunity_professions
from app.models.journey import StepKind
from app.planning.route import NEAR_KM, STAGE_ORDER, StudentContext, distance_km, plan_steps

MMR_GRID = (0.8, 0.85, 0.9, 0.95, 1.0)
DATA = Path(__file__).resolve().parents[2] / "data" / "eval"


@dataclass
class Persona:
    id: str
    grade: int
    municipality: str
    answers: list[str]
    subjects: list[str]
    text: str
    relevant: list[str]
    partly: list[str] = field(default_factory=list)

    def profile(self, *, text: bool = True, test: bool = True) -> hyp.StudentProfile:
        riasec = klimov = None
        if test and self.answers:
            given = {q: 2 for q in self.answers} | {q: 1 for q in self.partly}
            riasec, klimov = score_answers(given)
        return hyp.StudentProfile(
            riasec=riasec,
            klimov=klimov,
            strong_subjects=self.subjects if test else [],
            interests_text=(self.text or None) if text else None,
            municipality=self.municipality,
            grade=self.grade,
        )


def load_personas() -> list[Persona]:
    return [Persona(**p) for p in yaml.safe_load((DATA / "personas.yaml").read_text("utf-8"))]


def load_questions() -> list[dict[str, Any]]:
    data: list[dict[str, Any]] = yaml.safe_load((DATA / "questions.yaml").read_text("utf-8"))
    return data


@contextmanager
def without(component: str | None) -> Iterator[None]:
    """Временно обнуляет вес одной компоненты скоринга (для абляции)."""
    saved = dict(hyp.WEIGHTS)
    if component:
        hyp.WEIGHTS[component] = 0.0
    try:
        yield
    finally:
        hyp.WEIGHTS.clear()
        hyp.WEIGHTS.update(saved)


@dataclass
class HypothesisScore:
    persona: str
    chosen: list[str]
    hit1: float
    precision: float
    sectors: float


def eval_hypotheses(
    db: Session,
    personas: list[Persona],
    embedder: Embedder,
    *,
    text: bool = True,
    test: bool = True,
) -> list[HypothesisScore]:
    rows = []
    for p in personas:
        profile = p.profile(text=text, test=test)
        if not (profile.riasec or profile.strong_subjects or profile.interests_text):
            continue
        drafts = hyp.build_hypotheses(db, profile, embedder)
        chosen = [d.profession.id for d in drafts]
        good = [c in p.relevant for c in chosen]
        rows.append(
            HypothesisScore(
                persona=p.id,
                chosen=chosen,
                hit1=float(good[0]),
                precision=sum(good) / len(good),
                sectors=len({d.profession.sector for d in drafts}) / len(drafts),
            )
        )
    return rows


@dataclass
class RetrievalScore:
    question: str
    found: list[str]
    recall3: float
    rr: float
    opp_precision: float | None


def eval_retrieval(
    db: Session, questions: list[dict[str, Any]], embedder: Embedder
) -> list[RetrievalScore]:
    rows = []
    for item in questions:
        expected = set(item["expected"])
        sources = retrieve(db, item["q"], embedder)
        found = [s.id for s in sources if s.kind == "profession"]
        rank = next((i for i, pid in enumerate(found, 1) if pid in expected), None)
        opp_ids = [s.id for s in sources if s.kind == "opportunity"]
        opp_precision = None
        if opp_ids:
            linked = set(
                db.scalars(
                    select(opportunity_professions.c.opportunity_id).where(
                        opportunity_professions.c.opportunity_id.in_(opp_ids),
                        opportunity_professions.c.profession_id.in_(expected),
                    )
                )
            )
            opp_precision = len(linked) / len(opp_ids)
        rows.append(
            RetrievalScore(
                question=item["q"],
                found=found,
                recall3=float(rank is not None and rank <= 3),
                rr=1 / rank if rank else 0.0,
                opp_precision=opp_precision,
            )
        )
    return rows


@dataclass
class RouteScore:
    persona: str
    profession: str
    stages: float
    org_diversity: float
    nearby: float
    grade_ok: float


def eval_routes(db: Session, personas: list[Persona], embedder: Embedder) -> list[RouteScore]:
    rows = []
    today = date.today()
    for p in personas:
        home = db.get(Municipality, p.municipality)
        ctx = StudentContext(grade=p.grade, home=home, today=today)
        drafts = hyp.build_hypotheses(db, p.profile(), embedder)
        for d in drafts:
            steps = plan_steps(db, d.profession.id, ctx)
            opp_steps = [s for s in steps if s.kind is StepKind.OPPORTUNITY]
            opps = [db.get(Opportunity, s.opportunity_id) for s in opp_steps]
            live = [o for o in opps if o is not None]
            covered = {s.stage for s in steps}
            near = [
                o.online
                or home is None
                or o.municipality_id == home.id
                or distance_km(home, o.municipality) <= NEAR_KM
                for o in live
            ]
            rows.append(
                RouteScore(
                    persona=p.id,
                    profession=d.profession.id,
                    stages=len(covered & set(STAGE_ORDER)) / len(STAGE_ORDER),
                    org_diversity=(len({o.organization_id for o in live}) / len(live))
                    if live
                    else 0.0,
                    nearby=mean(near) if near else 0.0,
                    grade_ok=mean(o.grade_min <= p.grade <= o.grade_max for o in live)
                    if live
                    else 1.0,
                )
            )
    return rows


@dataclass
class Report:
    embedder: str
    hypotheses: list[HypothesisScore]
    retrieval: list[RetrievalScore]
    routes: list[RouteScore]
    modes: dict[str, dict[str, float]]
    ablation: dict[str, float]
    mmr: dict[float, tuple[float, float]]

    def summary(self) -> dict[str, float]:
        opp = [r.opp_precision for r in self.retrieval if r.opp_precision is not None]
        return {
            "hypotheses.hit@1": mean(r.hit1 for r in self.hypotheses),
            "hypotheses.precision@k": mean(r.precision for r in self.hypotheses),
            "hypotheses.sector_diversity": mean(r.sectors for r in self.hypotheses),
            "retrieval.recall@3": mean(r.recall3 for r in self.retrieval),
            "retrieval.mrr": mean(r.rr for r in self.retrieval),
            "retrieval.opportunity_precision": mean(opp) if opp else 0.0,
            "routes.stage_coverage": mean(r.stages for r in self.routes),
            "routes.org_diversity": mean(r.org_diversity for r in self.routes),
            "routes.nearby_share": mean(r.nearby for r in self.routes),
            "routes.grade_fit": mean(r.grade_ok for r in self.routes),
        }


def _agg(rows: list[HypothesisScore]) -> dict[str, float]:
    return {
        "hit@1": mean(r.hit1 for r in rows),
        "precision@k": mean(r.precision for r in rows),
        "n": len(rows),
    }


def run(db: Session, embedder: Embedder | None = None) -> Report:
    embedder = embedder or get_embedder()
    personas = load_personas()
    full = eval_hypotheses(db, personas, embedder)
    modes = {
        "тест + предметы + текст": _agg(full),
        "только тест и предметы": _agg(eval_hypotheses(db, personas, embedder, text=False)),
        "только текст (NLP)": _agg(eval_hypotheses(db, personas, embedder, test=False)),
    }
    ablation = {}
    for comp in hyp.WEIGHTS:
        with without(comp):
            rows = eval_hypotheses(db, personas, embedder)
        ablation[comp] = mean(r.precision for r in rows)
    mmr = {}
    current = hyp.MMR_LAMBDA
    try:
        for lam in MMR_GRID:
            hyp.MMR_LAMBDA = lam
            rows = eval_hypotheses(db, personas, embedder)
            mmr[lam] = (mean(r.precision for r in rows), mean(r.sectors for r in rows))
    finally:
        hyp.MMR_LAMBDA = current
    return Report(
        embedder=embedder.name,
        mmr=mmr,
        hypotheses=full,
        retrieval=eval_retrieval(db, load_questions(), embedder),
        routes=eval_routes(db, personas, embedder),
        modes=modes,
        ablation=ablation,
    )


def _pct(x: float) -> str:
    return f"{round(x * 100)}%"


def to_markdown(report: Report, names: dict[str, str]) -> str:
    s = report.summary()
    full = s["hypotheses.precision@k"]
    lines = [
        "# Оценка качества ИИ",
        "",
        f"Эмбеддер: `{report.embedder}`. Отчёт формируется командой `make eval`, а тест "
        "`test_eval.py` не даёт метрикам опуститься ниже порога.",
        "",
        "Данные: 20 синтетических портретов школьников (`backend/data/eval/personas.yaml`) "
        "и 20 вопросов к ассистенту (`questions.yaml`). Разметку «какие профессии разумны» "
        "сделал автор прототипа, поэтому метрики показывают согласованность системы со "
        "здравым смыслом, а не валидность методики. Реальную разметку нужно получить "
        "от профориентологов.",
        "",
        "* **hit@1** — первая гипотеза релевантна; **precision@k** — доля релевантных среди 3–5;",
        "* **recall@3 / MRR** — нужная профессия среди источников ассистента и её позиция;",
        "* **opportunity_precision** — доля найденных событий, связанных в графе с темой вопроса;",
        "* **stage_coverage** — доля стадий маршрута (узнать → работодатель) с хотя бы одним шагом;",
        "* **nearby_share** — доля событий онлайн или не дальше 60 км от дома;",
        "* **grade_fit** — доля событий, подходящих ученику по классу.",
        "",
        "## Сводка",
        "",
        "| Метрика | Значение |",
        "|---|---|",
        *(f"| {k} | {_pct(v)} |" for k, v in s.items()),
        "",
        "## Гипотезы: какие данные важны",
        "",
        "| Входные данные | hit@1 | precision@k | портретов |",
        "|---|---|---|---|",
        *(
            f"| {m} | {_pct(v['hit@1'])} | {_pct(v['precision@k'])} | {int(v['n'])} |"
            for m, v in report.modes.items()
        ),
        "",
        "## Абляция компонент скоринга",
        "",
        "Precision@k, если обнулить вес одной компоненты.",
        "",
        "| Без компоненты | precision@k | Δ |",
        "|---|---|---|",
        *(
            f"| {c} | {_pct(v)} | {round((v - full) * 100):+d} п.п. |"
            for c, v in report.ablation.items()
        ),
        "",
        "## Разнообразие против точности",
        "",
        "MMR отбирает гипотезы с учётом того, насколько они похожи между собой. "
        "λ = 1 — только соответствие ученику, меньше — больше разных отраслей.",
        "",
        "| λ | precision@k | разнообразие отраслей |",
        "|---|---|---|",
        *(
            f"| {lam}{' (текущее)' if lam == hyp.MMR_LAMBDA else ''} | {_pct(p)} | {_pct(d)} |"
            for lam, (p, d) in report.mmr.items()
        ),
        "",
        "## Гипотезы по портретам",
        "",
        "| Портрет | Гипотезы (✓ — релевантна) | precision |",
        "|---|---|---|",
    ]
    personas = {p.id: p for p in load_personas()}
    for r in report.hypotheses:
        rel = set(personas[r.persona].relevant)
        chosen = ", ".join(f"{names.get(c, c)}{' ✓' if c in rel else ''}" for c in r.chosen)
        lines.append(f"| {r.persona} | {chosen} | {_pct(r.precision)} |")
    lines += [
        "",
        "## Поиск ассистента",
        "",
        "| Вопрос | Найденные профессии | ранг нужной |",
        "|---|---|---|",
    ]
    for q in report.retrieval:
        rank = round(1 / q.rr) if q.rr else "—"
        lines.append(f"| {q.question} | {', '.join(names.get(f, f) for f in q.found)} | {rank} |")
    lines.append("")
    return "\n".join(lines)
