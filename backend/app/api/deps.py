import uuid
from collections.abc import Callable
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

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
    # Ключ интеграции партнёра открывает только API партнёра
    if payload.get("scope") == API_SCOPE and not request.url.path.startswith("/api/partner/"):
        raise HTTPException(
            status.HTTP_403_FORBIDDEN, "Ключ интеграции действует только для API партнёра"
        )
    user = db.get(User, user_id)
    # Заблокированный или ещё не одобренный аккаунт теряет доступ даже с выданным токеном
    if user is None or user.status is not AccountStatus.ACTIVE:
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
    """Данные школьника видят он сам, его профориентолог и администратор."""
    if user.id == student_id or user.role is Role.ADMIN:
        return True
    owner = db.get(User, student_id)
    return user.role is Role.COUNSELOR and owner is not None and owner.counselor_id == user.id
