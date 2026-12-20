import logging
from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, Request, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import CurrentUser, DbSession
from app.core.config import get_settings
from app.core.ratelimit import RateLimiter
from app.core.security import (
    create_access_token,
    hash_password,
    password_problem,
    verify_password,
)
from app.models.graph import Municipality, Organization
from app.models.user import AccountStatus, Role, User
from app.schemas.auth import (
    LoginRequest,
    OptionOut,
    RegisterOptions,
    RegisterRequest,
    RegisterResponse,
    TokenResponse,
    UserOut,
)

log = logging.getLogger(__name__)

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

PENDING_MESSAGE = "Заявка отправлена. Администратор проверит её и откроет доступ"
BLOCKED_MESSAGE = {
    AccountStatus.PENDING: "Заявка ещё на рассмотрении у администратора",
    AccountStatus.REJECTED: "Доступ не одобрен. Обратитесь к администратору системы",
}


def _token_for(user: User) -> TokenResponse:
    return TokenResponse(access_token=create_access_token(str(user.id), user.role.value))


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, db: DbSession, request: Request) -> TokenResponse:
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
        if not login_limiter.hit(key):
            raise HTTPException(
                status.HTTP_429_TOO_MANY_REQUESTS, "Слишком много попыток входа, подождите 5 минут"
            )
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Неверный email или пароль")
    if user.status is not AccountStatus.ACTIVE:
        raise HTTPException(status.HTTP_403_FORBIDDEN, BLOCKED_MESSAGE[user.status])
    return _token_for(user)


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
    log.info("registration role=%s status=%s user=%s", role.value, user.status.value, user.id)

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
