from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.routes import auth as auth_routes
from app.api.routes.auth import forgot_limiter, register_limiter
from app.models.audit import AccessLog, PasswordResetToken
from app.models.journey import Diagnostic
from app.models.user import User
from app.seed.users import DEMO_CLASS_CODE
from tests.conftest import auth_headers

PASSWORD = "uralskiy2027"
NEW_PASSWORD = "novyiParol42"


@pytest.fixture(autouse=True)
def _limits(seeded: None) -> Iterator[None]:
    register_limiter.reset()
    forgot_limiter.reset()
    yield


@pytest.fixture
def mailbox(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, str]]:
    sent: list[tuple[str, str]] = []
    monkeypatch.setattr(auth_routes, "send_mail", lambda to, _s, body: sent.append((to, body)))
    return sent


def _student(client: TestClient, email: str, **extra: object) -> str:
    resp = client.post(
        "/api/auth/register",
        json={
            "role": "student",
            "email": email,
            "password": PASSWORD,
            "full_name": "Илья Тестов",
            "municipality": "Екатеринбург",
            "school": "Школа № 5",
            "grade": 9,
            "consent_personal_data": True,
            "guardian_consent": True,
            **extra,
        },
    )
    assert resp.status_code == 201, resp.text
    return str(resp.json()["access_token"])


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _token_from(body: str) -> str:
    return body.split("token=")[1].split()[0]


def test_password_reset_flow(client: TestClient, mailbox: list[tuple[str, str]]) -> None:
    old = _student(client, "reset@school.ru")
    resp = client.post("/api/auth/password/forgot", json={"email": "Reset@School.ru"})
    assert resp.status_code == 202
    assert mailbox[0][0] == "reset@school.ru"
    token = _token_from(mailbox[0][1])

    weak = client.post("/api/auth/password/reset", json={"token": token, "password": "12345678"})
    assert weak.status_code == 422
    ok = client.post("/api/auth/password/reset", json={"token": token, "password": NEW_PASSWORD})
    assert ok.status_code == 200
    assert client.get("/api/auth/me", headers=_bearer(ok.json()["access_token"])).status_code == 200

    # старая сессия закрыта, старый пароль не подходит, ссылка одноразовая
    assert client.get("/api/auth/me", headers=_bearer(old)).status_code == 401
    login = {"email": "reset@school.ru", "password": PASSWORD}
    assert client.post("/api/auth/login", json=login).status_code == 401
    login["password"] = NEW_PASSWORD
    assert client.post("/api/auth/login", json=login).status_code == 200
    again = client.post("/api/auth/password/reset", json={"token": token, "password": "eshe1Raz99"})
    assert again.status_code == 400


def test_forgot_does_not_reveal_unknown_email(
    client: TestClient, mailbox: list[tuple[str, str]]
) -> None:
    resp = client.post("/api/auth/password/forgot", json={"email": "ghost@school.ru"})
    assert resp.status_code == 202
    assert mailbox == []
    demo = client.post("/api/auth/password/forgot", json={"email": "admin@demo.navigator"})
    assert demo.json() == resp.json()
    assert mailbox == []


def test_expired_reset_link(
    client: TestClient, db: Session, mailbox: list[tuple[str, str]]
) -> None:
    _student(client, "late@school.ru")
    client.post("/api/auth/password/forgot", json={"email": "late@school.ru"})
    token = _token_from(mailbox[0][1])
    row = db.scalar(select(PasswordResetToken).order_by(PasswordResetToken.id.desc()))
    assert row is not None
    row.expires_at = datetime.now(UTC) - timedelta(minutes=1)
    db.commit()
    resp = client.post("/api/auth/password/reset", json={"token": token, "password": NEW_PASSWORD})
    assert resp.status_code == 400


def test_logout_all_devices(client: TestClient) -> None:
    first = _student(client, "phone@school.ru")
    second = client.post(
        "/api/auth/login", json={"email": "phone@school.ru", "password": PASSWORD}
    ).json()["access_token"]
    fresh = client.post("/api/auth/logout-all", headers=_bearer(first)).json()["access_token"]
    assert client.get("/api/auth/me", headers=_bearer(first)).status_code == 401
    assert client.get("/api/auth/me", headers=_bearer(second)).status_code == 401
    assert client.get("/api/auth/me", headers=_bearer(fresh)).status_code == 200


def test_access_log_records_counselor_views(client: TestClient, db: Session) -> None:
    token = _student(client, "watched@school.ru", class_code=DEMO_CLASS_CODE)
    me = client.get("/api/auth/me", headers=_bearer(token)).json()
    counselor = auth_headers(client, "counselor")
    assert client.get(f"/api/counselor/students/{me['id']}", headers=counselor).status_code == 200

    views = list(
        db.scalars(
            select(AccessLog).where(
                AccessLog.subject_id == me["id"], AccessLog.action == "student.view"
            )
        )
    )
    assert len(views) == 1  # повторные проверки доступа в одном запросе не дублируются
    assert views[0].actor_email == "counselor@demo.navigator"
    assert views[0].path == f"/api/counselor/students/{me['id']}"

    admin = auth_headers(client, "admin")
    log = client.get(f"/api/admin/audit?subject_id={me['id']}", headers=admin).json()
    actions = {e["action"] for e in log}
    assert {"auth.register", "student.view"} <= actions
    assert log[0]["subject_name"] == "Илья Тестов"
    assert client.get("/api/admin/audit", headers=counselor).status_code == 403


def test_login_events_logged(client: TestClient, db: Session) -> None:
    _student(client, "events@school.ru")
    client.post("/api/auth/login", json={"email": "events@school.ru", "password": "wrong1234"})
    client.post("/api/auth/login", json={"email": "events@school.ru", "password": PASSWORD})
    actions = list(
        db.scalars(select(AccessLog.action).where(AccessLog.actor_email == "events@school.ru"))
    )
    assert "auth.login_failed" in actions and "auth.login" in actions


def test_export_my_data(client: TestClient) -> None:
    token = _student(client, "export@school.ru")
    resp = client.get("/api/me/export", headers=_bearer(token))
    assert resp.status_code == 200
    assert "attachment" in resp.headers["content-disposition"]
    data = resp.json()
    assert data["profile"]["email"] == "export@school.ru"
    assert "password_hash" not in data["profile"]
    assert any(e["action"] == "auth.register" for e in data["access_log"])


def test_delete_account_removes_data(client: TestClient, db: Session) -> None:
    token = _student(client, "bye@school.ru")
    me = client.get("/api/auth/me", headers=_bearer(token)).json()
    db.add(Diagnostic(student_id=me["id"], source="manual", riasec=[1, 2, 3, 4, 5, 6]))
    db.commit()

    wrong = client.request(
        "DELETE", "/api/me", json={"password": "nope12345"}, headers=_bearer(token)
    )
    assert wrong.status_code == 403
    ok = client.request("DELETE", "/api/me", json={"password": PASSWORD}, headers=_bearer(token))
    assert ok.status_code == 204

    db.expire_all()
    assert db.scalar(select(User).where(User.email == "bye@school.ru")) is None
    assert db.scalar(select(Diagnostic).where(Diagnostic.student_id == me["id"])) is None
    assert client.get("/api/auth/me", headers=_bearer(token)).status_code == 401
    logged = db.scalar(
        select(AccessLog).where(
            AccessLog.subject_id == me["id"], AccessLog.action == "account.delete"
        )
    )
    assert logged is not None


def test_admin_cannot_delete_self(client: TestClient) -> None:
    resp = client.request(
        "DELETE", "/api/me", json={"password": "demo12345"}, headers=auth_headers(client, "admin")
    )
    assert resp.status_code == 403
