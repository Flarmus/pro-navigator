"""Путь школьника: диагностика → гипотезы → маршруты → обратная связь и пересчёт."""

import enum
import uuid
from datetime import datetime

from sqlalchemy import DateTime, Enum, Float, ForeignKey, SmallInteger, String, Text, func
from sqlalchemy.dialects.postgresql import ARRAY, ENUM, JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin
from app.models.graph import (
    EducationProgram,
    Opportunity,
    Organization,
    Profession,
    Stage,
)
from app.models.user import User


class DiagnosticSource(enum.StrEnum):
    QUESTIONNAIRE = "questionnaire"  # встроенный короткий тест
    MANUAL = "manual"  # ввод результатов вручную
    IMPORT = "import"  # загрузка файла внешней диагностики


class HypothesisStatus(enum.StrEnum):
    TESTING = "testing"  # в проверке
    CONFIRMED = "confirmed"  # подтверждается
    DOUBTFUL = "doubtful"  # под вопросом
    REJECTED = "rejected"  # не подтвердилась


class StepKind(enum.StrEnum):
    OPPORTUNITY = "opportunity"  # событие из графа: экскурсия, проба, кружок…
    PROGRAM = "program"  # образовательная программа
    EMPLOYER = "employer"  # работодатель региона
    CUSTOM = "custom"  # шаг, добавленный профориентологом вручную


class StepStatus(enum.StrEnum):
    PLANNED = "planned"
    DONE = "done"
    SKIPPED = "skipped"


class StepOrigin(enum.StrEnum):
    SYSTEM = "system"  # построен автоматически
    COUNSELOR = "counselor"  # добавлен или изменён профориентологом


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
    steps: Mapped[list["RouteStep"]] = relationship(
        back_populates="hypothesis", order_by="RouteStep.position", cascade="all, delete-orphan"
    )
    events: Mapped[list["HypothesisEvent"]] = relationship(
        back_populates="hypothesis",
        order_by="HypothesisEvent.created_at",
        cascade="all, delete-orphan",
    )
    route_changes: Mapped[list["RouteChange"]] = relationship(
        order_by="RouteChange.created_at", cascade="all, delete-orphan"
    )
    comments: Mapped[list["Comment"]] = relationship(
        order_by="Comment.created_at", cascade="all, delete-orphan"
    )


class RouteStep(TimestampMixin, Base):
    """Шаг персонального маршрута проверки гипотезы."""

    __tablename__ = "route_steps"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    hypothesis_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("hypotheses.id", ondelete="CASCADE"), index=True
    )
    # Тип route_stage уже создан таблицей opportunities — переиспользуем его.
    stage: Mapped[Stage] = mapped_column(
        ENUM(
            Stage,
            name="route_stage",
            create_type=False,
            values_callable=lambda e: [m.value for m in e],
        )
    )
    position: Mapped[int] = mapped_column(SmallInteger)
    kind: Mapped[StepKind] = mapped_column(_enum(StepKind, "step_kind"))
    opportunity_id: Mapped[str | None] = mapped_column(
        ForeignKey("opportunities.id", ondelete="SET NULL")
    )
    program_id: Mapped[str | None] = mapped_column(ForeignKey("programs.id", ondelete="SET NULL"))
    organization_id: Mapped[str | None] = mapped_column(
        ForeignKey("organizations.id", ondelete="SET NULL")
    )
    title: Mapped[str] = mapped_column(String(255))
    note: Mapped[str | None] = mapped_column(Text)  # почему этот шаг / комментарий наставника
    status: Mapped[StepStatus] = mapped_column(
        _enum(StepStatus, "step_status"), default=StepStatus.PLANNED
    )
    origin: Mapped[StepOrigin] = mapped_column(
        _enum(StepOrigin, "step_origin"), default=StepOrigin.SYSTEM
    )

    hypothesis: Mapped[Hypothesis] = relationship(back_populates="steps")
    feedback: Mapped["Feedback | None"] = relationship(back_populates="step", uselist=False)
    opportunity: Mapped[Opportunity | None] = relationship()
    program: Mapped[EducationProgram | None] = relationship()
    organization: Mapped[Organization | None] = relationship()


class Feedback(Base):
    """Отзыв школьника после шага маршрута (профпробы, экскурсии, кружка)."""

    __tablename__ = "feedback"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    step_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("route_steps.id", ondelete="CASCADE"), unique=True
    )
    student_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), index=True
    )
    # Шкалы 1..5
    interest: Mapped[int] = mapped_column(SmallInteger)  # было интересно
    competence: Mapped[int] = mapped_column(SmallInteger)  # получалось
    environment: Mapped[int] = mapped_column(SmallInteger)  # понравились люди и обстановка
    future: Mapped[int] = mapped_column(SmallInteger)  # представляю себя в этой профессии
    comment: Mapped[str | None] = mapped_column(Text)
    sentiment: Mapped[float] = mapped_column(Float, default=0.0)
    signals: Mapped[list[dict[str, object]]] = mapped_column(JSONB, default=list)
    evidence: Mapped[float] = mapped_column(Float)  # итоговая сила свидетельства −1..1
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    step: Mapped[RouteStep] = relationship(back_populates="feedback")


class EventKind(enum.StrEnum):
    CREATED = "created"
    FEEDBACK = "feedback"  # пересчёт после отзыва на эту гипотезу
    SPILLOVER = "spillover"  # пересчёт после отзыва на другую гипотезу (общие навыки)
    COUNSELOR = "counselor"  # правка профориентолога


class HypothesisEvent(Base):
    """Журнал изменений гипотезы: уверенность и статус до и после, с причиной."""

    __tablename__ = "hypothesis_events"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    hypothesis_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("hypotheses.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[EventKind] = mapped_column(_enum(EventKind, "event_kind"))
    actor_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    confidence_before: Mapped[float] = mapped_column(Float)
    confidence_after: Mapped[float] = mapped_column(Float)
    status_before: Mapped[HypothesisStatus] = mapped_column(
        ENUM(
            HypothesisStatus,
            name="hypothesis_status",
            create_type=False,
            values_callable=lambda e: [m.value for m in e],
        )
    )
    status_after: Mapped[HypothesisStatus] = mapped_column(
        ENUM(
            HypothesisStatus,
            name="hypothesis_status",
            create_type=False,
            values_callable=lambda e: [m.value for m in e],
        )
    )
    reason: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    hypothesis: Mapped[Hypothesis] = relationship(back_populates="events")


class RouteChangeAction(enum.StrEnum):
    ADD = "add"
    EDIT = "edit"
    REMOVE = "remove"
    MOVE = "move"
    REBUILD = "rebuild"


class RouteChange(Base):
    """Журнал правок маршрута: кто, что и когда изменил."""

    __tablename__ = "route_changes"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    hypothesis_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("hypotheses.id", ondelete="CASCADE"), index=True
    )
    actor_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    action: Mapped[RouteChangeAction] = mapped_column(
        _enum(RouteChangeAction, "route_change_action")
    )
    summary: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    actor: Mapped[User | None] = relationship()


class Comment(Base):
    """Комментарий профориентолога к гипотезе или шагу маршрута (видит школьник)."""

    __tablename__ = "comments"

    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    hypothesis_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("hypotheses.id", ondelete="CASCADE"), index=True
    )
    step_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("route_steps.id", ondelete="CASCADE")
    )
    author_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    text: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    author: Mapped[User | None] = relationship()
