"""Права субъекта персональных данных: выгрузка своих данных и удаление аккаунта."""

import json
from datetime import UTC, datetime
from typing import Any

from fastapi import APIRouter, HTTPException, Response, status
from fastapi.encoders import jsonable_encoder
from sqlalchemy import inspect, or_, select

from app.api.deps import CurrentUser, DbSession
from app.core import audit
from app.core.security import verify_password
from app.db.base import Base
from app.models.audit import AccessLog
from app.models.journey import (
    Comment,
    Diagnostic,
    Feedback,
    Hypothesis,
    HypothesisEvent,
    RouteChange,
    RouteStep,
)
from app.models.user import Role
from app.schemas.auth import DeleteAccountIn

router = APIRouter(prefix="/me", tags=["account"])

# Служебные поля, которые не относятся к данным о человеке или раскрывают секреты
HIDDEN = {"password_hash", "sessions_valid_after"}


def _row(obj: Base) -> dict[str, Any]:
    data = {
        attr.key: getattr(obj, attr.key)
        for attr in inspect(obj).mapper.column_attrs
        if attr.key not in HIDDEN
    }
    return dict(jsonable_encoder(data))


def _rows(objs: Any) -> list[dict[str, Any]]:
    return [_row(o) for o in objs]


@router.get("/export")
def export_my_data(user: CurrentUser, db: DbSession) -> Response:
    """Все данные о пользователе одним JSON-файлом (ст. 14 152-ФЗ)."""
    hyp_ids = select(Hypothesis.id).where(Hypothesis.student_id == user.id)
    data: dict[str, Any] = {
        "exported_at": datetime.now(UTC).isoformat(),
        "profile": _row(user),
        "diagnostics": _rows(
            db.scalars(select(Diagnostic).where(Diagnostic.student_id == user.id))
        ),
        "hypotheses": _rows(db.scalars(select(Hypothesis).where(Hypothesis.student_id == user.id))),
        "route_steps": _rows(
            db.scalars(select(RouteStep).where(RouteStep.hypothesis_id.in_(hyp_ids)))
        ),
        "feedback": _rows(db.scalars(select(Feedback).where(Feedback.student_id == user.id))),
        "hypothesis_events": _rows(
            db.scalars(select(HypothesisEvent).where(HypothesisEvent.hypothesis_id.in_(hyp_ids)))
        ),
        "route_changes": _rows(
            db.scalars(select(RouteChange).where(RouteChange.hypothesis_id.in_(hyp_ids)))
        ),
        "comments": _rows(
            db.scalars(
                select(Comment).where(
                    or_(Comment.hypothesis_id.in_(hyp_ids), Comment.author_id == user.id)
                )
            )
        ),
        # Кто и когда обращался к данным: сам пользователь и сотрудники
        "access_log": _rows(
            db.scalars(
                select(AccessLog)
                .where(or_(AccessLog.subject_id == user.id, AccessLog.actor_id == user.id))
                .order_by(AccessLog.at)
            )
        ),
    }
    audit.record("account.export", user)
    filename = f"navigator-data-{datetime.now(UTC):%Y-%m-%d}.json"
    return Response(
        content=_json(data),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


def _json(data: dict[str, Any]) -> bytes:
    return json.dumps(data, ensure_ascii=False, indent=2).encode()


@router.delete("", status_code=status.HTTP_204_NO_CONTENT)
def delete_my_account(body: DeleteAccountIn, user: CurrentUser, db: DbSession) -> Response:
    """Удаление аккаунта со всеми данными школьника (отзыв согласия, ст. 9 и 21 152-ФЗ).

    Журнал доступа остаётся: он нужен оператору по требованиям к защите информации.
    """
    if user.role is Role.ADMIN:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Аккаунт администратора удаляет оператор системы"
        )
    if not verify_password(body.password, user.password_hash):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Неверный пароль")
    user_id, role = user.id, user.role.value
    db.delete(user)
    db.commit()
    audit.record("account.delete", subject_id=user_id, actor_email=None, detail={"role": role})
    return Response(status_code=status.HTTP_204_NO_CONTENT)
