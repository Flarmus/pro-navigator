import hmac
import uuid
from datetime import UTC, datetime, timedelta

import jwt
from fastapi import APIRouter, BackgroundTasks, HTTPException, Request, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, DbSession
from app.core import audit
from app.core.config import get_settings
from app.core.mail import send_mail
from app.core.ratelimit import RateLimiter
from app.core.security import (
    MFA_SCOPE,
    create_access_token,
    decode_access_token,
    hash_login_code,
    hash_password,
    hash_reset_token,
    new_login_code,
    new_reset_token,
    password_problem,
    verify_password,
)
from app.models.audit import LoginCode, PasswordResetToken
from app.models.graph import Municipality, Organization
from app.models.user import AccountStatus, Role, User
from app.schemas.auth import (
    CodeRequest,
    ForgotRequest,
    LoginRequest,
    LoginResponse,
    OptionOut,
    RegisterOptions,
    RegisterRequest,
    RegisterResponse,
    ResetRequest,
    TokenResponse,
    UserOut,
)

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
# 5 регистраций в час с одного адреса: защита от массового создания аккаунтов.
register_limiter = RateLimiter(limit=5, window=3600)
# 5 писем восстановления в час на пару «адрес + email»: не даём заваливать ящик письмами.
forgot_limiter = RateLimiter(limit=5, window=3600)

PENDING_MESSAGE = "Заявка отправлена. Администратор проверит её и откроет доступ"
BLOCKED_MESSAGE = {
    AccountStatus.PENDING: "Заявка ещё на рассмотрении у администратора",
    AccountStatus.REJECTED: "Доступ не одобрен. Обратитесь к администратору системы",
}


def _token_for(user: User) -> TokenResponse:
    return TokenResponse(access_token=create_access_token(str(user.id), user.role.value))


@router.post("/login", response_model=LoginResponse)
def login(
    body: LoginRequest, db: DbSession, request: Request, tasks: BackgroundTasks
) -> LoginResponse:
    """Вход по паролю. Администратору после пароля приходит одноразовый код на почту."""
    email = body.email.lower()
    client = request.client.host if request.client else "unknown"
    key = f"{client}|{email}"
    user = db.scalar(select(User).where(User.email == email))
    # Демо-аккаунты с паролем из репозитория (включая администратора) не должны пускать
    # в боевую систему: при выключенном демо-входе они не работают и по паролю.
    if email in DEMO_ACCOUNTS.values() and not get_settings().demo_login_enabled:
        user = None
    password_ok = verify_password(body.password, user.password_hash if user else None)
    if user is None or not password_ok:
        audit.record("auth.login_failed", actor=user, actor_email=None if user else email)
        if not login_limiter.hit(key):
            raise HTTPException(
                status.HTTP_429_TOO_MANY_REQUESTS, "Слишком много попыток входа, подождите 5 минут"
            )
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Неверный email или пароль")
    if user.status is not AccountStatus.ACTIVE:
        raise HTTPException(status.HTTP_403_FORBIDDEN, BLOCKED_MESSAGE[user.status])
    if user.role is Role.ADMIN and email not in DEMO_ACCOUNTS.values():
        return _send_login_code(db, user, tasks)
    audit.record("auth.login", user)
    return LoginResponse(access_token=_token_for(user).access_token)


def _send_login_code(db: Session, user: User, tasks: BackgroundTasks) -> LoginResponse:
    settings = get_settings()
    now = datetime.now(UTC)
    # Прежние неиспользованные коды гаснут: действует только последний
    for old in db.scalars(
        select(LoginCode).where(LoginCode.user_id == user.id, LoginCode.used_at.is_(None))
    ):
        old.used_at = now
    code = new_login_code()
    db.add(
        LoginCode(
            user_id=user.id,
            code_hash=hash_login_code(str(user.id), code),
            expires_at=now + timedelta(minutes=settings.login_code_minutes),
        )
    )
    db.commit()
    audit.record("auth.code_sent", user)
    tasks.add_task(
        send_mail,
        user.email,
        f"Код входа: {code}",
        f"Код для входа в «Профессиональный навигатор»: {code}\n\n"
        f"Он действует {settings.login_code_minutes} минут. Если вы не входили в систему, "
        "срочно смените пароль и сообщите оператору.",
    )
    return LoginResponse(
        code_required=True,
        code_token=create_access_token(
            str(user.id),
            user.role.value,
            minutes=settings.login_code_minutes,
            scope=MFA_SCOPE,
        ),
    )


MAX_CODE_ATTEMPTS = 5


@router.post("/login/verify", response_model=LoginResponse)
def verify_login_code(body: CodeRequest, db: DbSession) -> LoginResponse:
    """Второй шаг входа администратора: код из письма."""
    expired = HTTPException(
        status.HTTP_401_UNAUTHORIZED, "Время на ввод кода вышло. Войдите заново"
    )
    try:
        payload = decode_access_token(body.code_token)
        user_id = uuid.UUID(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise expired from None
    if payload.get("scope") != MFA_SCOPE:
        raise expired
    user = db.get(User, user_id)
    record = db.scalar(
        select(LoginCode)
        .where(LoginCode.user_id == user_id, LoginCode.used_at.is_(None))
        .order_by(LoginCode.id.desc())
    )
    if user is None or user.status is not AccountStatus.ACTIVE or record is None:
        raise expired
    if record.expires_at < datetime.now(UTC) or record.attempts >= MAX_CODE_ATTEMPTS:
        raise expired
    record.attempts += 1
    if not hmac.compare_digest(record.code_hash, hash_login_code(str(user.id), body.code.strip())):
        db.commit()
        audit.record("auth.code_failed", user)
        left = MAX_CODE_ATTEMPTS - record.attempts
        if left <= 0:
            raise expired
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, f"Неверный код. Осталось попыток: {left}")
    record.used_at = datetime.now(UTC)
    db.commit()
    audit.record("auth.login", user, detail={"second_factor": "email"})
    return LoginResponse(access_token=_token_for(user).access_token)


@router.get("/register/options", response_model=RegisterOptions)
def register_options(db: DbSession) -> RegisterOptions:
    """Справочники для формы регистрации: муниципалитеты и организации графа."""
    return RegisterOptions(
        municipalities=[
            OptionOut(id=m.id, name=m.name)
            for m in db.scalars(select(Municipality).order_by(Municipality.name))
        ],
        organizations=[
            OptionOut(id=o.id, name=o.name)
            for o in db.scalars(select(Organization).order_by(Organization.name))
        ],
    )


def _check_registration(db: Session, body: RegisterRequest) -> User | None:
    """Проверяет поля заявки по роли. Возвращает профориентолога по коду класса, если он указан."""

    def bad(message: str) -> HTTPException:
        return HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, message)

    if not body.consent_personal_data:
        raise bad("Нужно согласие на обработку персональных данных")
    if problem := password_problem(body.password, str(body.email)):
        raise bad(problem)
    if (
        body.municipality is None
        or db.scalar(select(Municipality.id).where(Municipality.name == body.municipality)) is None
    ):
        raise bad("Выберите муниципалитет из списка")

    counselor = None
    if body.role == "student":
        if body.grade is None or body.school is None:
            raise bad("Укажите школу и класс")
        if not body.guardian_consent:
            raise bad("Нужно согласие родителя или законного представителя")
        if body.class_code:
            counselor = db.scalar(
                select(User).where(
                    User.class_code == body.class_code.upper(),
                    User.role == Role.COUNSELOR,
                    User.status == AccountStatus.ACTIVE,
                )
            )
            if counselor is None:
                raise bad("Код класса не найден. Проверьте его у профориентолога")
    elif body.role == "counselor":
        if body.school is None:
            raise bad("Укажите школу или организацию, где вы работаете")
    elif body.organization_id:
        if db.get(Organization, body.organization_id) is None:
            raise bad("Организация не найдена")
    elif body.organization_name is None or body.organization_kind is None:
        raise bad("Выберите организацию из списка или укажите название и тип новой")
    return counselor


@router.post("/register", response_model=RegisterResponse, status_code=status.HTTP_201_CREATED)
def register(
    body: RegisterRequest, db: DbSession, request: Request, response: Response
) -> RegisterResponse:
    """Самостоятельная регистрация.

    Школьник получает доступ сразу. Профориентолог и партнёр подают заявку: их роли дают
    доступ к чужим данным (ученики) и к публикации в графе, поэтому их одобряет администратор.
    """
    client = request.client.host if request.client else "unknown"
    if not register_limiter.hit(client):
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS, "Слишком много регистраций, попробуйте через час"
        )
    email = str(body.email).lower()
    if db.scalar(select(User.id).where(func.lower(User.email) == email)) is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Этот адрес уже зарегистрирован. Войдите")
    counselor = _check_registration(db, body)

    role = Role(body.role)
    user = User(
        email=email,
        password_hash=hash_password(body.password),
        full_name=body.full_name,
        role=role,
        status=AccountStatus.ACTIVE if role is Role.STUDENT else AccountStatus.PENDING,
        municipality=body.municipality,
        school=body.school if role is not Role.PARTNER else None,
        grade=body.grade if role is Role.STUDENT else None,
        counselor_id=counselor.id if counselor else None,
        consent_at=datetime.now(UTC),
        guardian_consent=body.guardian_consent if role is Role.STUDENT else False,
        application={
            k: v
            for k, v in {
                "position": body.position,
                "organization_id": body.organization_id,
                "organization_name": None if body.organization_id else body.organization_name,
                "organization_kind": None if body.organization_id else body.organization_kind,
            }.items()
            if v
        }
        if role is not Role.STUDENT
        else {},
    )
    db.add(user)
    db.commit()
    audit.record("auth.register", user, detail={"status": user.status.value})

    if user.status is AccountStatus.ACTIVE:
        return RegisterResponse(
            status=user.status,
            message="Аккаунт создан",
            access_token=_token_for(user).access_token,
        )
    response.status_code = status.HTTP_202_ACCEPTED
    return RegisterResponse(status=user.status, message=PENDING_MESSAGE)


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


FORGOT_MESSAGE = "Если адрес зарегистрирован, на него придёт письмо со ссылкой для смены пароля"


@router.post("/password/forgot", status_code=status.HTTP_202_ACCEPTED)
def forgot_password(
    body: ForgotRequest, db: DbSession, request: Request, tasks: BackgroundTasks
) -> dict[str, str]:
    """Письмо со ссылкой на смену пароля. Ответ одинаковый, есть адрес в системе или нет."""
    email = str(body.email).lower()
    client = request.client.host if request.client else "unknown"
    if not forgot_limiter.hit(f"{client}|{email}"):
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS, "Слишком много запросов, попробуйте через час"
        )
    user = db.scalar(select(User).where(User.email == email))
    demo_closed = email in DEMO_ACCOUNTS.values()
    if user is None or user.status is not AccountStatus.ACTIVE or demo_closed:
        return {"detail": FORGOT_MESSAGE}

    settings = get_settings()
    token, token_hash = new_reset_token()
    db.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=token_hash,
            expires_at=datetime.now(UTC) + timedelta(minutes=settings.password_reset_minutes),
        )
    )
    db.commit()
    audit.record("auth.password_reset_requested", user)
    link = f"{settings.public_url.rstrip('/')}/reset-password?token={token}"
    tasks.add_task(
        send_mail,
        user.email,
        "Смена пароля в «Профессиональном навигаторе»",
        f"Здравствуйте, {user.full_name}!\n\n"
        f"Чтобы задать новый пароль, откройте ссылку:\n{link}\n\n"
        f"Ссылка действует {settings.password_reset_minutes} минут и работает один раз. "
        "Если вы не запрашивали смену пароля, просто удалите это письмо.",
    )
    return {"detail": FORGOT_MESSAGE}


@router.post("/password/reset", response_model=LoginResponse)
def reset_password(body: ResetRequest, db: DbSession) -> LoginResponse:
    """Новый пароль по ссылке из письма. Все прежние входы на других устройствах закрываются."""
    now = datetime.now(UTC)
    record = db.scalar(
        select(PasswordResetToken).where(
            PasswordResetToken.token_hash == hash_reset_token(body.token)
        )
    )
    user = db.get(User, record.user_id) if record else None
    if (
        record is None
        or user is None
        or record.used_at is not None
        or record.expires_at < now
        or user.status is not AccountStatus.ACTIVE
    ):
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST, "Ссылка устарела или уже использована. Запросите новую"
        )
    if problem := password_problem(body.password, user.email):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, problem)
    if user.role is Role.ADMIN and len(body.password) < 12:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "Пароль администратора должен быть не короче 12 символов",
        )

    user.password_hash = hash_password(body.password)
    user.sessions_valid_after = now
    if user.application.get("invited"):
        user.application = {k: v for k, v in user.application.items() if k != "invited"}
    # Остальные непогашенные ссылки этого пользователя тоже перестают работать
    for other in db.scalars(
        select(PasswordResetToken).where(
            PasswordResetToken.user_id == user.id, PasswordResetToken.used_at.is_(None)
        )
    ):
        other.used_at = now
    db.commit()
    audit.record("auth.password_reset", user)
    # Администратор после смены пароля входит заново, с кодом из письма
    if user.role is Role.ADMIN:
        return LoginResponse()
    return LoginResponse(access_token=_token_for(user).access_token)


@router.post("/logout-all", response_model=TokenResponse)
def logout_all(user: CurrentUser, db: DbSession) -> TokenResponse:
    """Закрыть входы на всех устройствах. Текущее устройство получает новый токен."""
    user.sessions_valid_after = datetime.now(UTC)
    db.commit()
    audit.record("auth.logout_all", user)
    return _token_for(user)
