import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.api.routes.auth import login_limiter
from app.core.config import get_settings
from app.models.user import Role
from app.seed.users import DEMO_PASSWORD, seed_users


def _seed(db: Session) -> None:
    seed_users(db)
    db.commit()


def test_health(client: TestClient) -> None:
    resp = client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"
    assert resp.json()["demo_login"] is True


def test_demo_login_for_every_role(client: TestClient, db: Session) -> None:
    _seed(db)
    for role in Role:
        token = client.post(f"/api/auth/demo/{role.value}").json()["access_token"]
        me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert me.status_code == 200
        assert me.json()["role"] == role.value


def test_password_login(client: TestClient, db: Session) -> None:
    _seed(db)
    ok = client.post(
        "/api/auth/login", json={"email": "student@demo.navigator", "password": DEMO_PASSWORD}
    )
    assert ok.status_code == 200
    bad = client.post(
        "/api/auth/login", json={"email": "student@demo.navigator", "password": "wrong"}
    )
    assert bad.status_code == 401


def test_login_unknown_email_is_401(client: TestClient, db: Session) -> None:
    _seed(db)
    resp = client.post("/api/auth/login", json={"email": "nobody@demo.navigator", "password": "x"})
    assert resp.status_code == 401


def test_login_rate_limit(client: TestClient, db: Session) -> None:
    _seed(db)
    login_limiter.reset()
    body = {"email": "student@demo.navigator", "password": "wrong"}
    codes = [client.post("/api/auth/login", json=body).status_code for _ in range(11)]
    assert codes[:10] == [401] * 10
    assert codes[10] == 429
    login_limiter.reset()


def test_me_requires_token(client: TestClient) -> None:
    assert client.get("/api/auth/me").status_code == 401
    bad = client.get("/api/auth/me", headers={"Authorization": "Bearer nonsense"})
    assert bad.status_code == 401


def test_demo_accounts_closed_when_demo_disabled(
    client: TestClient, db: Session, monkeypatch: pytest.MonkeyPatch
) -> None:
    _seed(db)
    monkeypatch.setattr(get_settings(), "demo_login_enabled", False)
    body = {"email": "admin@demo.navigator", "password": DEMO_PASSWORD}
    assert client.post("/api/auth/login", json=body).status_code == 401
    assert client.post("/api/auth/demo/admin").status_code == 404
