"""Загрузка графа возможностей из YAML в БД. Идемпотентна: пересоздаёт данные графа."""

import hashlib
from datetime import date, timedelta

from sqlalchemy import delete, insert
from sqlalchemy.orm import Session

from app.graph.schema import GraphData, OpportunityIn, load_graph_data
from app.models.collect import SeenPage
from app.models.graph import (
    EducationProgram,
    Municipality,
    Opportunity,
    OpportunityFormat,
    Organization,
    Profession,
    PublicationStatus,
    Skill,
    employer_professions,
    opportunity_professions,
    opportunity_skills,
    profession_skills,
    program_professions,
)
from app.models.journey import Diagnostic, Hypothesis

LONG_FORMATS = {OpportunityFormat.CLUB, OpportunityFormat.COURSE}


def _offset(key: str, span: int) -> int:
    """Стабильное «случайное» смещение по id — даты одинаковы при каждом запуске сида."""
    return int(hashlib.sha256(key.encode()).hexdigest(), 16) % span


def demo_dates(opp: OpportunityIn, today: date) -> tuple[date, date, date]:
    """Демонстрационные даты события относительно дня загрузки: (начало, конец, актуально до)."""
    if opp.format in LONG_FORMATS:
        start = today + timedelta(days=7 + _offset(opp.id, 21))
        end = start + timedelta(days=120)
    elif opp.format is OpportunityFormat.TARGET_TRAINING:
        start = today + timedelta(days=30 + _offset(opp.id, 60))
        end = start + timedelta(days=150)
    else:
        start = today + timedelta(days=3 + _offset(opp.id, 75))
        end = start
    return start, end, end + timedelta(days=30)


def load_graph(db: Session, data: GraphData | None = None, today: date | None = None) -> None:
    """Полная перезагрузка графа (демо-сид).

    Гипотезы ссылаются на профессии графа, поэтому пользовательские диагностики
    сбрасываются вместе с ним. В рабочем режиме граф меняется точечно — через кабинет
    партнёра и модерацию, а не перезагрузкой.
    """
    data = data or load_graph_data()
    today = today or date.today()

    # события сборщика удаляются вместе с графом — страницы надо будет прочитать заново
    db.execute(delete(SeenPage))
    db.execute(delete(Hypothesis))
    db.execute(delete(Diagnostic))
    for table in (
        opportunity_skills,
        opportunity_professions,
        program_professions,
        employer_professions,
        profession_skills,
    ):
        db.execute(delete(table))
    for model in (Opportunity, EducationProgram, Organization, Profession, Skill, Municipality):
        db.execute(delete(model))
    db.flush()

    db.add_all(Municipality(**m.model_dump()) for m in data.municipalities)
    db.add_all(Skill(**s.model_dump()) for s in data.skills)
    db.flush()

    for p in data.professions:
        db.add(
            Profession(
                id=p.id,
                name=p.name,
                sector=p.sector,
                description=p.description,
                riasec=p.riasec,
                klimov=p.klimov,
                subjects=p.subjects,
                demand=p.demand,
                salary_from=p.salary[0],
                salary_to=p.salary[1],
            )
        )
    db.flush()
    ps_rows = [
        {"profession_id": p.id, "skill_id": sid, "weight": w}
        for p in data.professions
        for sid, w in {**dict.fromkeys(p.subjects, 0.6), **p.skills}.items()
    ]
    db.execute(insert(profession_skills), ps_rows)

    for o in data.organizations:
        db.add(
            Organization(
                id=o.id,
                name=o.name,
                short_name=o.short_name,
                kind=o.kind,
                municipality_id=o.municipality,
                website=o.website,
                description=o.description,
                is_partner=o.is_partner,
            )
        )
    db.flush()

    for o in data.organizations:
        if o.hires:
            db.execute(
                insert(employer_professions),
                [{"organization_id": o.id, "profession_id": pid} for pid in o.hires],
            )
        for prog in o.programs:
            db.add(
                EducationProgram(
                    id=prog.id,
                    name=prog.name,
                    code=prog.code,
                    level=prog.level,
                    organization_id=o.id,
                    exams=prog.exams,
                    after_grade=prog.after_grade,
                )
            )
        for opp in o.opportunities:
            start, end, valid = demo_dates(opp, today)
            db.add(
                Opportunity(
                    id=opp.id,
                    title=opp.title,
                    description=opp.description,
                    format=opp.format,
                    stage=opp.stage,
                    organization_id=o.id,
                    municipality_id=o.municipality,
                    grade_min=opp.grades[0],
                    grade_max=opp.grades[1],
                    online=opp.online,
                    starts_on=start,
                    ends_on=end,
                    schedule=opp.schedule,
                    seats=opp.seats,
                    valid_until=valid,
                    status=PublicationStatus.PUBLISHED,
                    is_demo=True,
                    extra={},
                )
            )
    db.flush()

    for o in data.organizations:
        for prog in o.programs:
            db.execute(
                insert(program_professions),
                [{"program_id": prog.id, "profession_id": pid} for pid in prog.professions],
            )
        for opp in o.opportunities:
            db.execute(
                insert(opportunity_professions),
                [{"opportunity_id": opp.id, "profession_id": pid} for pid in opp.professions],
            )
            if opp.skills:
                db.execute(
                    insert(opportunity_skills),
                    [{"opportunity_id": opp.id, "skill_id": sid} for sid in opp.skills],
                )
    db.flush()
