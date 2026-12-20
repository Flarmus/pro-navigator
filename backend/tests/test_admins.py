from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app import create_admin as cli
from app.api.routes import admin as admin_routes
from app.api.routes import auth as auth_routes
from app.api.routes.auth import login_limiter
from app.models.audit import AccessLog
from app.models.user import Role, User
from tests.conftest import auth_headers

PASSWORD = "Uralskiy-admin-2027"


@pytest.fixture(autouse=True)
def _ready(seeded: None) -> Iterator[None]:
    login_limiter.reset()
    yield


@pytest.fixture
def mailbox(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, str, str]]:
    sent: list[tuple[str, str, str]] = []

    def capture(to: str, subject: str, body: str) -> None:
        sent.append((to, subject, body))

    monkeypatch.setattr(auth_routes, "send_mail", capture)
    monkeypatch.setattr(admin_routes, "send_mail", capture)
    return sent


def _cli(monkeypatch: pytest.MonkeyPatch, email: str, password: str = PASSWORD) -> int:
    monkeypatch.setattr(cli.getpass, "getpass", lambda _prompt: password)
    return cli.main(["--email", email, "--name", "Ольга Админова"])


def _code(mailbox: list[tuple[str, str, str]]) -> str:
    return mailbox[-1][1].split(": ")[1]


def test_cli_creates_admin(monkeypatch: pytest.MonkeyPatch, db: Session) -> None:
    assert _cli(monkeypatch, "Root@Minobr.ru") == 0
    user = db.scalar(select(User).where(User.email == "root@minobr.ru"))
    assert user is not None and user.role is Role.ADMIN
    assert _cli(monkeypatch, "root@minobr.ru") == 1  # адрес занят
    assert _cli(monkeypatch, "short@minobr.ru", "short1pass") == 1  # меньше 12 символов


def test_admin_login_needs_email_code(
    monkeypatch: pytest.MonkeyPatch, client: TestClient, mailbox: list[tuple[str, str, str]]
) -> None:
    _cli(monkeypatch, "mfa@minobr.ru")
    first = client.post("/api/auth/login", json={"email": "mfa@minobr.ru", "password": PASSWORD})
    body = first.json()
    assert body["access_token"] is None and body["code_required"] is True
    assert mailbox[-1][0] == "mfa@minobr.ru"
    code = _code(mailbox)

    # промежуточный токен не открывает API
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {body['code_token']}"})
    assert me.status_code == 401

    wrong = "000000" if code != "000000" else "111111"
    bad = client.post(
        "/api/auth/login/verify", json={"code_token": body["code_token"], "code": wrong}
    )
    assert bad.status_code == 401 and "Осталось попыток: 4" in bad.json()["detail"]

    ok = client.post(
        "/api/auth/login/verify", json={"code_token": body["code_token"], "code": code}
    )
    token = ok.json()["access_token"]
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.json()["role"] == "admin"

    reuse = client.post(
        "/api/auth/login/verify", json={"code_token": body["code_token"], "code": code}
    )
    assert reuse.status_code == 401


def test_code_locks_after_five_attempts(
    monkeypatch: pytest.MonkeyPatch, client: TestClient, mailbox: list[tuple[str, str, str]]
) -> None:
    _cli(monkeypatch, "brute@minobr.ru")
    body = client.post(
        "/api/auth/login", json={"email": "brute@minobr.ru", "password": PASSWORD}
    ).json()
    code = _code(mailbox)
    wrong = "000000" if code != "000000" else "111111"
    for _ in range(5):
        client.post(
            "/api/auth/login/verify", json={"code_token": body["code_token"], "code": wrong}
        )
    late = client.post(
        "/api/auth/login/verify", json={"code_token": body["code_token"], "code": code}
    )
    assert late.status_code == 401
    assert "Войдите заново" in late.json()["detail"]


def test_invite_admin_sets_password_by_link(
    client: TestClient, db: Session, mailbox: list[tuple[str, str, str]]
) -> None:
    admin = auth_headers(client, "admin")
    resp = client.post(
        "/api/admin/users",
        json={"email": "new.admin@minobr.ru", "full_name": "Пётр Новиков"},
        headers=admin,
    )
    assert resp.status_code == 201
    assert resp.json()["invited"] is True
    to, _subject, letter = mailbox[-1]
    assert to == "new.admin@minobr.ru"
    token = letter.split("token=")[1].split("&")[0]

    # до установки пароля войти нельзя
    login = {"email": "new.admin@minobr.ru", "password": PASSWORD}
    assert client.post("/api/auth/login", json=login).status_code == 401

    done = client.post("/api/auth/password/reset", json={"token": token, "password": PASSWORD})
    assert done.status_code == 200
    assert done.json()["access_token"] is None  # администратор входит заново, с кодом
    assert client.post("/api/auth/login", json=login).json()["code_required"] is True

    listed = client.get("/api/admin/users", headers=admin).json()
    assert any(a["email"] == "new.admin@minobr.ru" and not a["invited"] for a in listed)

    dup = client.post(
        "/api/admin/users", json={"email": "new.admin@minobr.ru", "full_name": "Ещё"}, headers=admin
    )
    assert dup.status_code == 409
    assert (
        client.post(
            "/api/admin/users",
            json={"email": "x@y.ru", "full_name": "Икс"},
            headers=auth_headers(client, "counselor"),
        ).status_code
        == 403
    )


def test_cannot_remove_last_admin(
    client: TestClient, db: Session, mailbox: list[tuple[str, str, str]]
) -> None:
    admin = auth_headers(client, "admin")
    db.execute(delete(User).where(User.role == Role.ADMIN, User.email != "admin@demo.navigator"))
    db.commit()
    other = client.post(
        "/api/admin/users",
        json={"email": "temp@minobr.ru", "full_name": "Временный"},
        headers=admin,
    ).json()
    # приглашённый, но не задавший пароль, не считается: демо-админ всё ещё последний
    me = next(a for a in client.get("/api/admin/users", headers=admin).json() if a["is_me"])
    assert client.delete(f"/api/admin/users/{me['id']}", headers=admin).status_code == 409

    assert client.delete(f"/api/admin/users/{other['id']}", headers=admin).status_code == 204
    actions = set(db.scalars(select(AccessLog.action).where(AccessLog.subject_id == other["id"])))
    assert {"admin.invite", "admin.remove"} <= actions
