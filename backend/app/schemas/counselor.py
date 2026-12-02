import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from app.models.graph import Stage
from app.models.journey import HypothesisStatus, RouteChangeAction
from app.schemas.diagnostics import DiagnosticOut
from app.schemas.graph import ORM
from app.schemas.routes import EventOut, RouteOut


class HypothesisSummary(BaseModel):
    id: uuid.UUID
    rank: int
    profession: str
    confidence: float
    status: HypothesisStatus


class StudentSummary(BaseModel):
    id: uuid.UUID
    full_name: str
    grade: int | None
    school: str | None
    municipality: str | None
    diagnostic_at: datetime | None
    last_activity: datetime | None
    hypotheses: list[HypothesisSummary]
    steps_done: int
    steps_total: int
    feedback_count: int
    flags: list[str]  # причины обратить внимание


class StudentProfileOut(ORM):
    id: uuid.UUID
    full_name: str
    grade: int | None
    school: str | None
    municipality: str | None


class RouteChangeOut(ORM):
    id: uuid.UUID
    hypothesis_id: uuid.UUID
    action: RouteChangeAction
    summary: str
    created_at: datetime


class JournalEntry(BaseModel):
    """Единая лента: изменения уверенности и статуса, правки маршрута, комментарии."""

    at: datetime
    hypothesis_id: uuid.UUID
    profession: str
    kind: Literal["event", "route", "comment"]
    text: str
    actor: str | None
    event: EventOut | None = None


class StudentDetail(BaseModel):
    student: StudentProfileOut
    diagnostic: DiagnosticOut | None
    routes: list[RouteOut]
    journal: list[JournalEntry]


class StepCreateIn(BaseModel):
    stage: Stage
    title: str | None = Field(default=None, max_length=255)
    note: str | None = Field(default=None, max_length=1000)
    opportunity_id: str | None = None


class StepEditIn(BaseModel):
    title: str | None = Field(default=None, max_length=255)
    note: str | None = Field(default=None, max_length=1000)
    stage: Stage | None = None


class MoveIn(BaseModel):
    direction: Literal["up", "down"]


class StatusIn(BaseModel):
    status: HypothesisStatus
    comment: str | None = Field(default=None, max_length=500)


class CommentIn(BaseModel):
    text: str = Field(min_length=1, max_length=1000)
    step_id: uuid.UUID | None = None
