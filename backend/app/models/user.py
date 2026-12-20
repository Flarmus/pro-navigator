import enum
import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, SmallInteger, String, false, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class Role(enum.StrEnum):
    STUDENT = "student"
    COUNSELOR = "counselor"
    PARTNER = "partner"
    ADMIN = "admin"


class AccountStatus(enum.StrEnum):
    """Школьник активен сразу; профориентолог и партнёр ждут одобрения администратора."""

    ACTIVE = "active"
    PENDING = "pending"
    REJECTED = "rejected"


class User(TimestampMixin, Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    full_name: Mapped[str] = mapped_column(String(255))
    role: Mapped[Role] = mapped_column(
        Enum(Role, name="user_role", values_callable=lambda e: [m.value for m in e])
    )
    status: Mapped[AccountStatus] = mapped_column(
        Enum(AccountStatus, name="account_status", values_callable=lambda e: [m.value for m in e]),
        default=AccountStatus.ACTIVE,
        server_default=AccountStatus.ACTIVE.value,
    )

    # Согласие на обработку персональных данных (152-ФЗ): когда дано и подтвердил ли
    # школьник согласие родителя или законного представителя.
    consent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    guardian_consent: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())

    # Токены, выданные раньше этого момента, недействительны: смена пароля, «выйти везде».
    sessions_valid_after: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    # Данные заявки на регистрацию (организация партнёра, должность) для администратора.
    application: Mapped[dict[str, Any]] = mapped_column(
        JSONB, default=dict, server_default=text("'{}'::jsonb")
    )

    # Поля школьника
    grade: Mapped[int | None] = mapped_column(SmallInteger)
    municipality: Mapped[str | None] = mapped_column(String(120))
    school: Mapped[str | None] = mapped_column(String(255))
    counselor_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )

    # Поле профориентолога: код класса, по которому школьник привязывается к нему при регистрации
    class_code: Mapped[str | None] = mapped_column(String(16), unique=True)

    # Поле партнёра: организация, от имени которой он публикует данные
    organization_id: Mapped[str | None] = mapped_column(
        ForeignKey("organizations.id", ondelete="SET NULL")
    )

    counselor: Mapped["User | None"] = relationship(remote_side=[id], back_populates="students")
    students: Mapped[list["User"]] = relationship(back_populates="counselor")
