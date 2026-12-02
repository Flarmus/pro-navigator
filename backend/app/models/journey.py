"""Путь школьника: диагностика → гипотезы (далее — маршруты и обратная связь)."""

import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, Float, ForeignKey, SmallInteger, String, Text, func
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin
from app.models.graph import Profession


class DiagnosticSource(enum.StrEnum):
    QUESTIONNAIRE = "questionnaire"  # встроенный короткий тест
    MANUAL = "manual"  # ввод результатов вручную
    IMPORT = "import"  # загрузка файла внешней диагностики


class HypothesisStatus(enum.StrEnum):
    TESTING = "testing"  # в проверке
    CONFIRMED = "confirmed"  # подтверждается
    DOUBTFUL = "doubtful"  # под вопросом
    REJECTED = "rejected"  # не подтвердилась


def _enum(cls: type[enum.Enum], name: str) -> Enum:
    return Enum(cls, name=name, values_callable=lambda e: [m.value for m in e])


class Diagnostic(Base):
    __tablename__ = "diagnostics"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    source: Mapped[DiagnosticSource] = mapped_column(_enum(DiagnosticSource, "diagnostic_source"))
    riasec: Mapped[list[float] | None] = mapped_column(ARRAY(Float))
    klimov: Mapped[list[float] | None] = mapped_column(ARRAY(Float))
    strong_subjects: Mapped[list[str]] = mapped_column(ARRAY(String), default=list)
    interests_text: Mapped[str | None] = mapped_column(Text)
    signals: Mapped[list[dict[str, object]]] = mapped_column(JSONB, default=list)
    raw: Mapped[dict[str, object]] = mapped_column(JSONB, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    hypotheses: Mapped[list["Hypothesis"]] = relationship(
        back_populates="diagnostic", order_by="Hypothesis.rank"
    )


class Hypothesis(TimestampMixin, Base):
    __tablename__ = "hypotheses"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    diagnostic_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("diagnostics.id", ondelete="CASCADE")
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    profession_id: Mapped[str] = mapped_column(ForeignKey("professions.id"))
    rank: Mapped[int] = mapped_column(SmallInteger)
    score: Mapped[float] = mapped_column(Float)
    components: Mapped[dict[str, float]] = mapped_column(JSONB)
    confidence: Mapped[float] = mapped_column(Float)
    status: Mapped[HypothesisStatus] = mapped_column(
        _enum(HypothesisStatus, "hypothesis_status"), default=HypothesisStatus.TESTING
    )
    explanation: Mapped[dict[str, object]] = mapped_column(JSONB)
    explanation_source: Mapped[str] = mapped_column(String(160))

    diagnostic: Mapped[Diagnostic] = relationship(back_populates="hypotheses")
    profession: Mapped[Profession] = relationship()
