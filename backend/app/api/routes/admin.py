"""Заявки на регистрацию профориентологов и партнёров: одобрение администратором."""

import logging
import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import DbSession, require_roles
from app.core.security import generate_class_code
from app.models.graph import Municipality, Organization, OrgKind
from app.models.user import AccountStatus, Role, User
from app.schemas.auth import ApplicationOut, ApproveIn

log = logging.getLogger(__name__)

router = APIRouter(prefix="/admin/applications", tags=["admin"])
Admin = Depends(require_roles(Role.ADMIN))


def _out(user: User) -> ApplicationOut:
    app = user.application or {}
    return ApplicationOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        status=user.status,
        municipality=user.municipality,
        school=user.school,
        position=app.get("position"),
        organization_id=app.get("organization_id"),
        organization_name=app.get("organization_name"),
        organization_kind=app.get("organization_kind"),
        created_at=user.created_at,
    )


def _pending(db: Session, user_id: uuid.UUID) -> User:
    user = db.get(User, user_id)
    if user is None or user.status is not AccountStatus.PENDING:
        raise HTTPException(404, "Заявка не найдена или уже рассмотрена")
    return user


def unique_class_code(db: Session) -> str:
    while True:
        code = generate_class_code()
        if db.scalar(select(User.id).where(User.class_code == code)) is None:
            return code


def _partner_org(db: Session, user: User, organization_id: str | None) -> Organization:
    """Существующая организация графа или новая, созданная по данным заявки."""
    org_id = organization_id or user.application.get("organization_id")
    if org_id:
        org = db.get(Organization, org_id)
        if org is None:
            raise HTTPException(422, "Организация не найдена")
        return org
    name = user.application.get("organization_name")
    kind = user.application.get("organization_kind")
    if not name or not kind:
        raise HTTPException(422, "В заявке нет организации: выберите её из списка")
    existing = db.scalar(select(Organization).where(Organization.name == name))
    if existing is not None:
        return existing
    municipality_id = db.scalar(
        select(Municipality.id).where(Municipality.name == user.municipality)
    )
    if municipality_id is None:
        raise HTTPException(422, "Муниципалитет заявки не найден в справочнике")
    org = Organization(
        id=f"org-{uuid.uuid4().hex[:10]}",
        name=name,
        short_name=name[:80],
        kind=OrgKind(kind),
        municipality_id=municipality_id,
    )
    db.add(org)
    return org


@router.get("", response_model=list[ApplicationOut])
def applications(db: DbSession, user: User = Admin) -> list[ApplicationOut]:
    pending = db.scalars(
        select(User).where(User.status == AccountStatus.PENDING).order_by(User.created_at)
    )
    return [_out(u) for u in pending]


@router.post("/{user_id}/approve", response_model=ApplicationOut)
def approve(
    user_id: uuid.UUID, body: ApproveIn, db: DbSession, admin: User = Admin
) -> ApplicationOut:
    user = _pending(db, user_id)
    if user.role is Role.PARTNER:
        org = _partner_org(db, user, body.organization_id)
        org.is_partner = True
        user.organization_id = org.id
    elif user.role is Role.COUNSELOR:
        user.class_code = unique_class_code(db)
    user.status = AccountStatus.ACTIVE
    db.commit()
    log.info("application approved user=%s by admin=%s", user.id, admin.id)
    return _out(user)


@router.post("/{user_id}/reject", response_model=ApplicationOut)
def reject(user_id: uuid.UUID, db: DbSession, admin: User = Admin) -> ApplicationOut:
    user = _pending(db, user_id)
    user.status = AccountStatus.REJECTED
    db.commit()
    log.info("application rejected user=%s by admin=%s", user.id, admin.id)
    return _out(user)
