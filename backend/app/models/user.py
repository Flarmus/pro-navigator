import enum
import uuid

from sqlalchemy import Enum, ForeignKey, SmallInteger, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class Role(enum.StrEnum):
    STUDENT = "student"
    COUNSELOR = "counselor"
    PARTNER = "partner"
    ADMIN = "admin"


class User(TimestampMixin, Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    full_name: Mapped[str] = mapped_column(String(255))
    role: Mapped[Role] = mapped_column(
        Enum(Role, name="user_role", values_callable=lambda e: [m.value for m in e])
    )

    # Поля школьника
    grade: Mapped[int | None] = mapped_column(SmallInteger)
    municipality: Mapped[str | None] = mapped_column(String(120))
    school: Mapped[str | None] = mapped_column(String(255))
    counselor_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )

    # Поле партнёра: организация, от имени которой он публикует данные
    organization_id: Mapped[str | None] = mapped_column(
        ForeignKey("organizations.id", ondelete="SET NULL")
    )

    counselor: Mapped["User | None"] = relationship(remote_side=[id], back_populates="students")
    students: Mapped[list["User"]] = relationship(back_populates="counselor")
