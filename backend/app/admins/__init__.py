"""Учётные записи администраторов: первый создаётся командой на сервере, остальные по приглашению."""

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_password, new_reset_token, password_problem
from app.models.audit import PasswordResetToken
from app.models.user import AccountStatus, Role, User

INVITE_HOURS = 72
DEMO_DOMAIN = "@demo.navigator"


class AdminError(Exception):
    pass


def _check_email_free(db: Session, email: str) -> None:
    if db.scalar(select(User.id).where(func.lower(User.email) == email)) is not None:
        raise AdminError(f"Адрес {email} уже зарегистрирован")


def create_admin(db: Session, email: str, full_name: str, password: str) -> User:
    """Администратор с паролем. Вызывается только из консольной команды на сервере."""
    email = email.strip().lower()
    _check_email_free(db, email)
    if problem := password_problem(password, email):
        raise AdminError(problem)
    if len(password) < 12:
        raise AdminError("Пароль администратора должен быть не короче 12 символов")
    user = User(
        email=email,
        full_name=full_name.strip(),
        password_hash=hash_password(password),
        role=Role.ADMIN,
        status=AccountStatus.ACTIVE,
        consent_at=datetime.now(UTC),
    )
    db.add(user)
    db.commit()
    return user


def invite_admin(db: Session, email: str, full_name: str) -> tuple[User, str]:
    """Новый администратор без пароля и токен ссылки, по которой он задаст пароль сам."""
    email = email.strip().lower()
    _check_email_free(db, email)
    user = User(
        email=email,
        full_name=full_name.strip(),
        # Случайный пароль, который никто не знает: войти можно только после ссылки из письма
        password_hash=hash_password(uuid.uuid4().hex + uuid.uuid4().hex),
        role=Role.ADMIN,
        status=AccountStatus.ACTIVE,
        application={"invited": True},
    )
    db.add(user)
    db.flush()
    token, token_hash = new_reset_token()
    db.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=token_hash,
            expires_at=datetime.now(UTC) + timedelta(hours=INVITE_HOURS),
        )
    )
    db.commit()
    return user, token


def is_invited(user: User) -> bool:
    return bool((user.application or {}).get("invited"))


def is_closed_demo(user: User) -> bool:
    """Демо-администратор из сида, который в боевом режиме не может войти."""
    return user.email.endswith(DEMO_DOMAIN) and not get_settings().demo_login_enabled


def working_admins(db: Session) -> list[User]:
    """Администраторы, которые могут войти: активные, задавшие пароль, не закрытые демо."""
    admins = db.scalars(
        select(User).where(User.role == Role.ADMIN, User.status == AccountStatus.ACTIVE)
    )
    return [a for a in admins if not is_invited(a) and not is_closed_demo(a)]
