import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.ai.embeddings import HashingEmbedder, cosine
from app.ai.index import index_graph
from app.ai.nlp import split_phrases
from app.diagnostics.hypotheses import StudentProfile, build_hypotheses, centered_similarity
from app.diagnostics.questionnaire import QUESTIONS, score_answers
from app.graph.loader import load_graph
from app.seed.users import seed_users

EMB = HashingEmbedder()


@pytest.fixture(scope="module")
def seeded() -> None:
    from app.db.session import SessionLocal

    with SessionLocal() as db:
        load_graph(db)
        index_graph(db, EMB)
        seed_users(db)
        db.commit()


def _token(client: TestClient, role: str = "student") -> dict[str, str]:
    token = client.post(f"/api/auth/demo/{role}").json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


# ---------- NLP ----------


def test_phrase_polarity() -> None:
    phrases = split_phrases(
        "Люблю собирать роботов, но терпеть не могу писать сочинения. Хожу в походы"
    )
    assert [p.polarity for p in phrases] == [1, -1, 0]


def test_hashing_embedder_is_deterministic_and_morphology_tolerant() -> None:
    a, b, c = EMB.embed(["роботов", "робототехника", "бухгалтерия"])
    assert EMB.embed(["роботов"])[0] == a
    assert cosine(a, b) > cosine(a, c)


# ---------- тест интересов ----------


def test_questionnaire_scoring_bounds() -> None:
    all_yes = {q.id: 2 for q in QUESTIONS}
    riasec, klimov = score_answers(all_yes)
    assert riasec == [1.0] * 6 and klimov == [1.0] * 5
    tech = {q.id: (2 if q.id in {"q1", "q2", "q24"} else 0) for q in QUESTIONS}
    riasec, klimov = score_answers(tech)
    assert riasec[0] == max(riasec)  # R — максимум
    assert klimov[1] == max(klimov)  # «человек — техника»
    with pytest.raises(ValueError):
        score_answers({"q1": 5})


def test_centered_similarity_prefers_same_shape() -> None:
    tech = [0.9, 0.7, 0.1, 0.1, 0.2, 0.4]
    assert centered_similarity(tech, [0.8, 0.8, 0.2, 0.1, 0.2, 0.5]) > 0.9
    assert centered_similarity(tech, [0.1, 0.3, 0.9, 0.9, 0.5, 0.2]) < 0.2


# ---------- гипотезы ----------


@pytest.mark.parametrize(
    ("profile", "expected"),
    [
        (
            StudentProfile(
                riasec=[0.9, 0.8, 0.3, 0.2, 0.2, 0.4],
                klimov=[0.1, 0.9, 0.2, 0.5, 0.2],
                strong_subjects=["math", "physics", "informatics"],
                interests_text="Люблю собирать роботов",
                municipality="ekb",
                grade=9,
            ),
            "mechatronics_engineer",
        ),
        (
            StudentProfile(
                riasec=[0.3, 0.7, 0.2, 0.9, 0.3, 0.4],
                klimov=[0.8, 0.1, 0.9, 0.2, 0.1],
                strong_subjects=["biology", "chemistry"],
                interests_text="Хочу помогать людям",
            ),
            "doctor",
        ),
        (
            StudentProfile(interests_text="интересуюсь кибербезопасностью и защитой данных"),
            "infosec_specialist",
        ),
    ],
)
def test_hypotheses_for_personas(
    seeded: None, db: Session, profile: StudentProfile, expected: str
) -> None:
    drafts = build_hypotheses(db, profile, EMB)
    assert 3 <= len(drafts) <= 5
    assert drafts[0].profession.id == expected
    assert len({d.profession.id for d in drafts}) == len(drafts)
    assert all(0.3 <= d.confidence <= 0.7 for d in drafts)
    assert [d.rank for d in drafts] == list(range(1, len(drafts) + 1))


def test_negative_text_lowers_profession(seeded: None, db: Session) -> None:
    base = StudentProfile(riasec=[0.3, 0.7, 0.2, 0.9, 0.3, 0.4], strong_subjects=["biology"])
    neg = StudentProfile(
        **{**base.__dict__, "interests_text": "Боюсь крови и больниц, не хочу лечить"}
    )
    from app.diagnostics.hypotheses import score_professions

    score = {c.profession.id: c.score for c in score_professions(db, base, EMB)}
    score_neg = {c.profession.id: c.score for c in score_professions(db, neg, EMB)}
    assert score_neg["doctor"] < score["doctor"]


def test_empty_profile_is_rejected(seeded: None, db: Session) -> None:
    with pytest.raises(ValueError):
        build_hypotheses(db, StudentProfile(), EMB)


# ---------- API ----------


def test_submit_questionnaire_and_read_back(seeded: None, client: TestClient) -> None:
    headers = _token(client)
    questions = client.get("/api/diagnostics/questionnaire").json()
    assert len(questions) == 24
    subjects = {s["id"] for s in client.get("/api/diagnostics/subjects").json()}
    assert {"informatics", "math", "biology"} <= subjects
    answers = {q["id"]: (2 if q["id"] in {"q8", "q5", "q22", "q23"} else 0) for q in questions}
    resp = client.post(
        "/api/diagnostics",
        json={"answers": answers, "strong_subjects": ["informatics", "math"]},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["source"] == "questionnaire"
    assert 3 <= len(body["hypotheses"]) <= 5
    first = body["hypotheses"][0]
    assert first["explanation"]["why"]
    assert first["explanation"]["how_to_check"]
    assert first["explanation_source"] == "template"  # без ключа OpenRouter — офлайн-режим

    me = client.get("/api/diagnostics/me", headers=headers).json()
    assert me["id"] == body["id"]
    one = client.get(f"/api/hypotheses/{first['id']}", headers=headers)
    assert one.status_code == 200


def test_diagnostic_validation_and_roles(seeded: None, client: TestClient) -> None:
    headers = _token(client)
    assert client.post("/api/diagnostics", json={}, headers=headers).status_code == 422
    bad = client.post("/api/diagnostics", json={"strong_subjects": ["alchemy"]}, headers=headers)
    assert bad.status_code == 422
    counselor = _token(client, "counselor")
    assert (
        client.post("/api/diagnostics", json={"riasec": [0.5] * 6}, headers=counselor).status_code
        == 403
    )
