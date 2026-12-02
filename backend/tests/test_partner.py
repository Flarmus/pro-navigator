from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.graph import Opportunity, PublicationStatus
from app.partners.service import confirm_actual, freshness
from tests.conftest import auth_headers

START = (date.today() + timedelta(days=20)).isoformat()
NEW = {
    "title": "Мастерская беспилотников для начинающих",
    "description": "Собираем квадрокоптер с нуля, паяем полётный контроллер и учимся пилотировать.",
    "format": "club",
    "grade_min": 7,
    "grade_max": 11,
    "municipality_id": "ekb",
    "starts_on": START,
    "schedule": "по средам",
    "seats": 12,
    "profession_ids": ["aircraft_technician"],
    "skill_ids": ["electronics"],
}
CSV = """title;description;format;grade_min;grade_max;municipality;starts_on;professions
Лекция «Как устроен промышленный робот»;Инженер рассказывает, где работают роботы-манипуляторы и как их программируют;лекция;7;11;Екатеринбург;{d};
Робоквантум;Конструирование и программирование роботов, участие в соревнованиях;кружок;5;11;Екатеринбург;;
Проба без города;Описание достаточно длинное, чтобы пройти проверку длины текста;профпроба;8;11;Атлантида;;
"""


@pytest.fixture(scope="module")
def partner(seeded: None) -> None:
    """У демо-партнёра есть организация (Кванториум)."""


def test_freshness_and_confirmation() -> None:
    today = date(2026, 12, 1)
    opp = Opportunity(valid_until=today - timedelta(days=1), ends_on=None, extra={})
    assert freshness(opp, today) == "stale"
    opp.valid_until = today + timedelta(days=5)
    assert freshness(opp, today) == "expiring"
    confirm_actual(opp, today)
    assert freshness(opp, today) == "fresh"
    assert opp.extra["confirmed_on"] == "2026-12-01"


def test_partner_publishes_through_moderation(partner: None, client: TestClient) -> None:
    headers = auth_headers(client, "partner")
    me = client.get("/api/partner/me", headers=headers).json()
    assert me["organization"]["id"] == "kvant-ekb"

    created = client.post("/api/partner/opportunities", json=NEW, headers=headers)
    assert created.status_code == 201, created.text
    opp = created.json()
    assert opp["status"] == "pending" and opp["stage"] == "deepen"
    assert opp["valid_until"] > START

    # до модерации событие не видно в графе
    graph = client.get("/api/graph/opportunities?profession=aircraft_technician").json()
    assert opp["id"] not in {o["id"] for o in graph}

    admin = auth_headers(client, "admin")
    queue = client.get("/api/moderation/queue", headers=admin).json()
    assert opp["id"] in {o["id"] for o in queue}
    approved = client.post(f"/api/moderation/{opp['id']}", json={"approve": True}, headers=admin)
    assert approved.json()["status"] == "published"
    graph = client.get("/api/graph/opportunities?profession=aircraft_technician").json()
    assert opp["id"] in {o["id"] for o in graph}

    # содержательная правка снова уходит на модерацию
    edited = client.put(
        f"/api/partner/opportunities/{opp['id']}", json={**NEW, "seats": 20}, headers=headers
    )
    assert edited.json()["status"] == "pending"
    rejected = client.post(
        f"/api/moderation/{opp['id']}",
        json={"approve": False, "comment": "Уточните адрес"},
        headers=admin,
    ).json()
    assert rejected["status"] == "rejected" and rejected["moderation_comment"] == "Уточните адрес"


def test_validation_and_ownership(partner: None, client: TestClient) -> None:
    headers = auth_headers(client, "partner")
    bad = {**NEW, "grade_min": 10, "grade_max": 8}
    assert client.post("/api/partner/opportunities", json=bad, headers=headers).status_code == 422
    unknown = {**NEW, "profession_ids": ["astronaut"]}
    assert (
        client.post("/api/partner/opportunities", json=unknown, headers=headers).status_code == 422
    )
    # чужое событие (УрФУ) партнёр Кванториума править не может
    foreign = client.post("/api/partner/opportunities/urfu-robot-trial/confirm", headers=headers)
    assert foreign.status_code == 404
    student = auth_headers(client)
    assert client.get("/api/partner/me", headers=student).status_code == 403


def test_confirm_actual_keeps_publication(partner: None, client: TestClient) -> None:
    headers = auth_headers(client, "partner")
    with SessionLocal() as db:
        opp = db.scalar(
            select(Opportunity).where(
                Opportunity.organization_id == "kvant-ekb",
                Opportunity.status == PublicationStatus.PUBLISHED,
            )
        )
        assert opp is not None
        opp.valid_until = date.today() - timedelta(days=3)
        db.commit()
        opp_id = opp.id
    listed = client.get("/api/partner/opportunities", headers=headers).json()
    assert listed[0]["freshness"] == "stale", "устаревшие — первыми"
    confirmed = client.post(f"/api/partner/opportunities/{opp_id}/confirm", headers=headers).json()
    assert confirmed["freshness"] == "fresh" and confirmed["status"] == "published"


def test_csv_import_preview_and_commit(partner: None, client: TestClient) -> None:
    headers = auth_headers(client, "partner")
    text = CSV.format(d=START)
    preview = client.post("/api/partner/import", json={"csv": text}, headers=headers).json()
    status = [r["status"] for r in preview]
    assert status == ["ok", "duplicate", "error"]
    assert preview[0]["auto_linked"] and preview[0]["professions"], "ИИ подобрал профессии"
    assert "Атлантида" in preview[2]["message"]
    assert all(r["opportunity_id"] is None for r in preview), "предпросмотр ничего не создаёт"

    done = client.post(
        "/api/partner/import", json={"csv": text, "dry_run": False}, headers=headers
    ).json()
    assert done[0]["opportunity_id"]
    mine = {o["id"]: o for o in client.get("/api/partner/opportunities", headers=headers).json()}
    assert mine[done[0]["opportunity_id"]]["status"] == "pending"


def test_api_token_is_limited_to_partner_api(partner: None, client: TestClient) -> None:
    headers = auth_headers(client, "partner")
    token = client.post("/api/partner/token", headers=headers).json()["token"]
    api = {"Authorization": f"Bearer {token}"}
    assert client.get("/api/partner/opportunities", headers=api).status_code == 200
    assert client.get("/api/auth/me", headers=api).status_code == 403
