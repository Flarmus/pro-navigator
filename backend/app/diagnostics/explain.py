"""Объяснения гипотез: «почему подходит», «что может не понравиться», «как проверить».

Сначала собираются факты из данных (RAG-контекст): совпавшие интересы, предметы, сигналы
из текста, ближайшие пробы. LLM формулирует объяснение только по этим фактам. Если LLM
недоступна или ответ не прошёл проверку, используется шаблон по тем же фактам.
"""

import json
from dataclasses import dataclass
from datetime import date
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.llm import complete_json
from app.diagnostics.hypotheses import (
    KLIMOV_LABELS,
    RIASEC_LABELS,
    HypothesisDraft,
    StudentProfile,
)
from app.models.graph import Opportunity, Profession, PublicationStatus, Skill, Stage

SYSTEM_PROMPT = """Ты — профориентолог, который объясняет школьнику 8–11 класса результаты диагностики.
Пиши по-русски, на «ты», дружелюбно и конкретно, без канцелярита и без обещаний.
Используй ТОЛЬКО факты из переданного контекста. Не придумывай организации, события, цифры.
Гипотеза — это предположение, которое школьник проверит на практике, а не приговор.
Верни строго JSON: {"items": [{"profession_id": str, "why": str, "risks": str, "how_to_check": [str, str]}]}
- why: 1–2 предложения, почему профессия может подойти, со ссылкой на факты;
- risks: 1 предложение, что может не понравиться;
- how_to_check: 2–3 конкретных действия, опираясь на пробы из контекста."""


@dataclass
class Facts:
    profession_id: str
    profession: str
    description: str
    matched_interests: list[str]
    weak_interests: list[str]
    matched_subjects: list[str]
    liked: list[str]
    disliked: list[str]
    trials: list[str]


def _top_dims(
    student: list[float] | None, prof: list[float], labels: dict[int, str]
) -> tuple[list[str], list[str]]:
    if not student:
        return [], []
    matched = [
        labels[i]
        for i, (s, p) in enumerate(zip(student, prof, strict=True))
        if s >= 0.55 and p >= 0.6
    ]
    weak = [
        labels[i]
        for i, (s, p) in enumerate(zip(student, prof, strict=True))
        if s < 0.35 and p >= 0.7
    ]
    return matched, weak


def collect_facts(
    db: Session, profile: StudentProfile, drafts: list[HypothesisDraft]
) -> list[Facts]:
    skill_names = {sid: name for sid, name in db.execute(select(Skill.id, Skill.name)).all()}
    facts = []
    for d in drafts:
        p = d.profession
        m1, w1 = _top_dims(profile.riasec, p.riasec, RIASEC_LABELS)
        m2, w2 = _top_dims(profile.klimov, p.klimov, KLIMOV_LABELS)
        trials_q = (
            select(Opportunity.title)
            .where(
                Opportunity.professions.any(Profession.id == p.id),
                Opportunity.stage == Stage.TRY,
                Opportunity.status == PublicationStatus.PUBLISHED,
                Opportunity.valid_until >= date.today(),
            )
            .order_by((Opportunity.municipality_id == (profile.municipality or "")).desc())
            .limit(2)
        )
        facts.append(
            Facts(
                profession_id=p.id,
                profession=p.name,
                description=p.description,
                matched_interests=m1 + [f"сфера «человек — {x}»" for x in m2],
                weak_interests=w1 + [f"сфера «человек — {x}»" for x in w2],
                matched_subjects=[
                    skill_names.get(s, s) for s in profile.strong_subjects if s in p.subjects
                ],
                liked=sorted({f"«{s.phrase}»" for s in d.signals if s.polarity > 0}),
                disliked=sorted({f"«{s.phrase}»" for s in d.signals if s.polarity < 0}),
                trials=list(db.scalars(trials_q)),
            )
        )
    return facts


def template_explanation(f: Facts) -> dict[str, Any]:
    reasons = []
    if f.matched_interests:
        reasons.append("тебе близки " + ", ".join(f.matched_interests[:2]))
    if f.matched_subjects:
        reasons.append("сильные предметы — " + ", ".join(f.matched_subjects[:3]).lower())
    if f.liked:
        reasons.append("ты сам(а) написал(а): " + ", ".join(f.liked[:2]))
    why = (
        f"Профессия может подойти: {'; '.join(reasons)}."
        if reasons
        else "Профиль интересов в целом похож на профиль этой профессии."
    )
    if f.disliked:
        risks = f"Ты упоминал(а), что тебе не нравится {', '.join(f.disliked[:2])} — проверь, насколько это есть в работе."
    elif f.weak_interests:
        risks = f"В работе много того, что сейчас тебе не очень близко: {', '.join(f.weak_interests[:2])}."
    else:
        risks = "Реальная работа может отличаться от ожиданий — это и стоит проверить на практике."
    checks = [f"Запишись: {t} — и после отметь, было ли интересно" for t in f.trials[:2]]
    checks.append(
        "Поговори с человеком, который работает по этой профессии, о его обычном рабочем дне"
    )
    return {"why": why, "risks": risks, "how_to_check": checks[:3]}


def _valid_item(item: Any) -> bool:
    return (
        isinstance(item, dict)
        and isinstance(item.get("why"), str)
        and 10 <= len(item["why"]) <= 600
        and isinstance(item.get("risks"), str)
        and isinstance(item.get("how_to_check"), list)
        and 1 <= len(item["how_to_check"]) <= 4
        and all(isinstance(x, str) and x for x in item["how_to_check"])
    )


def explain(
    db: Session, profile: StudentProfile, drafts: list[HypothesisDraft]
) -> list[tuple[dict[str, Any], str]]:
    """Возвращает (объяснение, источник) для каждой гипотезы в порядке drafts."""
    facts = collect_facts(db, profile, drafts)
    context = json.dumps([f.__dict__ for f in facts], ensure_ascii=False, indent=1)
    result = complete_json(db, SYSTEM_PROMPT, f"Контекст по гипотезам школьника:\n{context}")
    by_id: dict[str, dict[str, Any]] = {}
    if result is not None:
        items = result.data.get("items", [])
        if isinstance(items, list):
            known = {f.profession_id for f in facts}
            by_id = {
                it["profession_id"]: it
                for it in items
                if isinstance(it, dict) and it.get("profession_id") in known and _valid_item(it)
            }
    out = []
    for f in facts:
        if f.profession_id in by_id:
            it = by_id[f.profession_id]
            out.append(
                (
                    {
                        "why": it["why"],
                        "risks": it["risks"],
                        "how_to_check": it["how_to_check"][:3],
                    },
                    f"llm:{result.model}" if result else "template",
                )
            )
        else:
            out.append((template_explanation(f), "template"))
    return out
