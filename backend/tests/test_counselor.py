from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.db.session import SessionLocal
from app.models.user import Role, User
from app.seed.journeys import seed_demo_students
from tests.conftest import auth_headers
from tests.test_routes import ROBOTICS


@pytest.fixture(scope="module")
def demo(seeded: None) -> None:
    with SessionLocal() as db:
        counselor = db.scalar(select(User).where(User.role == Role.COUNSELOR))
        assert counselor is not None
        seed_demo_students(db, counselor)
        db.commit()


def _artem_route(client: TestClient) -> tuple[dict[str, str], dict[str, Any]]:
    student = auth_headers(client)
    assert client.post("/api/diagnostics", json=ROBOTICS, headers=student).status_code == 201
    return student, client.get("/api/routes/me", headers=student).json()[0]


def test_students_list_with_attention_flags(demo: None, client: TestClient) -> None:
    headers = auth_headers(client, "counselor")
    students = client.get("/api/counselor/students", headers=headers).json()
    by_name = {s["full_name"]: s for s in students}
    assert {"Мария Ковалёва", "Даниил Сафин", "София Лебедева"} <= set(by_name)

    assert any("Нет активности" in f for f in by_name["Даниил Сафин"]["flags"])
    assert "Негативный отзыв после пробы" in by_name["София Лебедева"]["flags"]
    maria = by_name["Мария Ковалёва"]
    assert maria["feedback_count"] == 1 and maria["hypotheses"][0]["status"] == "confirmed"
    # кому нужно внимание — выше
    assert len(students[0]["flags"]) >= len(students[-1]["flags"])


def test_student_detail_and_journal(demo: None, client: TestClient) -> None:
    headers = auth_headers(client, "counselor")
    students = client.get("/api/counselor/students", headers=headers).json()
    maria = next(s for s in students if s["full_name"] == "Мария Ковалёва")
    detail = client.get(f"/api/counselor/students/{maria['id']}", headers=headers).json()
    assert detail["student"]["grade"] == 10
    assert detail["diagnostic"]["signals"]
    assert detail["routes"] and detail["routes"][0]["steps"]
    kinds = {j["kind"] for j in detail["journal"]}
    assert "event" in kinds
    assert any(j["actor"] == "Мария Ковалёва" for j in detail["journal"])


def test_route_editing_is_logged_and_visible_to_student(demo: None, client: TestClient) -> None:
    student, route = _artem_route(client)
    hyp_id = route["hypothesis"]["id"]
    counselor = auth_headers(client, "counselor")
    base = "/api/counselor"

    added = client.post(
        f"{base}/hypotheses/{hyp_id}/steps",
        json={"stage": "try", "title": "Сходить на соревнования по робототехнике", "note": "WRO"},
        headers=counselor,
    )
    assert added.status_code == 201, added.text
    steps = added.json()["steps"]
    custom = next(s for s in steps if s["kind"] == "custom")
    assert custom["origin"] == "counselor"
    assert [s["position"] for s in steps] == list(range(len(steps)))

    moved = client.post(
        f"{base}/steps/{custom['id']}/move", json={"direction": "up"}, headers=counselor
    )
    try_steps = [s for s in moved.json()["steps"] if s["stage"] == "try"]
    assert try_steps[0]["id"] == custom["id"]

    edited = client.patch(
        f"{base}/steps/{custom['id']}", json={"title": "Соревнования WRO"}, headers=counselor
    )
    assert edited.json()["title"] == "Соревнования WRO"
    graph_step = next(s for s in steps if s["kind"] == "opportunity")
    assert (
        client.patch(
            f"{base}/steps/{graph_step['id']}", json={"title": "x"}, headers=counselor
        ).status_code
        == 422
    )

    comment = client.post(
        f"{base}/hypotheses/{hyp_id}/comments",
        json={"text": "Начни с пробы в УрФУ"},
        headers=counselor,
    )
    assert comment.status_code == 201
    status = client.patch(
        f"{base}/hypotheses/{hyp_id}/status",
        json={"status": "doubtful", "comment": "обсудили на встрече"},
        headers=counselor,
    )
    assert status.json()["status_after"] == "doubtful"

    assert client.delete(f"{base}/steps/{custom['id']}", headers=counselor).status_code == 204

    # школьник видит комментарий и новый статус
    mine = next(
        r
        for r in client.get("/api/routes/me", headers=student).json()
        if r["hypothesis"]["id"] == hyp_id
    )
    assert mine["comments"][0]["text"] == "Начни с пробы в УрФУ"
    assert mine["comments"][0]["author"] == "Ирина Сергеевна Миронова"
    assert mine["hypothesis"]["status"] == "doubtful"

    artem = next(
        s
        for s in client.get(f"{base}/students", headers=counselor).json()
        if s["full_name"] == "Артём Волков"
    )
    journal = client.get(f"{base}/students/{artem['id']}", headers=counselor).json()["journal"]
    texts = " | ".join(j["text"] for j in journal)
    for fragment in (
        "Добавлен шаг",
        "перемещён выше",
        "Соревнования WRO",
        "Удалён шаг",
        "обсудили на встрече",
    ):
        assert fragment in texts


def test_step_with_feedback_cannot_be_removed(demo: None, client: TestClient) -> None:
    student, route = _artem_route(client)
    trial = next(s for s in route["steps"] if s["stage"] == "try" and s["kind"] == "opportunity")
    scales = {"interest": 4, "competence": 4, "environment": 4, "future": 4}
    client.post(f"/api/route-steps/{trial['id']}/feedback", json=scales, headers=student)
    counselor = auth_headers(client, "counselor")
    assert (
        client.delete(f"/api/counselor/steps/{trial['id']}", headers=counselor).status_code == 409
    )


def test_counselor_access_rules(demo: None, client: TestClient) -> None:
    _, route = _artem_route(client)
    for role in ("student", "partner"):
        assert (
            client.get("/api/counselor/students", headers=auth_headers(client, role)).status_code
            == 403
        )
    admin = auth_headers(client, "admin")
    assert len(client.get("/api/counselor/students", headers=admin).json()) >= 4
    hyp_id = route["hypothesis"]["id"]
    assert (
        client.post(
            f"/api/counselor/hypotheses/{hyp_id}/steps", json={"stage": "try"}, headers=admin
        ).status_code
        == 422
    ), "пустой шаг без названия и возможности"
