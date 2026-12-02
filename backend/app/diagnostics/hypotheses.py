"""Формирование 3–5 профессиональных гипотез по результатам диагностики.

Алгоритм прозрачен и объясним:
1. Для каждой профессии считаются компоненты соответствия (интересы RIASEC, типы Климова,
   сильные предметы, сигналы из свободного текста, востребованность, доступность возможностей рядом).
2. Итоговый балл — взвешенная сумма доступных компонент.
3. Из лучших кандидатов отбираются разнообразные гипотезы (MMR), чтобы не было пяти вариантов
   одной и той же профессии.
"""

import math
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.ai.embeddings import Embedder, cosine, get_embedder
from app.ai.index import profession_text, skill_text
from app.ai.nlp import Signal, extract_signals
from app.models.graph import (
    Opportunity,
    Profession,
    PublicationStatus,
    Skill,
    Stage,
    profession_skills,
)

WEIGHTS: dict[str, float] = {
    "riasec": 0.35,
    "klimov": 0.20,
    "subjects": 0.15,
    "text": 0.15,
    "demand": 0.07,
    "access": 0.08,
}
MIN_HYPOTHESES, MAX_HYPOTHESES = 3, 5
MMR_LAMBDA = 0.9

RIASEC_LABELS = {
    0: "практическая работа с техникой и руками",
    1: "исследования и решение сложных задач",
    2: "творчество",
    3: "помощь людям и общение",
    4: "лидерство и предпринимательство",
    5: "порядок, точность и работа с данными",
}
KLIMOV_LABELS = {
    0: "природа",
    1: "техника",
    2: "люди",
    3: "знаки и данные",
    4: "художественные образы",
}


@dataclass
class StudentProfile:
    riasec: list[float] | None = None
    klimov: list[float] | None = None
    strong_subjects: list[str] = field(default_factory=list)
    interests_text: str | None = None
    municipality: str | None = None  # id муниципалитета
    grade: int | None = None


@dataclass
class Candidate:
    profession: Profession
    components: dict[str, float]
    score: float
    signals: list[Signal] = field(default_factory=list)


@dataclass
class HypothesisDraft:
    profession: Profession
    rank: int
    score: float
    confidence: float
    components: dict[str, float]
    signals: list[Signal]


def centered_similarity(a: list[float], b: list[float]) -> float:
    """Косинус центрированных профилей в шкале 0..1 — сравнивает «форму» интересов, а не их уровень."""
    ma, mb = sum(a) / len(a), sum(b) / len(b)
    ca, cb = [x - ma for x in a], [x - mb for x in b]
    if not any(ca) or not any(cb):
        return 0.5
    return (cosine(ca, cb) + 1) / 2


def subject_match(strong: list[str], required: list[str]) -> float:
    """Симметричное совпадение предметов (мера Дайса).

    Только «покрытие» профессии предметами ученика завышает профессии с одним профильным
    предметом: физики хватает и сварщику, и пилоту. Мера Дайса учитывает и то, сколько сильных
    предметов ученика профессия задействует.
    """
    common = len(set(strong) & set(required))
    return 2 * common / (len(set(strong)) + len(set(required)))


def _vec(v: object) -> list[float] | None:
    """pgvector возвращает numpy-массив: приводим к списку, None оставляем как есть."""
    return None if v is None else [float(x) for x in v]  # type: ignore[attr-defined]


def _access_scores(db: Session, profile: StudentProfile) -> dict[str, float]:
    """Доля стадий «узнать / попробовать / углубиться», доступных рядом с учеником или онлайн."""
    q = select(Opportunity).where(
        Opportunity.status == PublicationStatus.PUBLISHED, Opportunity.valid_until >= date.today()
    )
    if profile.grade:
        q = q.where(Opportunity.grade_min <= profile.grade, Opportunity.grade_max >= profile.grade)
    stages: dict[str, set[Stage]] = defaultdict(set)
    for opp in db.scalars(q.options(selectinload(Opportunity.professions))):
        near = opp.online or profile.municipality in (None, opp.municipality_id)
        if near and opp.stage in (Stage.DISCOVER, Stage.TRY, Stage.DEEPEN):
            for p in opp.professions:
                stages[p.id].add(opp.stage)
    return {pid: len(s) / 3 for pid, s in stages.items()}


def score_professions(
    db: Session, profile: StudentProfile, embedder: Embedder | None = None
) -> list[Candidate]:
    embedder = embedder or get_embedder()
    professions = list(db.scalars(select(Profession).options(selectinload(Profession.skills))))
    weights: dict[str, dict[str, float]] = defaultdict(dict)
    for pid, sid, w in db.execute(select(profession_skills)):
        weights[pid][sid] = w

    signals: list[Signal] = []
    if profile.interests_text and profile.interests_text.strip():
        skills = list(db.scalars(select(Skill)))
        targets = [
            (f"skill:{s.id}", s.name, _vec(s.embedding) or embedder.embed([skill_text(s)])[0])
            for s in skills
        ]
        targets += [
            (
                f"profession:{p.id}",
                p.name,
                _vec(p.embedding) or embedder.embed([profession_text(p)])[0],
            )
            for p in professions
        ]
        threshold = 0.45 if embedder.name == "fastembed" else 0.2
        signals = extract_signals(profile.interests_text, targets, embedder, threshold=threshold)

    access = _access_scores(db, profile)
    candidates: list[Candidate] = []
    for p in professions:
        comps: dict[str, float] = {}
        if profile.riasec:
            comps["riasec"] = centered_similarity(profile.riasec, p.riasec)
        if profile.klimov:
            comps["klimov"] = centered_similarity(profile.klimov, p.klimov)
        if profile.strong_subjects and p.subjects:
            comps["subjects"] = subject_match(profile.strong_subjects, p.subjects)
        related: list[Signal] = []
        if signals:
            raw = 0.0
            for sig in signals:
                kind, tid = sig.target_id.split(":", 1)
                rel = 1.0 if kind == "profession" and tid == p.id else weights[p.id].get(tid, 0.0)
                if rel:
                    raw += sig.polarity * sig.similarity * rel
                    related.append(sig)
            comps["text"] = (math.tanh(3 * raw) + 1) / 2
        comps["demand"] = p.demand
        comps["access"] = access.get(p.id, 0.0)

        total_w = sum(WEIGHTS[k] for k in comps)
        score = sum(WEIGHTS[k] * v for k, v in comps.items()) / total_w
        candidates.append(
            Candidate(p, {k: round(v, 3) for k, v in comps.items()}, round(score, 4), related)
        )
    candidates.sort(key=lambda c: c.score, reverse=True)
    return candidates


def _profession_similarity(a: Profession, b: Profession) -> float:
    same_sector = 1.0 if a.sector == b.sector else 0.0
    return 0.4 * same_sector + 0.6 * centered_similarity(a.riasec, b.riasec)


def select_diverse(candidates: list[Candidate]) -> list[Candidate]:
    """MMR: баланс между соответствием и разнообразием. Количество 3–5 зависит от разрыва баллов."""
    if not candidates:
        return []
    pool = candidates[:15]
    top = pool[0].score
    target = sum(c.score >= top * 0.85 for c in pool)
    k = max(MIN_HYPOTHESES, min(MAX_HYPOTHESES, target))
    chosen = [pool[0]]
    rest = pool[1:]
    while rest and len(chosen) < k:
        best = max(
            rest,
            key=lambda c: (
                MMR_LAMBDA * c.score
                - (1 - MMR_LAMBDA)
                * max(_profession_similarity(c.profession, s.profession) for s in chosen)
            ),
        )
        chosen.append(best)
        rest.remove(best)
    return chosen


def initial_confidence(score: float) -> float:
    """Стартовая уверенность в гипотезе до проверки практикой: 0.3–0.7, не больше."""
    return round(0.3 + 0.4 * max(0.0, min(1.0, (score - 0.45) / 0.5)), 2)


def build_hypotheses(
    db: Session, profile: StudentProfile, embedder: Embedder | None = None
) -> list[HypothesisDraft]:
    if not (profile.riasec or profile.klimov or profile.strong_subjects or profile.interests_text):
        raise ValueError("Диагностика пустая: нужны интересы, предметы или описание увлечений")
    chosen = select_diverse(score_professions(db, profile, embedder))
    return [
        HypothesisDraft(
            profession=c.profession,
            rank=i + 1,
            score=c.score,
            confidence=initial_confidence(c.score),
            components=c.components,
            signals=c.signals,
        )
        for i, c in enumerate(chosen)
    ]
