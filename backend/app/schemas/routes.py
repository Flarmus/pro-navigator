import uuid
from datetime import date

from pydantic import BaseModel

from app.models.graph import OpportunityFormat, OrgKind, ProgramLevel, Stage
from app.models.journey import HypothesisStatus, StepKind, StepOrigin, StepStatus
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


class ProgramCard(ORM):
    id: str
    name: str
    code: str
    level: ProgramLevel
    exams: list[str]
    after_grade: int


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


class HypothesisBrief(ORM):
    id: uuid.UUID
    rank: int
    confidence: float
    status: HypothesisStatus
    profession: ProfessionBrief


class RouteOut(ORM):
    hypothesis: HypothesisBrief
    steps: list[RouteStepOut]


class StepStatusIn(BaseModel):
    status: StepStatus
