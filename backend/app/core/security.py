import hashlib
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

import bcrypt
import jwt

from app.core.config import get_settings


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


# Хеш-заглушка: при входе с несуществующим email всё равно считаем bcrypt,
# чтобы по времени ответа нельзя было узнать, зарегистрирован ли адрес.
_DUMMY_HASH = bcrypt.hashpw(b"timing-equalizer", bcrypt.gensalt()).decode()


def verify_password(password: str, password_hash: str | None) -> bool:
    if password_hash is None:
        bcrypt.checkpw(password.encode(), _DUMMY_HASH.encode())
        return False
    try:
        return bcrypt.checkpw(password.encode(), password_hash.encode())
    except ValueError:
        return False


API_SCOPE = "partner-api"
# Промежуточный токен между паролем и кодом из письма: открывает только /auth/login/verify
MFA_SCOPE = "mfa"


def create_access_token(
    subject: str, role: str, minutes: int | None = None, scope: str | None = None
) -> str:
    """JWT для входа. scope=partner-api — долгоживущий ключ интеграции, только для /partner."""
    settings = get_settings()
    now = datetime.now(UTC)
    expire = now + timedelta(minutes=minutes or settings.jwt_expire_minutes)
    # iat с долями секунды: токен, выданный сразу после «выйти везде», отличим от старого
    payload: dict[str, object] = {
        "sub": subject,
        "role": role,
        "iat": now.timestamp(),
        "exp": expire,
    }
    if scope:
        payload["scope"] = scope
    return jwt.encode(payload, settings.jwt_secret, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict[str, Any]:
    settings = get_settings()
    data: dict[str, Any] = jwt.decode(
        token, settings.jwt_secret, algorithms=[settings.jwt_algorithm]
    )
    return data


# Код класса без похожих символов (0/O, 1/I/L), чтобы его можно было продиктовать.
_CODE_ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"


def generate_class_code(length: int = 8) -> str:
    return "".join(secrets.choice(_CODE_ALPHABET) for _ in range(length))


def password_problem(password: str, email: str) -> str | None:
    """Причина, по которой пароль слабый, или None. Длина проверяется схемой запроса."""
    if not any(c.isalpha() for c in password) or not any(c.isdigit() for c in password):
        return "Пароль должен содержать буквы и цифры"
    if password.lower() in email.lower() or len(set(password)) < 4:
        return "Пароль слишком простой"
    return None


def new_reset_token() -> tuple[str, str]:
    """Токен для ссылки в письме и его SHA-256 для хранения в базе."""
    token = secrets.token_urlsafe(32)
    return token, hash_reset_token(token)


def hash_reset_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def new_login_code() -> str:
    return f"{secrets.randbelow(10**6):06d}"


def hash_login_code(user_id: str, code: str) -> str:
    return hashlib.sha256(f"{user_id}:{code}".encode()).hexdigest()
