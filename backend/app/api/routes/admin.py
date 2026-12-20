"""Заявки на регистрацию профориентологов и партнёров: одобрение администратором."""

import uuid
from datetime import datetime

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.admins import (
    INVITE_HOURS,
    AdminError,
    invite_admin,
    is_closed_demo,
    is_invited,
    working_admins,
)
from app.api.deps import DbSession, require_roles
from app.core import audit
from app.core.config import get_settings
from app.core.mail import send_mail
from app.core.security import generate_class_code
from app.models.audit import AccessLog
from app.models.graph import Municipality, Organization, OrgKind
from app.models.user import AccountStatus, Role, User
from app.schemas.auth import AccessLogOut, AdminOut, ApplicationOut, ApproveIn, InviteAdminIn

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
    audit.record("application.approve", admin, user.id)
    return _out(user)


@router.post("/{user_id}/reject", response_model=ApplicationOut)
def reject(user_id: uuid.UUID, db: DbSession, admin: User = Admin) -> ApplicationOut:
    user = _pending(db, user_id)
    user.status = AccountStatus.REJECTED
    db.commit()
    audit.record("application.reject", admin, user.id)
    return _out(user)


audit_router = APIRouter(prefix="/admin/audit", tags=["admin"])


@audit_router.get("", response_model=list[AccessLogOut])
def access_log(
    db: DbSession,
    user: User = Admin,
    actor: str | None = None,
    subject_id: uuid.UUID | None = None,
    action: str | None = None,
    before: datetime | None = None,
    limit: int = 100,
) -> list[AccessLogOut]:
    """Журнал доступа, новые записи первыми. actor — часть почты сотрудника."""
    q = select(AccessLog).order_by(AccessLog.at.desc(), AccessLog.id.desc())
    if actor:
        q = q.where(AccessLog.actor_email.ilike(f"%{actor.strip()}%"))
    if subject_id:
        q = q.where(AccessLog.subject_id == subject_id)
    if action:
        q = q.where(AccessLog.action.startswith(action))
    if before:
        q = q.where(AccessLog.at < before)
    rows = list(db.scalars(q.limit(max(1, min(limit, 500)))))
    names = {
        u.id: u.full_name
        for u in db.scalars(select(User).where(User.id.in_({r.subject_id for r in rows})))
    }
    return [
        AccessLogOut(
            id=r.id,
            at=r.at,
            actor_email=r.actor_email,
            actor_role=r.actor_role,
            action=r.action,
            subject_id=r.subject_id,
            subject_name=names.get(r.subject_id) if r.subject_id else None,
            ip=r.ip,
            path=r.path,
        )
        for r in rows
    ]


# ---------- администраторы ----------

users_router = APIRouter(prefix="/admin/users", tags=["admin"])


def _admin_out(user: User, me: User) -> AdminOut:
    return AdminOut(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        invited=is_invited(user),
        is_me=user.id == me.id,
        created_at=user.created_at,
    )


@users_router.get("", response_model=list[AdminOut])
def admins(db: DbSession, user: User = Admin) -> list[AdminOut]:
    rows = db.scalars(
        select(User)
        .where(User.role == Role.ADMIN, User.status == AccountStatus.ACTIVE)
        .order_by(User.created_at)
    )
    return [_admin_out(u, user) for u in rows if not is_closed_demo(u)]


@users_router.post("", response_model=AdminOut, status_code=201)
def invite(
    body: InviteAdminIn, db: DbSession, tasks: BackgroundTasks, admin: User = Admin
) -> AdminOut:
    """Пригласить администратора: ему придёт письмо со ссылкой, по которой он задаст пароль."""
    try:
        new, token = invite_admin(db, str(body.email), body.full_name)
    except AdminError as exc:
        raise HTTPException(409, str(exc)) from exc
    audit.record("admin.invite", admin, new.id, detail={"email": new.email})
    link = f"{get_settings().public_url.rstrip('/')}/reset-password?token={token}&invite=1"
    tasks.add_task(
        send_mail,
        new.email,
        "Приглашение в «Профессиональный навигатор»",
        f"Здравствуйте, {new.full_name}!\n\n"
        f"{admin.full_name} добавил(а) вас администратором системы «Профессиональный навигатор».\n"
        f"Чтобы задать пароль, откройте ссылку:\n{link}\n\n"
        f"Ссылка действует {INVITE_HOURS} часа и работает один раз. При входе на эту почту "
        "будет приходить одноразовый код.",
    )
    return _admin_out(new, admin)


@users_router.delete("/{user_id}", status_code=204)
def remove_admin(user_id: uuid.UUID, db: DbSession, admin: User = Admin) -> Response:
    target = db.get(User, user_id)
    if target is None or target.role is not Role.ADMIN:
        raise HTTPException(404, "Администратор не найден")
    others = [a for a in working_admins(db) if a.id != target.id]
    if not others:
        raise HTTPException(409, "Нельзя удалить последнего администратора")
    email = target.email
    db.delete(target)
    db.commit()
    audit.record("admin.remove", admin, user_id, detail={"email": email})
    return Response(status_code=204)
