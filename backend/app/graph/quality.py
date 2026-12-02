"""Проверка качества и согласованности графа возможностей, загруженного в БД.

Ошибки (error) означают сломанные данные; предупреждения (warning) — неполный путь к профессии,
из-за которого маршрут будет короче, чем мог бы.
"""

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date
from typing import Literal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.graph import (
    EducationProgram,
    Municipality,
    Opportunity,
    OpportunityFormat,
    Organization,
    Profession,
    PublicationStatus,
    Skill,
    Stage,
    employer_professions,
    opportunity_professions,
    program_professions,
)

Level = Literal["error", "warning"]


@dataclass
class Issue:
    level: Level
    code: str
    message: str
    node: str


@dataclass
class QualityReport:
    counts: dict[str, int]
    issues: list[Issue] = field(default_factory=list)
    coverage: dict[str, float] = field(default_factory=dict)

    @property
    def errors(self) -> int:
        return sum(i.level == "error" for i in self.issues)

    @property
    def warnings(self) -> int:
        return sum(i.level == "warning" for i in self.issues)

    @property
    def ok(self) -> bool:
        return self.errors == 0


def check_graph(db: Session, today: date | None = None) -> QualityReport:
    today = today or date.today()

    def count(model: type[object]) -> int:
        return db.scalar(select(func.count()).select_from(model)) or 0

    report = QualityReport(
        counts={
            "municipalities": count(Municipality),
            "skills": count(Skill),
            "professions": count(Profession),
            "organizations": count(Organization),
            "programs": count(EducationProgram),
            "opportunities": count(Opportunity),
        }
    )
    add = report.issues.append

    published = list(
        db.scalars(select(Opportunity).where(Opportunity.status == PublicationStatus.PUBLISHED))
    )

    # --- проверки возможностей ---
    linked_opps = set(db.scalars(select(opportunity_professions.c.opportunity_id)))
    for o in published:
        if o.id not in linked_opps:
            add(
                Issue(
                    "error",
                    "opp_no_profession",
                    f"«{o.title}» не связана ни с одной профессией",
                    o.id,
                )
            )
        if o.grade_min > o.grade_max:
            add(
                Issue(
                    "error",
                    "opp_grades",
                    f"«{o.title}»: некорректный диапазон классов",
                    o.id,
                )
            )
        if o.starts_on and o.ends_on and o.starts_on > o.ends_on:
            add(
                Issue(
                    "error",
                    "opp_dates",
                    f"«{o.title}»: дата начала позже даты окончания",
                    o.id,
                )
            )
        if o.valid_until < today:
            add(
                Issue(
                    "warning",
                    "opp_stale",
                    f"«{o.title}»: данные устарели, требуется подтверждение партнёра",
                    o.id,
                )
            )

    # --- полнота пути для каждой профессии ---
    stages_by_prof: dict[str, set[Stage]] = defaultdict(set)
    rows = db.execute(
        select(opportunity_professions.c.profession_id, Opportunity.stage, Opportunity.format)
        .join(Opportunity, Opportunity.id == opportunity_professions.c.opportunity_id)
        .where(Opportunity.status == PublicationStatus.PUBLISHED, Opportunity.valid_until >= today)
    )
    target_training: set[str] = set()
    for prof_id, stage, fmt in rows:
        stages_by_prof[prof_id].add(stage)
        if fmt is OpportunityFormat.TARGET_TRAINING:
            target_training.add(prof_id)
    with_program = set(db.scalars(select(program_professions.c.profession_id)))
    with_employer = set(db.scalars(select(employer_professions.c.profession_id)))

    professions = list(db.scalars(select(Profession).order_by(Profession.name)))
    full_path = 0
    for p in professions:
        stages = stages_by_prof[p.id]
        problems = 0
        if Stage.TRY not in stages:
            add(
                Issue(
                    "warning",
                    "prof_no_trial",
                    f"{p.name}: нет профессиональной пробы",
                    p.id,
                )
            )
            problems += 1
        if Stage.DISCOVER not in stages:
            add(
                Issue(
                    "warning",
                    "prof_no_discover",
                    f"{p.name}: нет экскурсии или лекции",
                    p.id,
                )
            )
            problems += 1
        if p.id not in with_program and p.id not in target_training:
            add(
                Issue(
                    "error",
                    "prof_no_education",
                    f"{p.name}: нет образовательной программы в регионе",
                    p.id,
                )
            )
            problems += 1
        if p.id not in with_employer:
            add(
                Issue(
                    "error",
                    "prof_no_employer",
                    f"{p.name}: нет работодателя в регионе",
                    p.id,
                )
            )
            problems += 1
        full_path += problems == 0

    # --- организации без активности ---
    active_orgs = {o.organization_id for o in published}
    has_programs = set(db.scalars(select(EducationProgram.organization_id)))
    hiring = set(db.scalars(select(employer_professions.c.organization_id)))
    for org in db.scalars(select(Organization)):
        if org.id not in active_orgs | has_programs | hiring:
            add(
                Issue(
                    "warning",
                    "org_inactive",
                    f"{org.short_name}: нет ни программ, ни возможностей",
                    org.id,
                )
            )

    n = len(professions) or 1
    report.coverage = {
        "full_path": round(full_path / n, 3),
        "with_trial": round(sum(Stage.TRY in stages_by_prof[p.id] for p in professions) / n, 3),
        "with_program": round(sum(p.id in with_program for p in professions) / n, 3),
        "with_employer": round(sum(p.id in with_employer for p in professions) / n, 3),
    }
    return report
