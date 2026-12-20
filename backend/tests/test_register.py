from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes.auth import register_limiter
from app.models.graph import Organization
from app.models.user import AccountStatus, User
from app.seed.users import DEMO_CLASS_CODE
from tests.conftest import auth_headers

PASSWORD = "uralskiy2027"


@pytest.fixture(autouse=True)
def _limits(seeded: None) -> Iterator[None]:
    register_limiter.reset()
    yield
    register_limiter.reset()


def student(email: str, **extra: Any) -> dict[str, Any]:
    return {
        "role": "student",
        "email": email,
        "password": PASSWORD,
        "full_name": "Мария  Белова",
        "municipality": "Екатеринбург",
        "school": "Гимназия № 9",
        "grade": 8,
        "consent_personal_data": True,
        "guardian_consent": True,
        **extra,
    }


def test_options_lists_reference_data(client: TestClient) -> None:
    data = client.get("/api/auth/register/options").json()
    assert any(m["name"] == "Екатеринбург" for m in data["municipalities"])
    assert any(o["id"] == "kvant-ekb" for o in data["organizations"])


def test_student_registers_and_joins_class(client: TestClient, db: Session) -> None:
    resp = client.post(
        "/api/auth/register", json=student("Masha@School.ru", class_code=DEMO_CLASS_CODE.lower())
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["status"] == "active"
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {body['access_token']}"})
    assert me.json()["email"] == "masha@school.ru"
    assert me.json()["full_name"] == "Мария Белова"

    user = db.scalar(select(User).where(User.email == "masha@school.ru"))
    assert user is not None and user.consent_at is not None and user.guardian_consent
    students = client.get("/api/counselor/students", headers=auth_headers(client, "counselor"))
    assert any(s["full_name"] == "Мария Белова" for s in students.json())


def test_duplicate_email_is_conflict(client: TestClient) -> None:
    assert client.post("/api/auth/register", json=student("dup@school.ru")).status_code == 201
    again = client.post("/api/auth/register", json=student("DUP@school.ru"))
    assert again.status_code == 409


@pytest.mark.parametrize(
    ("extra", "message"),
    [
        ({"consent_personal_data": False}, "согласие на обработку"),
        ({"guardian_consent": False}, "законного представителя"),
        ({"password": "aaaaaaaa"}, "буквы и цифры"),
        ({"municipality": "Атлантида"}, "муниципалитет"),
        ({"class_code": "NOPE00"}, "Код класса"),
        ({"school": None}, "школу"),
    ],
)
def test_student_validation(client: TestClient, extra: dict[str, Any], message: str) -> None:
    resp = client.post("/api/auth/register", json=student("bad@school.ru", **extra))
    assert resp.status_code == 422
    assert message in resp.json()["detail"]


def test_admin_role_cannot_self_register(client: TestClient) -> None:
    resp = client.post("/api/auth/register", json=student("boss@school.ru", role="admin"))
    assert resp.status_code == 422


def test_counselor_waits_for_approval(client: TestClient) -> None:
    body = student("teacher@school.ru", role="counselor", position="Педагог-навигатор")
    resp = client.post("/api/auth/register", json=body)
    assert resp.status_code == 202
    assert resp.json()["access_token"] is None

    login = {"email": "teacher@school.ru", "password": PASSWORD}
    assert client.post("/api/auth/login", json=login).status_code == 403

    admin = auth_headers(client, "admin")
    apps = client.get("/api/admin/applications", headers=admin).json()
    app = next(a for a in apps if a["email"] == "teacher@school.ru")
    assert app["position"] == "Педагог-навигатор"
    ok = client.post(f"/api/admin/applications/{app['id']}/approve", json={}, headers=admin)
    assert ok.json()["status"] == "active"

    token = client.post("/api/auth/login", json=login).json()["access_token"]
    code = client.get(
        "/api/counselor/class-code", headers={"Authorization": f"Bearer {token}"}
    ).json()["code"]
    assert len(code) == 8


def test_partner_with_new_organization(client: TestClient, db: Session) -> None:
    body = student(
        "hr@uralmash.ru",
        role="partner",
        organization_name="Уралмашзавод (тест)",
        organization_kind="enterprise",
    )
    assert client.post("/api/auth/register", json=body).status_code == 202
    admin = auth_headers(client, "admin")
    app = next(
        a
        for a in client.get("/api/admin/applications", headers=admin).json()
        if a["email"] == "hr@uralmash.ru"
    )
    assert app["organization_name"] == "Уралмашзавод (тест)"
    client.post(f"/api/admin/applications/{app['id']}/approve", json={}, headers=admin)

    org = db.scalar(select(Organization).where(Organization.name == "Уралмашзавод (тест)"))
    assert org is not None and org.is_partner and org.municipality_id == "ekb"
    token = client.post(
        "/api/auth/login", json={"email": "hr@uralmash.ru", "password": PASSWORD}
    ).json()["access_token"]
    dash = client.get("/api/partner/me", headers={"Authorization": f"Bearer {token}"})
    assert dash.status_code == 200


def test_partner_needs_organization(client: TestClient) -> None:
    resp = client.post("/api/auth/register", json=student("x@org.ru", role="partner"))
    assert resp.status_code == 422


def test_rejected_and_blocked_users_lose_access(client: TestClient, db: Session) -> None:
    body = student("late@org.ru", role="partner", organization_id="kvant-ekb")
    assert client.post("/api/auth/register", json=body).status_code == 202
    admin = auth_headers(client, "admin")
    user = db.scalar(select(User).where(User.email == "late@org.ru"))
    assert user is not None
    client.post(f"/api/admin/applications/{user.id}/reject", headers=admin)
    login = client.post("/api/auth/login", json={"email": "late@org.ru", "password": PASSWORD})
    assert login.status_code == 403
    assert "не одобрен" in login.json()["detail"]

    # Уже выданный токен перестаёт работать, когда аккаунт заблокирован
    resp = client.post("/api/auth/register", json=student("kid@school.ru"))
    token = resp.json()["access_token"]
    kid = db.scalar(select(User).where(User.email == "kid@school.ru"))
    assert kid is not None
    kid.status = AccountStatus.REJECTED
    db.commit()
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 401


def test_only_admin_sees_applications(client: TestClient) -> None:
    resp = client.get("/api/admin/applications", headers=auth_headers(client, "counselor"))
    assert resp.status_code == 403


def test_register_rate_limit(client: TestClient) -> None:
    codes = [
        client.post("/api/auth/register", json=student(f"spam{i}@x.ru")).status_code
        for i in range(6)
    ]
    assert codes[:5] == [201] * 5
    assert codes[5] == 429
