"""Данные партнёров: публикация возможностей, импорт CSV, ИИ-привязка к графу, модерация.

Партнёр (Кванториум, колледж, предприятие) публикует свои события сам. Чтобы граф оставался
согласованным, каждое событие:
- проходит те же проверки, что и исходные данные (класс, формат ↔ стадия, даты);
- привязывается к профессиям и навыкам графа — партнёр выбирает их сам или принимает
  подсказку ИИ (семантическая близость описания к профессиям и навыкам);
- проверяется на дубли по смыслу среди уже опубликованного;
- до публикации попадает на модерацию;
- имеет срок «данные актуальны до» — устаревшее событие перестаёт попадать в маршруты,
  пока партнёр не подтвердит актуальность.
"""

import csv
import io
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.ai.embeddings import Embedder, cosine, get_embedder
from app.ai.index import opportunity_text
from app.diagnostics.hypotheses import _vec
from app.graph.schema import FORMAT_STAGES
from app.models.graph import (
    DataOrigin,
    Municipality,
    Opportunity,
    OpportunityFormat,
    Organization,
    Profession,
    PublicationStatus,
    Skill,
    Stage,
)
from app.models.journey import RouteStep
from app.models.user import User

EXPIRING_DAYS = 14
CONFIRM_DAYS = 60  # на сколько продлевается актуальность при подтверждении
FORMAT_ALIASES = {
    "экскурсия": OpportunityFormat.EXCURSION,
    "лекция": OpportunityFormat.LECTURE,
    "профпроба": OpportunityFormat.TRIAL,
    "проба": OpportunityFormat.TRIAL,
    "кружок": OpportunityFormat.CLUB,
    "проект": OpportunityFormat.PROJECT,
    "олимпиада": OpportunityFormat.OLYMPIAD,
    "день открытых дверей": OpportunityFormat.OPEN_DAY,
    "курс": OpportunityFormat.COURSE,
    "стажировка": OpportunityFormat.INTERNSHIP,
    "целевое обучение": OpportunityFormat.TARGET_TRAINING,
}
CSV_COLUMNS = [
    "title",
    "description",
    "format",
    "grade_min",
    "grade_max",
    "municipality",
    "online",
    "starts_on",
    "ends_on",
    "schedule",
    "seats",
    "professions",
]


class PartnerError(ValueError):
    pass


def stage_for(fmt: OpportunityFormat) -> Stage:
    return next(iter(FORMAT_STAGES[fmt]))


def freshness(opp: Opportunity, today: date) -> str:
    if opp.valid_until < today:
        return "stale"
    if opp.valid_until <= today + timedelta(days=EXPIRING_DAYS):
        return "expiring"
    return "fresh"


def _thresholds(embedder: Embedder) -> tuple[float, float]:
    """(порог привязки к профессии, порог дубля) для конкретной модели эмбеддингов."""
    return (0.35, 0.9) if embedder.name == "fastembed" else (0.2, 0.75)


# ---------- ИИ-привязка и поиск дублей ----------


@dataclass
class Suggestion:
    professions: list[tuple[str, str, float]] = field(default_factory=list)
    skills: list[tuple[str, str, float]] = field(default_factory=list)
    duplicates: list[tuple[str, str, str, float]] = field(default_factory=list)


def suggest(
    db: Session,
    title: str,
    description: str,
    embedder: Embedder | None = None,
    exclude_id: str | None = None,
) -> Suggestion:
    embedder = embedder or get_embedder()
    vec = embedder.embed([f"{title}. {description}"])[0]
    link_min, dup_min = _thresholds(embedder)

    def rank(
        rows: list[tuple[str, str, Any]], k: int, minimum: float
    ) -> list[tuple[str, str, float]]:
        scored = [(i, n, round(cosine(vec, v), 3)) for i, n, v in rows if v is not None]
        return [x for x in sorted(scored, key=lambda x: -x[2])[:k] if x[2] >= minimum]

    profs = [(p.id, p.name, _vec(p.embedding)) for p in db.scalars(select(Profession))]
    skills = [(s.id, s.name, _vec(s.embedding)) for s in db.scalars(select(Skill))]
    result = Suggestion(rank(profs, 5, link_min), rank(skills, 5, link_min))

    others = db.scalars(
        select(Opportunity)
        .where(Opportunity.status != PublicationStatus.ARCHIVED)
        .options(selectinload(Opportunity.organization))
    )
    for o in others:
        if o.id == exclude_id or o.embedding is None:
            continue
        same_title = o.title.strip().lower() == title.strip().lower()
        sim = cosine(vec, _vec(o.embedding) or [])
        if same_title or sim >= dup_min:
            result.duplicates.append((o.id, o.title, o.organization.short_name, round(sim, 3)))
    result.duplicates.sort(key=lambda d: -d[3])
    return result


# ---------- создание и правка ----------


@dataclass
class OpportunityData:
    title: str
    description: str
    format: OpportunityFormat
    grade_min: int
    grade_max: int
    municipality_id: str
    online: bool = False
    starts_on: date | None = None
    ends_on: date | None = None
    schedule: str | None = None
    seats: int | None = None
    profession_ids: list[str] = field(default_factory=list)
    skill_ids: list[str] = field(default_factory=list)


def validate(db: Session, data: OpportunityData, today: date) -> None:
    if len(data.title.strip()) < 5:
        raise PartnerError("Название слишком короткое")
    if len(data.description.strip()) < 20:
        raise PartnerError("Опишите событие подробнее (от 20 символов)")
    if not 1 <= data.grade_min <= data.grade_max <= 11:
        raise PartnerError("Классы указаны неверно")
    if db.get(Municipality, data.municipality_id) is None:
        raise PartnerError("Неизвестный муниципалитет")
    if data.starts_on and data.ends_on and data.ends_on < data.starts_on:
        raise PartnerError("Дата окончания раньше даты начала")
    if data.ends_on and data.ends_on < today:
        raise PartnerError("Событие уже закончилось")
    if not data.profession_ids:
        raise PartnerError("Привяжите событие хотя бы к одной профессии")
    found = set(db.scalars(select(Profession.id).where(Profession.id.in_(data.profession_ids))))
    if missing := set(data.profession_ids) - found:
        raise PartnerError(f"Неизвестные профессии: {', '.join(sorted(missing))}")


def _valid_until(data: OpportunityData, today: date) -> date:
    end = data.ends_on or data.starts_on
    return (
        max(end + timedelta(days=30), today + timedelta(days=30))
        if end
        else today + timedelta(days=CONFIRM_DAYS)
    )


def _apply(db: Session, opp: Opportunity, data: OpportunityData, today: date) -> None:
    opp.title = data.title.strip()
    opp.description = data.description.strip()
    opp.format = data.format
    opp.stage = stage_for(data.format)
    opp.grade_min, opp.grade_max = data.grade_min, data.grade_max
    opp.municipality_id = data.municipality_id
    opp.online = data.online
    opp.starts_on, opp.ends_on = data.starts_on, data.ends_on
    opp.schedule = data.schedule or None
    opp.seats = data.seats
    opp.valid_until = _valid_until(data, today)
    opp.professions = list(
        db.scalars(select(Profession).where(Profession.id.in_(data.profession_ids)))
    )
    opp.skills = list(db.scalars(select(Skill).where(Skill.id.in_(data.skill_ids))))


def _index(db: Session, opp: Opportunity, embedder: Embedder) -> None:
    db.flush()
    db.refresh(opp, ["organization", "municipality"])
    opp.embedding = embedder.embed([opportunity_text(opp)])[0]


def create_opportunity(
    db: Session,
    org: Organization,
    data: OpportunityData,
    embedder: Embedder | None = None,
    origin: DataOrigin = DataOrigin.PARTNER,
    extra: dict[str, object] | None = None,
    valid_until: date | None = None,
) -> Opportunity:
    """Новое событие всегда уходит на модерацию — и от партнёра, и от сборщика."""
    today = date.today()
    validate(db, data, today)
    opp = Opportunity(
        id=f"{org.id}-{uuid.uuid4().hex[:8]}",
        organization_id=org.id,
        status=PublicationStatus.PENDING,
        is_demo=False,
        origin=origin,
        extra=extra or {},
    )
    _apply(db, opp, data, today)
    if valid_until is not None:
        opp.valid_until = valid_until
    db.add(opp)
    _index(db, opp, embedder or get_embedder())
    return opp


def update_opportunity(
    db: Session, opp: Opportunity, data: OpportunityData, embedder: Embedder | None = None
) -> Opportunity:
    today = date.today()
    validate(db, data, today)
    _apply(db, opp, data, today)
    # Содержательная правка снова проходит модерацию
    opp.status = PublicationStatus.PENDING
    opp.extra = {**opp.extra, "moderation_comment": None}
    _index(db, opp, embedder or get_embedder())
    return opp


def confirm_actual(opp: Opportunity, today: date | None = None) -> Opportunity:
    """«Данные актуальны»: продлевает срок без повторной модерации."""
    today = today or date.today()
    if opp.ends_on and opp.ends_on < today:
        raise PartnerError("Событие уже прошло — создайте новое или архивируйте это")
    limit = opp.ends_on + timedelta(days=30) if opp.ends_on else None
    target = today + timedelta(days=CONFIRM_DAYS)
    opp.valid_until = min(target, limit) if limit else target
    opp.extra = {**opp.extra, "confirmed_on": today.isoformat()}
    return opp


def moderate(opp: Opportunity, approve: bool, comment: str | None, moderator: User) -> Opportunity:
    if opp.status is not PublicationStatus.PENDING:
        raise PartnerError("Событие не ждёт модерации")
    opp.status = PublicationStatus.PUBLISHED if approve else PublicationStatus.REJECTED
    opp.extra = {
        **opp.extra,
        "moderation_comment": (comment or "").strip() or None,
        "moderated_by": moderator.full_name,
    }
    return opp


def route_usage(db: Session, opportunity_ids: list[str]) -> dict[str, int]:
    """Сколько раз событие стоит в маршрутах школьников — обратная связь для партнёра."""
    if not opportunity_ids:
        return {}
    rows = db.execute(
        select(RouteStep.opportunity_id, func.count())
        .where(RouteStep.opportunity_id.in_(opportunity_ids))
        .group_by(RouteStep.opportunity_id)
    )
    return {oid: n for oid, n in rows if oid is not None}


# ---------- импорт CSV ----------


@dataclass
class ImportRow:
    line: int
    title: str
    status: str  # ok | error | duplicate
    message: str | None = None
    professions: list[str] = field(default_factory=list)
    auto_linked: bool = False
    opportunity_id: str | None = None


def _parse_date(value: str) -> date | None:
    value = value.strip()
    if not value:
        return None
    for fmt in ("%Y-%m-%d", "%d.%m.%Y"):
        try:
            return datetime.strptime(value, fmt).date()
        except ValueError:
            continue
    raise PartnerError(f"Не удалось прочитать дату «{value}» (ожидается ГГГГ-ММ-ДД или ДД.ММ.ГГГГ)")


def _row_data(db: Session, row: dict[str, str], munis: dict[str, str]) -> OpportunityData:
    fmt_raw = (row.get("format") or "").strip().lower()
    try:
        fmt = FORMAT_ALIASES.get(fmt_raw) or OpportunityFormat(fmt_raw)
    except ValueError as exc:
        raise PartnerError(f"Неизвестный формат «{fmt_raw}»") from exc
    muni_raw = (row.get("municipality") or "").strip()
    muni = munis.get(muni_raw.lower()) or (muni_raw if db.get(Municipality, muni_raw) else None)
    if muni is None:
        raise PartnerError(f"Неизвестный муниципалитет «{muni_raw}»")
    try:
        grade_min = int(row.get("grade_min") or 1)
        grade_max = int(row.get("grade_max") or 11)
        seats = int(row["seats"]) if (row.get("seats") or "").strip() else None
    except ValueError as exc:
        raise PartnerError("Классы и число мест должны быть числами") from exc
    professions = [
        p.strip() for p in (row.get("professions") or "").replace(";", ",").split(",") if p.strip()
    ]
    return OpportunityData(
        title=(row.get("title") or "").strip(),
        description=(row.get("description") or "").strip(),
        format=fmt,
        grade_min=grade_min,
        grade_max=grade_max,
        municipality_id=muni,
        online=(row.get("online") or "").strip().lower() in {"да", "yes", "true", "1", "+"},
        starts_on=_parse_date(row.get("starts_on") or ""),
        ends_on=_parse_date(row.get("ends_on") or ""),
        schedule=(row.get("schedule") or "").strip() or None,
        seats=seats,
        profession_ids=professions,
    )


def import_csv(
    db: Session,
    org: Organization,
    text: str,
    dry_run: bool = True,
    embedder: Embedder | None = None,
) -> list[ImportRow]:
    """Импорт таблицы событий. Профессии можно не указывать — их подберёт ИИ."""
    embedder = embedder or get_embedder()
    sample = text[:2000]
    dialect = csv.Sniffer().sniff(sample, delimiters=",;\t") if sample.strip() else csv.excel
    reader = csv.DictReader(io.StringIO(text), dialect=dialect)
    missing = {"title", "description", "format", "municipality"} - set(reader.fieldnames or [])
    if missing:
        raise PartnerError(f"В таблице нет колонок: {', '.join(sorted(missing))}")

    munis = {m.name.lower(): m.id for m in db.scalars(select(Municipality))}
    names = {p.id: p.name for p in db.scalars(select(Profession))}
    by_name = {v.lower(): k for k, v in names.items()}
    seen_titles: set[str] = set()
    results: list[ImportRow] = []
    for line, row in enumerate(reader, start=2):
        title = (row.get("title") or "").strip()
        try:
            data = _row_data(db, row, munis)
            data.profession_ids = [by_name.get(p.lower(), p) for p in data.profession_ids]
            hint = suggest(db, data.title, data.description, embedder)
            auto = not data.profession_ids
            if auto:
                data.profession_ids = [pid for pid, _, _ in hint.professions[:2]]
            data.skill_ids = [sid for sid, _, _ in hint.skills[:3]]
            if title.lower() in seen_titles or hint.duplicates:
                dup = hint.duplicates[0] if hint.duplicates else None
                where = f"«{dup[1]}» ({dup[2]})" if dup else "строка выше"
                results.append(ImportRow(line, title, "duplicate", f"Похоже на {where}"))
                continue
            validate(db, data, date.today())
            seen_titles.add(title.lower())
            item = ImportRow(
                line,
                title,
                "ok",
                professions=[names[p] for p in data.profession_ids],
                auto_linked=auto,
            )
            if not dry_run:
                item.opportunity_id = create_opportunity(db, org, data, embedder).id
            results.append(item)
        except PartnerError as exc:
            results.append(ImportRow(line, title, "error", str(exc)))
    return results
