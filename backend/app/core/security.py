from datetime import UTC, datetime, timedelta

import bcrypt
import jwt

from app.core.config import get_settings


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode(), password_hash.encode())
    except ValueError:
        return False


API_SCOPE = "partner-api"


def create_access_token(
    subject: str, role: str, minutes: int | None = None, scope: str | None = None
) -> str:
    """JWT для входа. scope=partner-api — долгоживущий ключ интеграции, только для /partner."""
    settings = get_settings()
    expire = datetime.now(UTC) + timedelta(minutes=minutes or settings.jwt_expire_minutes)
    payload: dict[str, object] = {"sub": subject, "role": role, "exp": expire}
    if scope:
        payload["scope"] = scope
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict[str, str]:
    settings = get_settings()
    data: dict[str, str] = jwt.decode(
        token, settings.jwt_secret, algorithms=[settings.jwt_algorithm]
    )
    return data
