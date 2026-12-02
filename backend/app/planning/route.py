"""Персональный маршрут проверки гипотезы: обход графа по стадиям.

Для профессии гипотезы собираются связанные узлы графа (возможности, программы, работодатели)
и на каждой стадии «узнать → попробовать → углубиться → выбрать обучение → работодатель»
отбираются лучшие варианты для конкретного школьника: класс, муниципалитет, расстояние, сроки.
Каждый шаг получает пояснение, почему он выбран, — маршрут объясним без LLM.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.graph import (
    EducationProgram,
    Municipality,
    Opportunity,
    OpportunityFormat,
    Organization,
    PublicationStatus,
    Skill,
    Stage,
    employer_professions,
    opportunity_professions,
    program_professions,
)
from app.models.journey import Hypothesis, RouteStep, StepKind, StepOrigin, StepStatus

STAGE_ORDER = [Stage.DISCOVER, Stage.TRY, Stage.DEEPEN, Stage.CHOOSE, Stage.EMPLOYER]
# Сколько шагов-событий берём на стадии; на «выбрать» и «работодатель» добавляются ещё
# программы и организации.
OPPORTUNITY_LIMIT = {
    Stage.DISCOVER: 2,
    Stage.TRY: 2,
    Stage.DEEPEN: 1,
    Stage.CHOOSE: 1,
    Stage.EMPLOYER: 1,
}
PROGRAM_LIMIT = 2
EMPLOYER_LIMIT = 2
NEAR_KM = 60.0  # характерное расстояние, на котором выезд ещё реален для школьника
EXAM_LABEL = {"creative": "творческое испытание"}  # вступительные вне ЕГЭ

FORMAT_LABEL = {
    OpportunityFormat.EXCURSION: "Экскурсия",
    OpportunityFormat.LECTURE: "Лекция",
    OpportunityFormat.TRIAL: "Профпроба",
    OpportunityFormat.CLUB: "Кружок",
    OpportunityFormat.PROJECT: "Проект",
    OpportunityFormat.OLYMPIAD: "Олимпиада",
    OpportunityFormat.OPEN_DAY: "День открытых дверей",
    OpportunityFormat.COURSE: "Курс",
    OpportunityFormat.INTERNSHIP: "Стажировка",
    OpportunityFormat.TARGET_TRAINING: "Целевое обучение",
}

MONTHS = [
    "января", "февраля", "марта", "апреля", "мая", "июня",
    "июля", "августа", "сентября", "октября", "ноября", "декабря",
]  # fmt: skip


def human_date(d: date) -> str:
    return f"{d.day} {MONTHS[d.month - 1]}"


def distance_km(a: Municipality, b: Municipality) -> float:
    """Расстояние по большому кругу между центрами муниципалитетов."""
    lat1, lon1, lat2, lon2 = map(math.radians, (a.lat, a.lon, b.lat, b.lon))
    h = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    )
    return 6371 * 2 * math.asin(math.sqrt(h))


@dataclass
class StudentContext:
    grade: int | None
    home: Municipality | None
    today: date


def _place(ctx: StudentContext, where: Municipality, online: bool = False) -> tuple[float, str]:
    """Оценка доступности 0..1 и человекочитаемое пояснение."""
    if online:
        return 0.85, "онлайн"
    if ctx.home is None:
        return 0.7, where.name
    if where.id == ctx.home.id:
        return 1.0, f"рядом, {where.name}"
    km = distance_km(ctx.home, where)
    return 0.75 * math.exp(-km / NEAR_KM * 0.5), f"{where.name}, ~{round(km)} км"


def _opportunity_score(ctx: StudentContext, opp: Opportunity) -> tuple[float, str]:
    place, where = _place(ctx, opp.municipality, opp.online)
    score = place
    parts = [FORMAT_LABEL[opp.format], where]
    if opp.starts_on:
        days = (opp.starts_on - ctx.today).days
        score += 0.15 * math.exp(-max(days, 0) / 45)  # ближайшие события чуть выше
        parts.append(
            f"с {human_date(opp.starts_on)}"
            if opp.format in (OpportunityFormat.CLUB, OpportunityFormat.COURSE)
            else human_date(opp.starts_on)
        )
    if opp.organization.is_partner:
        score += 0.05
    return score, " · ".join(parts)


def _pick_diverse[T](
    scored: list[tuple[float, str, T]], limit: int, org_of: Callable[[T], str]
) -> list[tuple[float, str, T]]:
    """Лучшие по оценке, но не больше одного шага от одной организации, пока есть альтернативы."""
    ranked = sorted(scored, key=lambda x: -x[0])
    chosen: list[tuple[float, str, T]] = []
    seen: set[str] = set()
    for item in ranked:
        org = org_of(item[2])
        if org not in seen:
            chosen.append(item)
            seen.add(org)
        if len(chosen) == limit:
            return chosen
    for item in ranked:
        if item not in chosen:
            chosen.append(item)
        if len(chosen) == limit:
            break
    return chosen


def plan_steps(db: Session, profession_id: str, ctx: StudentContext) -> list[RouteStep]:
    """Строит системные шаги маршрута (без сохранения)."""
    opps = list(
        db.scalars(
            select(Opportunity)
            .join(opportunity_professions)
            .where(
                opportunity_professions.c.profession_id == profession_id,
                Opportunity.status == PublicationStatus.PUBLISHED,
                Opportunity.valid_until >= ctx.today,
            )
            .options(
                selectinload(Opportunity.municipality),
                selectinload(Opportunity.organization),
            )
        )
    )
    if ctx.grade is not None:
        opps = [o for o in opps if o.grade_min <= ctx.grade <= o.grade_max]

    steps: list[RouteStep] = []
    by_stage: dict[Stage, list[tuple[float, str, Opportunity]]] = {s: [] for s in STAGE_ORDER}
    for opp in opps:
        score, note = _opportunity_score(ctx, opp)
        by_stage[opp.stage].append((score, note, opp))

    programs = list(
        db.scalars(
            select(EducationProgram)
            .join(program_professions)
            .where(program_professions.c.profession_id == profession_id)
            .options(
                selectinload(EducationProgram.organization).selectinload(Organization.municipality)
            )
        )
    )
    employers = list(
        db.scalars(
            select(Organization)
            .join(employer_professions)
            .where(employer_professions.c.profession_id == profession_id)
            .options(selectinload(Organization.municipality))
        )
    )

    for stage in STAGE_ORDER:
        chosen = _pick_diverse(
            by_stage[stage],
            OPPORTUNITY_LIMIT[stage],
            lambda o: o.organization_id,
        )
        steps.extend(
            RouteStep(
                stage=stage,
                kind=StepKind.OPPORTUNITY,
                opportunity_id=opp.id,
                organization_id=opp.organization_id,
                title=opp.title,
                note=note,
            )
            for _, note, opp in chosen
        )
        if stage is Stage.CHOOSE:
            subjects = {sid: name for sid, name in db.execute(select(Skill.id, Skill.name))}
            steps.extend(_program_steps(ctx, programs, subjects))
        if stage is Stage.EMPLOYER:
            steps.extend(_employer_steps(ctx, employers))

    for i, step in enumerate(steps):
        step.position = i
        step.origin = StepOrigin.SYSTEM
    return steps


def _program_steps(
    ctx: StudentContext, programs: list[EducationProgram], subjects: dict[str, str]
) -> list[RouteStep]:
    """Программы обучения: девятиклассникам — колледж после 9-го и вуз после 11-го."""
    scored: list[tuple[float, str, EducationProgram]] = []
    for p in programs:
        if ctx.grade is not None and ctx.grade >= 10 and p.after_grade == 9:
            continue
        place, where = _place(ctx, p.organization.municipality)
        exams = (
            "после 9 класса"
            if p.after_grade == 9
            else "ЕГЭ: " + ", ".join(subjects.get(e, EXAM_LABEL.get(e, e)).lower() for e in p.exams)
            if p.exams
            else "после 11 класса"
        )
        scored.append((place, f"{p.organization.short_name} · {where} · {exams}", p))
    if ctx.grade is not None and ctx.grade <= 9:
        # Показываем обе траектории, если они есть: СПО после 9-го и высшее после 11-го.
        best: list[tuple[float, str, EducationProgram]] = []
        for after in (9, 11):
            options = sorted((s for s in scored if s[2].after_grade == after), key=lambda x: -x[0])
            best.extend(options[:1])
        rest = sorted((s for s in scored if s not in best), key=lambda x: -x[0])
        chosen = (best + rest)[:PROGRAM_LIMIT]
    else:
        chosen = _pick_diverse(scored, PROGRAM_LIMIT, lambda p: p.organization_id)
    return [
        RouteStep(
            stage=Stage.CHOOSE,
            kind=StepKind.PROGRAM,
            program_id=p.id,
            organization_id=p.organization_id,
            title=f"{p.code} {p.name}",
            note=note,
        )
        for _, note, p in chosen
    ]


def _employer_steps(ctx: StudentContext, employers: list[Organization]) -> list[RouteStep]:
    scored = []
    for org in employers:
        place, where = _place(ctx, org.municipality)
        scored.append((place + (0.05 if org.is_partner else 0), where, org))
    scored.sort(key=lambda x: -x[0])
    return [
        RouteStep(
            stage=Stage.EMPLOYER,
            kind=StepKind.EMPLOYER,
            organization_id=org.id,
            title=org.short_name,
            note=f"Работодатель в регионе · {where}",
        )
        for _, where, org in scored[:EMPLOYER_LIMIT]
    ]


def build_route(db: Session, hypothesis: Hypothesis, ctx: StudentContext) -> list[RouteStep]:
    """Пересобирает системные шаги маршрута. Шаги профориентолога и отмеченные
    школьником (пройдено / пропущено) сохраняются."""
    keep = [
        s
        for s in hypothesis.steps
        if s.origin is StepOrigin.COUNSELOR or s.status is not StepStatus.PLANNED
    ]
    kept_refs = {(s.opportunity_id, s.program_id, s.organization_id, s.kind) for s in keep}
    fresh = [
        s
        for s in plan_steps(db, hypothesis.profession_id, ctx)
        if (s.opportunity_id, s.program_id, s.organization_id, s.kind) not in kept_refs
    ]
    merged = sorted(
        keep + fresh, key=lambda s: (STAGE_ORDER.index(s.stage), s.origin is StepOrigin.SYSTEM)
    )
    hypothesis.steps = merged
    for i, step in enumerate(merged):
        step.position = i
    db.flush()
    return merged
