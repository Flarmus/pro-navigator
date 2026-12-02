import os
from collections.abc import Iterator

os.environ["EMBEDDINGS_BACKEND"] = "hashing"
os.environ["OPENROUTER_API_KEY"] = ""

os.environ.setdefault(
    "DATABASE_URL", "postgresql+psycopg://navigator:navigator@localhost:5432/navigator_test"
)

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

import app.models
from app.db.base import Base
from app.db.session import SessionLocal, engine
from app.main import app


@pytest.fixture(scope="session", autouse=True)
def _schema() -> Iterator[None]:
    with engine.begin() as conn:
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield
    Base.metadata.drop_all(engine)


@pytest.fixture
def db() -> Iterator[Session]:
    session = SessionLocal()
    try:
        yield session
    finally:
        session.rollback()
        session.close()


@pytest.fixture
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture(scope="module")
def seeded() -> None:
    """Граф, эмбеддинги и демо-пользователи (один раз на модуль тестов)."""
    from app.ai.embeddings import HashingEmbedder
    from app.ai.index import index_graph
    from app.graph.loader import load_graph
    from app.seed.users import seed_users

    with SessionLocal() as db:
        load_graph(db)
        index_graph(db, HashingEmbedder())
        seed_users(db)
        db.commit()


def auth_headers(client: TestClient, role: str = "student") -> dict[str, str]:
    token = client.post(f"/api/auth/demo/{role}").json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
