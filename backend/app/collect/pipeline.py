"""Прогон источника: список → страницы событий → извлечение → проверка → очередь модерации."""

import hashlib
import logging
from dataclasses import dataclass, field
from datetime import UTC, date, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai.embeddings import Embedder, get_embedder
from app.collect import html
from app.collect.extract import Extracted, extract, find_municipality
from app.collect.fetch import Fetcher, FetchError
from app.collect.linking import link_professions
from app.collect.sources import SourceConfig
from app.models.collect import CollectorRun, SeenPage
from app.models.graph import (
    DataOrigin,
    Municipality,
    Opportunity,
    Organization,
    PublicationStatus,
)
from app.partners.service import OpportunityData, PartnerError, create_opportunity, suggest

log = logging.getLogger(__name__)
MAX_DAYS_AHEAD = 365


@dataclass
class PageResult:
    url: str
    outcome: str  # created | duplicate | rejected | not_event | unchanged | skipped | error
    reason: str | None = None
    event: Extracted | None = None
    opportunity_id: str | None = None


@dataclass
class RunResult:
    source: str
    pages: list[PageResult] = field(default_factory=list)
    errors: list[str] = field(default_factory=list)

    def count(self, outcome: str) -> int:
        return sum(p.outcome == outcome for p in self.pages)


def _organization(db: Session, cfg: SourceConfig, text: str) -> Organization | None:
    if cfg.organization:
        return db.get(Organization, cfg.organization)
    # агрегатор: ищем организатора по полному или короткому названию в тексте
    low = text.lower()
    for org in db.scalars(select(Organization).order_by(func.length(Organization.name).desc())):
        if org.name.lower() in low or org.short_name.lower() in low:
            return org
    return None


def _ref_date(doc: html.Document, today: date) -> date:
    if doc.published:
        try:
            return date.fromisoformat(doc.published)
        except ValueError:
            pass
    return today


def process_page(
    db: Session,
    cfg: SourceConfig,
    url: str,
    page_html: str,
    today: date,
    embedder: Embedder,
    munis: dict[str, str],
    write: bool = True,
) -> PageResult:
    doc = html.document(page_html)
    ev = extract(db, doc, _ref_date(doc, today), today, munis)
    if ev is None:
        return PageResult(url, "not_event", "на странице нет анонса будущего мероприятия")
    if (ev.starts_on - today).days > MAX_DAYS_AHEAD:
        return PageResult(url, "rejected", "дата больше чем через год — вероятно, ошибка", ev)
    text = f"{doc.title}\n{doc.text}"
    org = _organization(db, cfg, text)
    if org is None:
        return PageResult(url, "rejected", "организатор не найден в графе", ev)
    municipality = ev.municipality_id or cfg.municipality or org.municipality_id
    if ev.municipality_id is None and (m := find_municipality(text, munis)):
        municipality = m[0]

    hint = suggest(db, ev.title, ev.description, embedder)
    if hint.duplicates:
        dup = hint.duplicates[0]
        return PageResult(url, "duplicate", f"похоже на «{dup[1]}» ({dup[2]})", ev, dup[0])
    profession_ids = link_professions(db, f"{ev.title}. {ev.description}", hint.professions)
    if not profession_ids:
        return PageResult(url, "rejected", "не удалось связать с профессиями графа", ev)

    data = OpportunityData(
        title=ev.title[:255],
        description=ev.description,
        format=ev.format,
        grade_min=ev.grade_min,
        grade_max=ev.grade_max,
        municipality_id=municipality,
        online=ev.online,
        starts_on=ev.starts_on,
        ends_on=ev.ends_on,
        profession_ids=profession_ids,
        skill_ids=[s[0] for s in hint.skills[:3]],
    )
    if not write:
        return PageResult(url, "created", "предпросмотр: будет отправлено на модерацию", ev)
    try:
        opp = create_opportunity(
            db,
            org,
            data,
            embedder,
            origin=DataOrigin.COLLECTED,
            extra={"source_id": cfg.id, "evidence": ev.evidence, "extracted_by": ev.method},
            # найденное событие актуально до своей даты — потом уходит из маршрутов само
            valid_until=ev.ends_on or ev.starts_on,
        )
    except PartnerError as exc:
        return PageResult(url, "rejected", str(exc), ev)
    opp.source_url = url
    opp.source_checked_at = datetime.now(UTC)
    return PageResult(url, "created", None, ev, opp.id)


def run_source(
    db: Session,
    cfg: SourceConfig,
    fetcher: Fetcher,
    today: date | None = None,
    embedder: Embedder | None = None,
    write: bool = True,
) -> RunResult:
    today = today or date.today()
    embedder = embedder or get_embedder()
    munis = {m.id: m.name for m in db.scalars(select(Municipality))}
    result = RunResult(cfg.id)

    candidates: list[str] = []
    for listing in cfg.listing_urls(today):
        try:
            page = fetcher.get(listing)
        except FetchError as exc:
            result.errors.append(str(exc))
            continue
        if page.status >= 400:
            result.errors.append(f"{listing}: HTTP {page.status}")
            continue
        candidates += [u for u in html.links(page.html, page.url) if cfg.wants(u)]
    known = set(
        db.scalars(select(Opportunity.source_url).where(Opportunity.source_url.is_not(None)))
    )

    for url in list(dict.fromkeys(candidates))[: cfg.max_pages]:
        if url in known:
            result.pages.append(PageResult(url, "unchanged", "уже в базе"))
            continue
        if not fetcher.allowed(url):
            result.pages.append(PageResult(url, "skipped", "закрыто правилами robots.txt"))
            continue
        try:
            page = fetcher.get(url)
        except FetchError as exc:
            result.pages.append(PageResult(url, "error", str(exc)))
            continue
        if page.status >= 400:
            result.pages.append(PageResult(url, "error", f"HTTP {page.status}"))
            continue
        digest = hashlib.sha256(page.html.encode()).hexdigest()
        seen = db.get(SeenPage, url)
        if seen is not None and seen.content_hash == digest:
            result.pages.append(PageResult(url, "unchanged", seen.reason))
            continue
        res = process_page(db, cfg, url, page.html, today, embedder, munis, write=write)
        result.pages.append(res)
        if write:
            db.merge(
                SeenPage(
                    url=url,
                    source_id=cfg.id,
                    content_hash=digest,
                    outcome=res.outcome,
                    reason=res.reason,
                    opportunity_id=res.opportunity_id if res.outcome == "created" else None,
                )
            )
            db.flush()

    if write:
        db.add(
            CollectorRun(
                source_id=cfg.id,
                finished_at=datetime.now(UTC),
                pages=len(result.pages),
                created=result.count("created"),
                duplicates=result.count("duplicate"),
                rejected=result.count("rejected"),
                errors=result.errors
                + [f"{p.url}: {p.reason}" for p in result.pages if p.outcome == "error"],
            )
        )
        db.flush()
    return result


# ---------- актуальность ----------


@dataclass
class LinkCheck:
    checked: int = 0
    archived: list[tuple[str, str]] = field(default_factory=list)
    failed: list[str] = field(default_factory=list)


def _archive(opp: Opportunity, reason: str, report: LinkCheck) -> None:
    opp.status = PublicationStatus.ARCHIVED
    opp.extra = {**opp.extra, "archived_reason": reason}
    report.archived.append((opp.id, reason))


def check_links(db: Session, fetcher: Fetcher, today: date | None = None) -> LinkCheck:
    """Ежедневно: прошедшие события — в архив, пропавшие со страниц-источников — тоже."""
    today = today or date.today()
    report = LinkCheck()
    active = db.scalars(
        select(Opportunity).where(
            Opportunity.origin != DataOrigin.DEMO,
            Opportunity.status.in_([PublicationStatus.PUBLISHED, PublicationStatus.PENDING]),
        )
    )
    for opp in active:
        end = opp.ends_on or (opp.starts_on if opp.origin is DataOrigin.COLLECTED else None)
        if end is not None and end < today:
            _archive(opp, "мероприятие прошло", report)
            continue
        if not opp.source_url:
            continue
        report.checked += 1
        try:
            page = fetcher.get(opp.source_url)
        except FetchError as exc:
            # сеть или сайт временно недоступны — не архивируем, но считаем сбои
            fails = int(str(opp.extra.get("link_failures", 0))) + 1
            opp.extra = {**opp.extra, "link_failures": fails}
            report.failed.append(f"{opp.id}: {exc}")
            if fails >= 3:
                _archive(opp, "страница-источник недоступна три проверки подряд", report)
            continue
        if page.status in (404, 410):
            _archive(opp, f"страница-источник удалена (HTTP {page.status})", report)
            continue
        opp.source_checked_at = datetime.now(UTC)
        opp.extra = {**opp.extra, "link_failures": 0}
    return report
