from dataclasses import asdict
from datetime import date

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.api.deps import DbSession
from app.graph.quality import check_graph
from app.models.graph import (
    EducationProgram,
    Municipality,
    Opportunity,
    OpportunityFormat,
    Profession,
    PublicationStatus,
    Stage,
    program_professions,
)
from app.schemas.graph import (
    IssueOut,
    MunicipalityOut,
    NetworkEdge,
    NetworkNode,
    NetworkOut,
    OpportunityOut,
    ProfessionBrief,
    ProfessionOut,
    ProgramOut,
    QualityOut,
)

router = APIRouter(prefix="/graph", tags=["graph"])

_OPP_LOAD = (
    selectinload(Opportunity.organization),
    selectinload(Opportunity.municipality),
    selectinload(Opportunity.professions),
    selectinload(Opportunity.skills),
)


@router.get("/municipalities", response_model=list[MunicipalityOut])
def municipalities(db: DbSession) -> list[Municipality]:
    return list(db.scalars(select(Municipality).order_by(Municipality.name)))


@router.get("/professions", response_model=list[ProfessionBrief])
def professions(db: DbSession) -> list[Profession]:
    return list(db.scalars(select(Profession).order_by(Profession.name)))


@router.get("/professions/{profession_id}", response_model=ProfessionOut)
def profession(profession_id: str, db: DbSession) -> Profession:
    prof = db.scalar(
        select(Profession)
        .where(Profession.id == profession_id)
        .options(selectinload(Profession.skills), selectinload(Profession.employers))
    )
    if prof is None:
        raise HTTPException(404, "Профессия не найдена")
    return prof


@router.get("/professions/{profession_id}/programs", response_model=list[ProgramOut])
def profession_programs(profession_id: str, db: DbSession) -> list[EducationProgram]:
    return list(
        db.scalars(
            select(EducationProgram)
            .join(program_professions, program_professions.c.program_id == EducationProgram.id)
            .where(program_professions.c.profession_id == profession_id)
            .options(selectinload(EducationProgram.organization))
        )
    )


@router.get("/opportunities", response_model=list[OpportunityOut])
def opportunities(
    db: DbSession,
    profession: str | None = None,
    municipality: str | None = None,
    stage: Stage | None = None,
    format: OpportunityFormat | None = None,
    grade: int | None = Query(default=None, ge=1, le=11),
    limit: int = Query(default=50, le=200),
) -> list[Opportunity]:
    q = (
        select(Opportunity)
        .where(
            Opportunity.status == PublicationStatus.PUBLISHED,
            Opportunity.valid_until >= date.today(),
        )
        .options(*_OPP_LOAD)
        .order_by(Opportunity.starts_on)
        .limit(limit)
    )
    if profession:
        q = q.where(Opportunity.professions.any(Profession.id == profession))
    if municipality:
        q = q.where((Opportunity.municipality_id == municipality) | Opportunity.online)
    if stage:
        q = q.where(Opportunity.stage == stage)
    if format:
        q = q.where(Opportunity.format == format)
    if grade:
        q = q.where(Opportunity.grade_min <= grade, Opportunity.grade_max >= grade)
    return list(db.scalars(q))


@router.get("/quality", response_model=QualityOut)
def quality(db: DbSession) -> QualityOut:
    r = check_graph(db)
    return QualityOut(
        ok=r.ok,
        errors=r.errors,
        warnings=r.warnings,
        counts=r.counts,
        coverage=r.coverage,
        issues=[IssueOut(**asdict(i)) for i in r.issues],
    )


@router.get("/network", response_model=NetworkOut)
def network(db: DbSession, profession: str | None = None) -> NetworkOut:
    """Узлы и рёбра для визуализации. С параметром profession — окрестность одной профессии."""
    profs_q = select(Profession).options(
        selectinload(Profession.skills), selectinload(Profession.employers)
    )
    if profession:
        profs_q = profs_q.where(Profession.id == profession)
    profs = list(db.scalars(profs_q))
    if profession and not profs:
        raise HTTPException(404, "Профессия не найдена")
    prof_ids = {p.id for p in profs}

    nodes: dict[str, NetworkNode] = {}
    edges: list[NetworkEdge] = []
    for p in profs:
        nodes[p.id] = NetworkNode(id=p.id, label=p.name, type="profession", group=p.sector)
        for org in p.employers:
            nodes[org.id] = NetworkNode(
                id=org.id, label=org.short_name, type="organization", group=org.kind.value
            )
            edges.append(NetworkEdge(source=org.id, target=p.id, type="hires"))
        if profession:
            for s in p.skills:
                nodes[s.id] = NetworkNode(id=s.id, label=s.name, type="skill", group=s.category)
                edges.append(NetworkEdge(source=p.id, target=s.id, type="requires"))

    opps = db.scalars(
        select(Opportunity)
        .where(Opportunity.professions.any(Profession.id.in_(prof_ids)))
        .options(selectinload(Opportunity.professions), selectinload(Opportunity.organization))
    )
    for o in opps:
        nodes[o.id] = NetworkNode(id=o.id, label=o.title, type="opportunity", group=o.stage.value)
        org = o.organization
        nodes.setdefault(
            org.id,
            NetworkNode(id=org.id, label=org.short_name, type="organization", group=org.kind.value),
        )
        edges.append(NetworkEdge(source=org.id, target=o.id, type="offers"))
        edges.extend(
            NetworkEdge(source=o.id, target=p.id, type="leads_to")
            for p in o.professions
            if p.id in prof_ids
        )
    return NetworkOut(nodes=list(nodes.values()), edges=edges)
