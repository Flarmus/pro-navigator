from fastapi import APIRouter, HTTPException, Request, status
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession
from app.core.config import get_settings
from app.core.ratelimit import RateLimiter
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


# 10 неудачных попыток входа за 5 минут на пару «адрес клиента + email».
login_limiter = RateLimiter(limit=10, window=300)


def _token_for(user: User) -> TokenResponse:
    return TokenResponse(access_token=create_access_token(str(user.id), user.role.value))


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, db: DbSession, request: Request) -> TokenResponse:
    email = body.email.lower()
    client = request.client.host if request.client else "unknown"
    key = f"{client}|{email}"
    user = db.scalar(select(User).where(User.email == email))
    password_ok = verify_password(body.password, user.password_hash if user else None)
    if user is None or not password_ok:
        if not login_limiter.hit(key):
            raise HTTPException(
                status.HTTP_429_TOO_MANY_REQUESTS, "Слишком много попыток входа, подождите 5 минут"
            )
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
