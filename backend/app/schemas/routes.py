import uuid
from datetime import date, datetime
from typing import Annotated

from pydantic import BaseModel, Field

from app.models.graph import DataOrigin, OpportunityFormat, OrgKind, ProgramLevel, Stage
from app.models.journey import EventKind, HypothesisStatus, StepKind, StepOrigin, StepStatus
from app.schemas.diagnostics import SignalOut
from app.schemas.graph import ORM, MunicipalityOut, ProfessionBrief


class OrganizationCard(ORM):
    id: str
    name: str
    short_name: str
    kind: OrgKind
    website: str | None
    is_partner: bool
    municipality: MunicipalityOut


class OpportunityCard(ORM):
    id: str
    title: str
    description: str
    format: OpportunityFormat
    municipality: MunicipalityOut
    online: bool
    starts_on: date | None
    ends_on: date | None
    schedule: str | None
    seats: int | None
    valid_until: date
    is_demo: bool
    origin: DataOrigin
    source_url: str | None
    source_checked_at: datetime | None


class ProgramCard(ORM):
    id: str
    name: str
    code: str
    level: ProgramLevel
    exams: list[str]
    after_grade: int


class FeedbackOut(ORM):
    id: uuid.UUID
    interest: int
    competence: int
    environment: int
    future: int
    comment: str | None
    sentiment: float
    evidence: float
    signals: list[SignalOut]
    created_at: datetime


class RouteStepOut(ORM):
    id: uuid.UUID
    stage: Stage
    position: int
    kind: StepKind
    title: str
    note: str | None
    status: StepStatus
    origin: StepOrigin
    opportunity: OpportunityCard | None
    program: ProgramCard | None
    organization: OrganizationCard | None
    feedback: FeedbackOut | None


class HypothesisBrief(ORM):
    id: uuid.UUID
    rank: int
    confidence: float
    status: HypothesisStatus
    profession: ProfessionBrief


class CommentOut(BaseModel):
    id: uuid.UUID
    step_id: uuid.UUID | None
    author: str | None
    text: str
    created_at: datetime


class RouteOut(ORM):
    hypothesis: HypothesisBrief
    steps: list[RouteStepOut]
    comments: list[CommentOut] = Field(default_factory=list)


class StepStatusIn(BaseModel):
    status: StepStatus


Scale = Annotated[int, Field(ge=1, le=5)]


class FeedbackIn(BaseModel):
    interest: Scale
    competence: Scale
    environment: Scale
    future: Scale
    comment: str | None = Field(default=None, max_length=1000)


class EventOut(ORM):
    id: uuid.UUID
    hypothesis_id: uuid.UUID
    kind: EventKind
    confidence_before: float
    confidence_after: float
    status_before: HypothesisStatus
    status_after: HypothesisStatus
    reason: str
    created_at: datetime


class ChangeOut(EventOut):
    profession: str


class FeedbackResult(BaseModel):
    feedback: FeedbackOut
    changes: list[ChangeOut]
