import uuid
from collections.abc import Callable
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core import audit
from app.core.security import API_SCOPE, decode_access_token
from app.db.session import get_db
from app.models.user import AccountStatus, Role, User

DbSession = Annotated[Session, Depends(get_db)]
bearer = HTTPBearer(auto_error=False)


def get_current_user(
    request: Request,
    db: DbSession,
    creds: Annotated[HTTPAuthorizationCredentials | None, Depends(bearer)],
) -> User:
    unauthorized = HTTPException(status.HTTP_401_UNAUTHORIZED, "Требуется вход в систему")
    if creds is None:
        raise unauthorized
    try:
        payload = decode_access_token(creds.credentials)
        user_id = uuid.UUID(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise unauthorized from None
    # Токен между паролем и кодом из письма ещё не даёт входа
    if payload.get("scope") not in (None, API_SCOPE):
        raise unauthorized
    # Ключ интеграции партнёра открывает только API партнёра
    if payload.get("scope") == API_SCOPE and not request.url.path.startswith("/api/partner/"):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Ключ интеграции действует только для API партнёра"
        )
    user = db.get(User, user_id)
    # Заблокированный или ещё не одобренный аккаунт теряет доступ даже с выданным токеном
    if user is None or user.status is not AccountStatus.ACTIVE:
        raise unauthorized
    # Токен выдан до смены пароля или «выхода на всех устройствах»
    issued = payload.get("iat")
    if user.sessions_valid_after is not None and (
        not isinstance(issued, int | float) or issued < user.sessions_valid_after.timestamp()
    ):
        raise unauthorized
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_roles(*roles: Role) -> Callable[[User], User]:
    """Зависимость, пропускающая только пользователей с указанными ролями."""

    def checker(user: CurrentUser) -> User:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Недостаточно прав")
        return user

    return checker


def can_view(db: Session, user: User, student_id: uuid.UUID) -> bool:
    """Данные школьника видят он сам, его профориентолог и администратор.

    Каждый доступ сотрудника к чужим данным попадает в журнал.
    """
    if user.id == student_id:
        return True
    allowed = user.role is Role.ADMIN
    if not allowed and user.role is Role.COUNSELOR:
        owner = db.get(User, student_id)
        allowed = owner is not None and owner.counselor_id == user.id
    if allowed:
        audit.record_data_access(user, student_id)
    return allowed
