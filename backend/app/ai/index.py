"""Индексация графа: эмбеддинги навыков, профессий и возможностей для семантического поиска."""

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.ai.embeddings import Embedder, get_embedder
from app.models.graph import Opportunity, Profession, Skill


def profession_text(p: Profession) -> str:
    skills = ", ".join(s.name for s in p.skills)
    return f"{p.name}. {p.sector}. {p.description} Навыки: {skills}"


def opportunity_text(o: Opportunity) -> str:
    return f"{o.title}. {o.description} {o.organization.short_name}, {o.municipality.name}"


def skill_text(s: Skill) -> str:
    return f"{s.name}: {', '.join(s.keywords)}" if s.keywords else s.name


def index_graph(db: Session, embedder: Embedder | None = None) -> int:
    embedder = embedder or get_embedder()
    skills = list(db.scalars(select(Skill)))
    profs = list(db.scalars(select(Profession).options(selectinload(Profession.skills))))
    opps = list(
        db.scalars(
            select(Opportunity).options(
                selectinload(Opportunity.organization), selectinload(Opportunity.municipality)
            )
        )
    )
    for obj, vec in zip(skills, embedder.embed([skill_text(s) for s in skills]), strict=True):
        obj.embedding = vec
    for prof, vec in zip(profs, embedder.embed([profession_text(p) for p in profs]), strict=True):
        prof.embedding = vec
    for opp, vec in zip(opps, embedder.embed([opportunity_text(o) for o in opps]), strict=True):
        opp.embedding = vec
    db.flush()
    return len(skills) + len(profs) + len(opps)
