"""Связь найденного события с профессиями графа.

Два сигнала: семантическая близость текста к профессиям (эмбеддинги) и ключевые слова
навыков («квадрокоптер» → авиационная техника → авиатехник, пилот). Ключевые слова
страхуют от слабых эмбеддингов и делают привязку объяснимой.
"""

import re
from collections import defaultdict

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.graph import Skill, profession_skills


def _stem(word: str) -> str:
    word = word.lower()
    return word[: max(4, len(word) - 2)] if len(word) > 5 else word


def skill_hits(db: Session, text: str) -> dict[str, str]:
    """Навыки, ключевые слова которых встречаются в тексте: {skill_id: найденное слово}."""
    low = text.lower()
    hits: dict[str, str] = {}
    for skill in db.scalars(select(Skill)):
        for kw in skill.keywords or []:
            if m := re.search(r"(?<!\w)" + re.escape(_stem(kw)) + r"\w*", low):
                hits[skill.id] = m.group(0)
                break
    return hits


def link_professions(
    db: Session, text: str, semantic: list[tuple[str, str, float]], k: int = 3
) -> list[str]:
    votes: dict[str, float] = defaultdict(float)
    hits = skill_hits(db, text)
    if hits:
        rows = db.execute(
            select(profession_skills).where(profession_skills.c.skill_id.in_(list(hits)))
        )
        for pid, _sid, weight in rows:
            votes[pid] += weight
    top_vote = max(votes.values(), default=0.0)
    top_sim = max((s for _, _, s in semantic), default=0.0)
    scores: dict[str, float] = defaultdict(float)
    for pid, value in votes.items():
        scores[pid] += 0.6 * value / top_vote
    for pid, _name, sim in semantic:
        scores[pid] += 0.4 * sim / top_sim if top_sim else 0.0
    ranked = sorted(scores.items(), key=lambda x: -x[1])
    best = ranked[0][1] if ranked else 0.0
    return [pid for pid, s in ranked[:k] if s >= 0.5 * best]
