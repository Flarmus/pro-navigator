"""API партнёра (из кабинета или по ключу интеграции) и модерация администратором."""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.api.deps import DbSession, require_roles
from app.core.security import API_SCOPE, create_access_token
from app.models.graph import Opportunity, Organization, PublicationStatus
from app.models.user import Role, User
from app.partners import service
from app.schemas.graph import MunicipalityOut, ProfessionBrief, SkillOut
from app.schemas.partner import (
    ApiTokenOut,
    DuplicateOut,
    ImportIn,
    ImportRowOut,
    ModerationIn,
    PartnerDashboard,
    PartnerOpportunityIn,
    PartnerOpportunityOut,
    Scored,
    SuggestIn,
    SuggestOut,
)
from app.schemas.routes import OrganizationCard

router = APIRouter(prefix="/partner", tags=["partner"])
moderation = APIRouter(prefix="/moderation", tags=["moderation"])
Partner = Depends(require_roles(Role.PARTNER))
Admin = Depends(require_roles(Role.ADMIN))
API_TOKEN_DAYS = 180

_LOAD = (
    selectinload(Opportunity.municipality),
    selectinload(Opportunity.organization),
    selectinload(Opportunity.professions),
    selectinload(Opportunity.skills),
)


def _org(db: Session, user: User) -> Organization:
    org = db.get(Organization, user.organization_id) if user.organization_id else None
    if org is None:
        raise HTTPException(403, "Аккаунт партнёра не привязан к организации")
    return org


def _out(opp: Opportunity, usage: dict[str, int], today: date) -> PartnerOpportunityOut:
    return PartnerOpportunityOut(
        id=opp.id,
        title=opp.title,
        description=opp.description,
        format=opp.format,
        stage=opp.stage,
        grade_min=opp.grade_min,
        grade_max=opp.grade_max,
        municipality=MunicipalityOut.model_validate(opp.municipality),
        online=opp.online,
        starts_on=opp.starts_on,
        ends_on=opp.ends_on,
        schedule=opp.schedule,
        seats=opp.seats,
        valid_until=opp.valid_until,
        status=opp.status,
        is_demo=opp.is_demo,
        professions=[ProfessionBrief.model_validate(p) for p in opp.professions],
        skills=[SkillOut.model_validate(s) for s in opp.skills],
        freshness=service.freshness(opp, today),
        in_routes=usage.get(opp.id, 0),
        moderation_comment=str(opp.extra.get("moderation_comment") or "") or None,
        organization=opp.organization.short_name,
    )


def _own(db: Session, org: Organization, opportunity_id: str) -> Opportunity:
    opp = db.scalar(select(Opportunity).where(Opportunity.id == opportunity_id).options(*_LOAD))
    if opp is None or opp.organization_id != org.id:
        raise HTTPException(404, "Событие не найдено")
    return opp


def _data(body: PartnerOpportunityIn) -> service.OpportunityData:
    return service.OpportunityData(**body.model_dump())


def _reload(db: Session, opp_id: str) -> PartnerOpportunityOut:
    db.expire_all()
    opp = db.scalar(select(Opportunity).where(Opportunity.id == opp_id).options(*_LOAD))
    assert opp is not None
    return _out(opp, service.route_usage(db, [opp.id]), date.today())


# ---------- кабинет партнёра ----------


@router.get("/me", response_model=PartnerDashboard)
def dashboard(db: DbSession, user: User = Partner) -> PartnerDashboard:
    org = _org(db, user)
    db.refresh(org, ["municipality"])
    today = date.today()
    opps = list(db.scalars(select(Opportunity).where(Opportunity.organization_id == org.id)))
    counts: dict[str, int] = {s.value: 0 for s in PublicationStatus}
    for o in opps:
        counts[o.status.value] += 1
    live = [o for o in opps if o.status is PublicationStatus.PUBLISHED]
    counts["expiring"] = sum(service.freshness(o, today) == "expiring" for o in live)
    counts["stale"] = sum(service.freshness(o, today) == "stale" for o in live)
    counts["in_routes"] = sum(service.route_usage(db, [o.id for o in opps]).values())
    return PartnerDashboard(organization=OrganizationCard.model_validate(org), counts=counts)


@router.get("/opportunities", response_model=list[PartnerOpportunityOut])
def my_opportunities(db: DbSession, user: User = Partner) -> list[PartnerOpportunityOut]:
    org = _org(db, user)
    opps = list(
        db.scalars(
            select(Opportunity)
            .where(Opportunity.organization_id == org.id)
            .options(*_LOAD)
            .order_by(Opportunity.valid_until)
        )
    )
    usage = service.route_usage(db, [o.id for o in opps])
    today = date.today()
    order = {"stale": 0, "expiring": 1, "fresh": 2}
    return sorted(
        (_out(o, usage, today) for o in opps),
        key=lambda o: (o.status is PublicationStatus.ARCHIVED, order[o.freshness], o.title),
    )


@router.post("/opportunities", response_model=PartnerOpportunityOut, status_code=201)
def create(
    body: PartnerOpportunityIn, db: DbSession, user: User = Partner
) -> PartnerOpportunityOut:
    org = _org(db, user)
    try:
        opp = service.create_opportunity(db, org, _data(body))
    except service.PartnerError as exc:
        raise HTTPException(422, str(exc)) from exc
    db.commit()
    return _reload(db, opp.id)


@router.put("/opportunities/{opportunity_id}", response_model=PartnerOpportunityOut)
def update(
    opportunity_id: str, body: PartnerOpportunityIn, db: DbSession, user: User = Partner
) -> PartnerOpportunityOut:
    opp = _own(db, _org(db, user), opportunity_id)
    try:
        service.update_opportunity(db, opp, _data(body))
    except service.PartnerError as exc:
        raise HTTPException(422, str(exc)) from exc
    db.commit()
    return _reload(db, opp.id)


@router.post("/opportunities/{opportunity_id}/confirm", response_model=PartnerOpportunityOut)
def confirm(opportunity_id: str, db: DbSession, user: User = Partner) -> PartnerOpportunityOut:
    opp = _own(db, _org(db, user), opportunity_id)
    try:
        service.confirm_actual(opp)
    except service.PartnerError as exc:
        raise HTTPException(422, str(exc)) from exc
    db.commit()
    return _reload(db, opp.id)


@router.post("/opportunities/{opportunity_id}/archive", response_model=PartnerOpportunityOut)
def archive(opportunity_id: str, db: DbSession, user: User = Partner) -> PartnerOpportunityOut:
    opp = _own(db, _org(db, user), opportunity_id)
    opp.status = PublicationStatus.ARCHIVED
    db.commit()
    return _reload(db, opp.id)


@router.post(
    "/suggest", response_model=SuggestOut, summary="ИИ-подсказка профессий, навыков и дублей"
)
def suggest(body: SuggestIn, db: DbSession, user: User = Partner) -> SuggestOut:
    s = service.suggest(db, body.title, body.description, exclude_id=body.exclude_id)
    return SuggestOut(
        professions=[Scored(id=i, name=n, similarity=v) for i, n, v in s.professions],
        skills=[Scored(id=i, name=n, similarity=v) for i, n, v in s.skills],
        duplicates=[
            DuplicateOut(id=i, title=t, organization=o, similarity=v) for i, t, o, v in s.duplicates
        ],
    )


@router.post("/import", response_model=list[ImportRowOut], summary="Импорт событий из CSV")
def import_csv(body: ImportIn, db: DbSession, user: User = Partner) -> list[ImportRowOut]:
    org = _org(db, user)
    try:
        rows = service.import_csv(db, org, body.csv, dry_run=body.dry_run)
    except service.PartnerError as exc:
        raise HTTPException(422, str(exc)) from exc
    if body.dry_run:
        db.rollback()
    else:
        db.commit()
    return [ImportRowOut(**r.__dict__) for r in rows]


@router.post(
    "/token", response_model=ApiTokenOut, summary="Ключ для интеграции (например, выгрузка из CRM)"
)
def api_token(db: DbSession, user: User = Partner) -> ApiTokenOut:
    _org(db, user)
    token = create_access_token(
        str(user.id), user.role.value, minutes=API_TOKEN_DAYS * 24 * 60, scope=API_SCOPE
    )
    return ApiTokenOut(token=token, expires_days=API_TOKEN_DAYS)


# ---------- модерация ----------


@moderation.get("/queue", response_model=list[PartnerOpportunityOut])
def queue(db: DbSession, user: User = Admin) -> list[PartnerOpportunityOut]:
    opps = list(
        db.scalars(
            select(Opportunity)
            .where(Opportunity.status == PublicationStatus.PENDING)
            .options(*_LOAD)
            .order_by(Opportunity.updated_at)
        )
    )
    today = date.today()
    return [_out(o, {}, today) for o in opps]


@moderation.post("/{opportunity_id}", response_model=PartnerOpportunityOut)
def decide(
    opportunity_id: str, body: ModerationIn, db: DbSession, user: User = Admin
) -> PartnerOpportunityOut:
    opp = db.get(Opportunity, opportunity_id)
    if opp is None:
        raise HTTPException(404, "Событие не найдено")
    try:
        service.moderate(opp, body.approve, body.comment, user)
    except service.PartnerError as exc:
        raise HTTPException(409, str(exc)) from exc
    db.commit()
    return _reload(db, opp.id)
