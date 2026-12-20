import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from app.models.graph import OrgKind
from app.models.user import AccountStatus, Role


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class LoginResponse(BaseModel):
    """Либо токен входа, либо требование ввести код из письма (для администраторов)."""

    access_token: str | None = None
    token_type: str = "bearer"
    code_required: bool = False
    code_token: str | None = None


class CodeRequest(BaseModel):
    code_token: str
    code: str = Field(min_length=4, max_length=12)


class ForgotRequest(BaseModel):
    email: EmailStr


class ResetRequest(BaseModel):
    token: str = Field(min_length=10, max_length=200)
    password: str = Field(min_length=8, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    full_name: str
    role: Role
    grade: int | None = None
    municipality: str | None = None
    school: str | None = None


# Администратора нельзя зарегистрировать через форму: его создаёт оператор системы.
RegisterRole = Literal["student", "counselor", "partner"]


class RegisterRequest(BaseModel):
    role: RegisterRole
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=2, max_length=255)
    municipality: str | None = Field(default=None, max_length=120)
    school: str | None = Field(default=None, max_length=255)
    grade: int | None = Field(default=None, ge=1, le=11)
    class_code: str | None = Field(default=None, max_length=16)
    position: str | None = Field(default=None, max_length=255)
    organization_id: str | None = Field(default=None, max_length=64)
    organization_name: str | None = Field(default=None, max_length=255)
    organization_kind: OrgKind | None = None
    consent_personal_data: bool = False
    guardian_consent: bool = False

    @field_validator(
        "full_name", "municipality", "school", "class_code", "position", "organization_name"
    )
    @classmethod
    def _strip(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = " ".join(value.split())
        return value or None


class RegisterResponse(BaseModel):
    status: AccountStatus
    message: str
    access_token: str | None = None


class OptionOut(BaseModel):
    id: str
    name: str


class RegisterOptions(BaseModel):
    municipalities: list[OptionOut]
    organizations: list[OptionOut]


class ApplicationOut(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    role: Role
    status: AccountStatus
    municipality: str | None
    school: str | None
    position: str | None
    organization_id: str | None
    organization_name: str | None
    organization_kind: OrgKind | None
    created_at: datetime


class ApproveIn(BaseModel):
    # Для партнёра: привязать к существующей организации графа вместо создания новой.
    organization_id: str | None = None


class ClassCodeOut(BaseModel):
    code: str


class AccessLogOut(BaseModel):
    id: int
    at: datetime
    actor_email: str | None
    actor_role: str | None
    action: str
    subject_id: uuid.UUID | None
    subject_name: str | None
    ip: str | None
    path: str | None


class DeleteAccountIn(BaseModel):
    password: str


class AdminOut(BaseModel):
    id: uuid.UUID
    email: str
    full_name: str
    invited: bool
    is_me: bool
    created_at: datetime


class InviteAdminIn(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=255)
