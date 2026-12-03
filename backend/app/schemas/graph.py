from datetime import date, datetime

from pydantic import BaseModel, ConfigDict

from app.models.graph import (
    DataOrigin,
    OpportunityFormat,
    OrgKind,
    ProgramLevel,
    PublicationStatus,
    Stage,
)


class ORM(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class MunicipalityOut(ORM):
    id: str
    name: str


class SkillOut(ORM):
    id: str
    name: str
    category: str


class OrganizationBrief(ORM):
    id: str
    short_name: str
    kind: OrgKind
    municipality_id: str


class ProfessionBrief(ORM):
    id: str
    name: str
    sector: str
    demand: float


class ProfessionOut(ProfessionBrief):
    description: str
    riasec: list[float]
    klimov: list[float]
    subjects: list[str]
    salary_from: int | None
    salary_to: int | None
    skills: list[SkillOut]
    employers: list[OrganizationBrief]


class ProgramOut(ORM):
    id: str
    name: str
    code: str
    level: ProgramLevel
    exams: list[str]
    after_grade: int
    organization: OrganizationBrief


class OpportunityOut(ORM):
    id: str
    title: str
    description: str
    format: OpportunityFormat
    stage: Stage
    organization: OrganizationBrief
    municipality: MunicipalityOut
    grade_min: int
    grade_max: int
    online: bool
    starts_on: date | None
    ends_on: date | None
    schedule: str | None
    seats: int | None
    valid_until: date
    status: PublicationStatus
    is_demo: bool
    origin: DataOrigin
    source_url: str | None
    source_checked_at: datetime | None
    professions: list[ProfessionBrief]
    skills: list[SkillOut]


class IssueOut(BaseModel):
    level: str
    code: str
    message: str
    node: str


class QualityOut(BaseModel):
    ok: bool
    errors: int
    warnings: int
    counts: dict[str, int]
    coverage: dict[str, float]
    issues: list[IssueOut]


class NetworkNode(BaseModel):
    id: str
    label: str
    type: str  # profession | skill | organization | opportunity | program
    group: str | None = None


class NetworkEdge(BaseModel):
    source: str
    target: str
    type: str


class NetworkOut(BaseModel):
    nodes: list[NetworkNode]
    edges: list[NetworkEdge]
