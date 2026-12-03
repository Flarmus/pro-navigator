from datetime import date, datetime

from pydantic import BaseModel, Field

from app.models.graph import DataOrigin, OpportunityFormat, PublicationStatus, Stage
from app.schemas.graph import MunicipalityOut, ProfessionBrief, SkillOut
from app.schemas.routes import OrganizationCard


class PartnerOpportunityIn(BaseModel):
    title: str = Field(min_length=5, max_length=255)
    description: str = Field(min_length=20, max_length=2000)
    format: OpportunityFormat
    grade_min: int = Field(ge=1, le=11)
    grade_max: int = Field(ge=1, le=11)
    municipality_id: str
    online: bool = False
    starts_on: date | None = None
    ends_on: date | None = None
    schedule: str | None = Field(default=None, max_length=255)
    seats: int | None = Field(default=None, gt=0)
    profession_ids: list[str] = Field(min_length=1, max_length=8)
    skill_ids: list[str] = Field(default_factory=list, max_length=10)


class PartnerOpportunityOut(BaseModel):
    id: str
    title: str
    description: str
    format: OpportunityFormat
    stage: Stage
    grade_min: int
    grade_max: int
    municipality: MunicipalityOut
    online: bool
    starts_on: date | None
    ends_on: date | None
    schedule: str | None
    seats: int | None
    valid_until: date
    status: PublicationStatus
    is_demo: bool
    professions: list[ProfessionBrief]
    skills: list[SkillOut]
    freshness: str  # fresh | expiring | stale
    in_routes: int
    moderation_comment: str | None
    organization: str
    origin: DataOrigin
    source_url: str | None
    source_checked_at: datetime | None
    evidence: dict[str, str] = Field(default_factory=dict)  # цитаты со страницы-источника
    extracted_by: str | None = None


class CollectorRunOut(BaseModel):
    started_at: datetime
    pages: int
    created: int
    duplicates: int
    rejected: int
    errors: list[str]


class SeenPageOut(BaseModel):
    url: str
    outcome: str
    reason: str | None
    fetched_at: datetime


class SourceOut(BaseModel):
    id: str
    name: str
    start_urls: list[str]
    organization: str | None
    last_run: CollectorRunOut | None
    recent: list[SeenPageOut]


class PartnerDashboard(BaseModel):
    organization: OrganizationCard
    counts: dict[str, int]  # по статусам + expiring/stale + in_routes


class SuggestIn(BaseModel):
    title: str = Field(min_length=3, max_length=255)
    description: str = Field(default="", max_length=2000)
    exclude_id: str | None = None


class Scored(BaseModel):
    id: str
    name: str
    similarity: float


class DuplicateOut(BaseModel):
    id: str
    title: str
    organization: str
    similarity: float


class SuggestOut(BaseModel):
    professions: list[Scored]
    skills: list[Scored]
    duplicates: list[DuplicateOut]


class ImportIn(BaseModel):
    csv: str = Field(min_length=10, max_length=200_000)
    dry_run: bool = True


class ImportRowOut(BaseModel):
    line: int
    title: str
    status: str
    message: str | None
    professions: list[str]
    auto_linked: bool
    opportunity_id: str | None


class ModerationIn(BaseModel):
    approve: bool
    comment: str | None = Field(default=None, max_length=500)


class ApiTokenOut(BaseModel):
    token: str
    expires_days: int
