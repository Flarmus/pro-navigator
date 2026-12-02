from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession
from app.core.config import get_settings
from app.core.security import create_access_token, verify_password
from app.models.user import Role, User
from app.schemas.auth import LoginRequest, TokenResponse, UserOut

router = APIRouter(prefix="/auth", tags=["auth"])

# Демо-аккаунты, создаются сидом. Используются кнопками быстрого входа на защите.
DEMO_ACCOUNTS: dict[Role, str] = {
    Role.STUDENT: "student@demo.navigator",
    Role.COUNSELOR: "counselor@demo.navigator",
    Role.PARTNER: "partner@demo.navigator",
    Role.ADMIN: "admin@demo.navigator",
}


def _token_for(user: User) -> TokenResponse:
    return TokenResponse(access_token=create_access_token(str(user.id), user.role.value))


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, db: DbSession) -> TokenResponse:
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if user is None or not verify_password(body.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Неверный email или пароль")
    return _token_for(user)


@router.post("/demo/{role}", response_model=TokenResponse)
def demo_login(role: Role, db: DbSession) -> TokenResponse:
    if not get_settings().demo_login_enabled:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Демо-вход выключен")
    user = db.scalar(select(User).where(User.email == DEMO_ACCOUNTS[role]))
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Демо-аккаунт не найден: запустите сид")
    return _token_for(user)


@router.get("/me", response_model=UserOut)
def me(user: CurrentUser) -> User:
    return user
