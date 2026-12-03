"""Сборщик на имитации сайта: сеть не нужна, страницы отдаёт httpx.MockTransport."""

from collections.abc import Iterator
from datetime import date, timedelta
from typing import Any

import httpx
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai.llm import LLMResult
from app.collect import extract as extract_mod
from app.collect.dates import find_dates
from app.collect.fetch import Fetcher
from app.collect.html import document
from app.collect.pipeline import check_links, run_source
from app.collect.sources import SourceConfig, load_sources
from app.core.config import get_settings
from app.models.collect import CollectorRun, SeenPage
from app.models.graph import DataOrigin, Opportunity, PublicationStatus

MONTHS = "января февраля марта апреля мая июня июля августа сентября октября ноября декабря"


def ru(d: date) -> str:
    return f"{d.day} {MONTHS.split()[d.month - 1]}"


TODAY = date.today()
SOON = TODAY + timedelta(days=12)
PAST = TODAY - timedelta(days=40)
SITE = "https://kvant.example.ru"


def article(title: str, body: str, published: date = TODAY) -> str:
    return f"""<html><head><title>{title} — Кванториум</title>
    <meta property="article:published_time" content="{published.isoformat()}T10:00:00">
    </head><body><nav><a href="/">Главная</a></nav>
    <article><h1>{title}</h1>{body}</article>
    <footer>При копировании ссылка обязательна</footer></body></html>"""


PAGES = {
    "/robots.txt": "User-agent: *\nDisallow: /private/",
    "/novosti/": """<html><body><h1>Новости</h1>
        <a href="/novosti/master-klass-drony/">Мастер-класс</a>
        <a href="/novosti/itogi-hakatona/">Итоги</a>
        <a href="/novosti/priem-zayavok/">Заявки</a>
        <a href="/private/secret/">Закрыто</a>
        <a href="/novosti/page/2/">2</a>
        <a href="https://other.example.ru/x">Чужой сайт</a></body></html>""",
    "/novosti/master-klass-drony/": article(
        "Мастер-класс «Соберём квадрокоптер»",
        f"<p>Приглашаем школьников 7–11 классов на мастер-класс по сборке и пилотированию "
        f"беспилотников. Занятие состоится {ru(SOON)} в 16:00 в Кванториуме, Екатеринбург, "
        f"ул. Гагарина, 1. Участники соберут дрон и научатся программировать полётный контроллер.</p>",
    ),
    "/novosti/itogi-hakatona/": article(
        "Итоги хакатона",
        f"<p>{ru(PAST)} прошёл хакатон, победители получили дипломы. Поздравляем команды!</p>",
        published=PAST,
    ),
    "/novosti/priem-zayavok/": article(
        "Набор на конкурс",
        f"<p>Приём заявок на конкурс проектов до {ru(SOON)}. Подробности позже.</p>",
    ),
    "/private/secret/": article("Секрет", f"<p>Мастер-класс {ru(SOON)}</p>"),
}


def make_fetcher(pages: dict[str, str], hits: list[str] | None = None) -> Fetcher:
    def handler(request: httpx.Request) -> httpx.Response:
        if hits is not None:
            hits.append(request.url.path)
        body = pages.get(request.url.path)
        if body is None:
            return httpx.Response(404, text="not found", headers={"content-type": "text/html"})
        ctype = "text/plain" if request.url.path.endswith(".txt") else "text/html; charset=utf-8"
        return httpx.Response(200, text=body, headers={"content-type": ctype})

    return Fetcher(delay=0, transport=httpx.MockTransport(handler), sleep=lambda _: None)


CFG = SourceConfig(
    id="test-kvant",
    name="Тест",
    start_urls=(f"{SITE}/novosti/",),
    organization="kvant-ekb",
    municipality="ekb",
)


@pytest.fixture
def no_llm(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(extract_mod, "complete_json", lambda *a, **k: None)


@pytest.fixture
def clean(db: Session) -> Iterator[None]:
    yield
    db.rollback()


def test_russian_dates() -> None:
    ref = date(2026, 12, 3)
    found = find_dates("Дни открытых дверей с 8 июня по 13 июля, начало в 18:00", ref)
    assert (found[0].start, found[0].end) == (date(2027, 6, 8), date(2027, 7, 13))
    assert find_dates("Событие состоится 26 декабря", ref)[0].start == date(2026, 12, 26)
    assert find_dates("Хакатон 3–5 марта 2027 года", ref)[0].end == date(2027, 3, 5)
    assert find_dates("Финал 30 февраля", ref) == []


def test_sources_file_is_valid() -> None:
    sources = load_sources()
    assert {s.id for s in sources} >= {"kvant-ekb", "itcube-ekb", "navigator-r66"}
    nav = next(s for s in sources if s.id == "navigator-r66")
    urls = nav.listing_urls(date(2026, 12, 3))
    assert any("year=2027&month=1" in u for u in urls), "следующий месяц календаря"


def test_document_takes_article_text() -> None:
    doc = document(PAGES["/novosti/master-klass-drony/"])
    assert doc.title == "Мастер-класс «Соберём квадрокоптер»"
    assert "Главная" not in doc.text and "копировании" not in doc.text
    assert doc.published == TODAY.isoformat()


def test_collects_only_real_future_events(seeded: None, db: Session, no_llm: None) -> None:
    hits: list[str] = []
    res = run_source(db, CFG, make_fetcher(PAGES, hits), today=TODAY)
    by_path = {p.url.removeprefix(SITE): p for p in res.pages}

    assert "/private/secret/" not in hits, "robots.txt соблюдается"
    assert all("/page/" not in u for u in by_path), "служебные ссылки пропускаются"
    assert by_path["/novosti/itogi-hakatona/"].outcome == "not_event"
    assert by_path["/novosti/priem-zayavok/"].outcome == "not_event", (
        "срок заявок — не дата события"
    )

    created = by_path["/novosti/master-klass-drony/"]
    assert created.outcome == "created", created.reason
    opp = db.get(Opportunity, created.opportunity_id)
    assert opp is not None
    assert opp.status is PublicationStatus.PENDING, "найденное идёт на модерацию"
    assert opp.origin is DataOrigin.COLLECTED and not opp.is_demo
    assert opp.source_url == f"{SITE}/novosti/master-klass-drony/"
    assert opp.starts_on == SOON and opp.valid_until == SOON
    assert (opp.grade_min, opp.grade_max) == (7, 11)
    assert opp.format.value == "trial" and opp.municipality_id == "ekb"
    evidence: dict[str, Any] = opp.extra["evidence"]  # type: ignore[assignment]
    assert ru(SOON) in evidence["date"] and "7–11 классов" in evidence["grades"]
    assert opp.description.startswith("Приглашаем школьников"), "описание — цитата, не пересказ"
    assert opp.professions, "ИИ связал событие с профессиями графа"

    run = db.scalar(select(CollectorRun).where(CollectorRun.source_id == "test-kvant"))
    assert run is not None and run.created == 1

    # второй прогон ничего не дублирует
    again = run_source(db, CFG, make_fetcher(PAGES), today=TODAY)
    assert again.count("created") == 0
    assert db.get(SeenPage, f"{SITE}/novosti/itogi-hakatona/") is not None


def test_llm_answer_needs_matching_quotes(
    seeded: None, db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    doc = document(PAGES["/novosti/master-klass-drony/"])
    honest = {
        "is_event": True,
        "title": "Мастер-класс «Соберём квадрокоптер»",
        "format": "trial",
        "starts_on": SOON.isoformat(),
        "evidence": {"date": f"Занятие состоится {ru(SOON)} в 16:00", "grades": "7–11 классов"},
    }
    invented = {**honest, "starts_on": (SOON + timedelta(days=1)).isoformat()}
    fake_quote = {**honest, "evidence": {"date": f"Начало {ru(SOON)} в Доме культуры"}}
    munis = {"ekb": "Екатеринбург"}

    def answer(data: dict[str, Any]) -> None:
        monkeypatch.setattr(
            extract_mod, "complete_json", lambda *a, **k: LLMResult(data, "test-model", False)
        )

    answer(honest)
    ev = extract_mod.by_llm(db, doc, TODAY, TODAY, munis)
    assert ev is not None and ev.method == "llm:test-model" and ev.starts_on == SOON
    answer(invented)
    assert extract_mod.by_llm(db, doc, TODAY, TODAY, munis) is None, "дата не совпала с цитатой"
    answer(fake_quote)
    assert extract_mod.by_llm(db, doc, TODAY, TODAY, munis) is None, "цитаты нет на странице"
    # при отказе LLM работает разбор по правилам
    assert extract_mod.extract(db, doc, TODAY, TODAY, munis) is not None


def test_aggregator_needs_known_organizer(seeded: None, db: Session, no_llm: None) -> None:
    pages = {
        "/robots.txt": "",
        "/list": '<a href="/activity/1">1</a><a href="/activity/2">2</a>',
        "/activity/1": article(
            "Экскурсия на завод",
            f"<p>Организатор: Неизвестный центр. Экскурсия {ru(SOON)} для 8–11 классов.</p>",
        ),
        "/activity/2": article(
            "Инженерная суббота в УрФУ",
            f"<p>Уральский федеральный университет приглашает на экскурсию по лабораториям "
            f"{ru(SOON)} школьников 9–11 классов, Екатеринбург.</p>",
        ),
    }
    cfg = SourceConfig(
        id="test-agg",
        name="Агрегатор",
        start_urls=("https://agg.example.ru/list",),
        link_pattern=r"/activity/\d+",
    )
    res = run_source(db, cfg, make_fetcher(pages), today=TODAY)
    outcome = {p.url.rsplit("/", 1)[-1]: p for p in res.pages}
    assert outcome["1"].outcome == "rejected" and "организатор" in (outcome["1"].reason or "")
    assert outcome["2"].outcome == "created", outcome["2"].reason
    opp = db.get(Opportunity, outcome["2"].opportunity_id)
    assert opp is not None and opp.organization_id == "urfu"


def test_link_check_archives_gone_and_past(seeded: None, db: Session, no_llm: None) -> None:
    res = run_source(db, CFG, make_fetcher(PAGES), today=TODAY)
    opp_id = next(p.opportunity_id for p in res.pages if p.outcome == "created")
    gone = {k: v for k, v in PAGES.items() if "master-klass" not in k}
    report = check_links(db, make_fetcher(gone), today=TODAY)
    opp = db.get(Opportunity, opp_id)
    assert opp is not None and opp.status is PublicationStatus.ARCHIVED
    assert (opp_id, "страница-источник удалена (HTTP 404)") in report.archived

    # прошедшее событие уходит в архив без запросов к сайту
    later = check_links(db, make_fetcher(PAGES), today=SOON + timedelta(days=1))
    assert all(reason == "мероприятие прошло" for _, reason in later.archived)


def test_demo_data_hidden_in_production_mode(
    seeded: None, client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    all_opps = client.get("/api/graph/opportunities").json()
    assert any(o["origin"] == "demo" for o in all_opps)
    monkeypatch.setattr(get_settings(), "show_demo_data", False)
    real = client.get("/api/graph/opportunities").json()
    assert all(o["origin"] != "demo" for o in real)


def test_moderator_sees_source_and_quotes(
    seeded: None, db: Session, client: TestClient, no_llm: None
) -> None:
    from tests.conftest import auth_headers

    run_source(db, CFG, make_fetcher(PAGES), today=TODAY)
    db.commit()
    admin = auth_headers(client, "admin")
    queue = client.get("/api/moderation/queue", headers=admin).json()
    found = [o for o in queue if o["origin"] == "collected"]
    assert found and found[0]["source_url"].startswith(SITE)
    assert ru(SOON) in found[0]["evidence"]["date"]
    sources = client.get("/api/moderation/sources", headers=admin).json()
    assert {s["id"] for s in sources} >= {"kvant-ekb", "navigator-r66"}
    # чистим за собой: тест коммитил
    for o in found:
        db.delete(db.get(Opportunity, o["id"]))
    for page in db.scalars(select(SeenPage).where(SeenPage.source_id == "test-kvant")):
        db.delete(page)
    for r in db.scalars(select(CollectorRun).where(CollectorRun.source_id == "test-kvant")):
        db.delete(r)
    db.commit()
