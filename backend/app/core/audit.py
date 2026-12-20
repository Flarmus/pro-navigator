"""Журнал доступа к персональным данным.

Запись идёт в отдельной сессии БД и сразу фиксируется: событие попадает в журнал,
даже если сам запрос потом завершится ошибкой или ничего не меняет (просмотр).
"""

import logging
import uuid
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Any

from app.db.session import SessionLocal
from app.models.audit import AccessLog
from app.models.user import User

log = logging.getLogger(__name__)


@dataclass
class RequestInfo:
    ip: str | None = None
    method: str | None = None
    path: str | None = None
    # Пары (кто, чьи данные), уже записанные в этом запросе: одна страница = одна запись.
    seen: set[tuple[uuid.UUID, uuid.UUID]] = field(default_factory=set)


current_request: ContextVar[RequestInfo | None] = ContextVar("audit_request", default=None)


def record(
    action: str,
    actor: User | None = None,
    subject_id: uuid.UUID | None = None,
    *,
    actor_email: str | None = None,
    detail: dict[str, Any] | None = None,
) -> None:
    req = current_request.get() or RequestInfo()
    if subject_id is None and actor is not None:
        subject_id = actor.id  # действие над своим аккаунтом: вход, регистрация, выгрузка
    entry = AccessLog(
        actor_id=actor.id if actor else None,
        actor_email=actor.email if actor else actor_email,
        actor_role=actor.role.value if actor else None,
        action=action,
        subject_id=subject_id,
        ip=req.ip,
        method=req.method,
        path=(req.path or "")[:255] or None,
        detail=detail or {},
    )
    try:
        with SessionLocal() as db:
            db.add(entry)
            db.commit()
    except Exception:  # журнал не должен ронять основной запрос
        log.exception("Не удалось записать событие журнала %s", action)


def record_data_access(actor: User, student_id: uuid.UUID) -> None:
    """Сотрудник открыл или изменил данные школьника. Повторы в одном запросе не пишутся."""
    req = current_request.get()
    if req is not None:
        if (actor.id, student_id) in req.seen:
            return
        req.seen.add((actor.id, student_id))
    write = req is not None and req.method not in (None, "GET", "HEAD")
    record("student.edit" if write else "student.view", actor, student_id)
