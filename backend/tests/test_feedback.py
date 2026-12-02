from typing import Any

from fastapi.testclient import TestClient

from app.ai.nlp import sentiment
from app.feedback.recalc import (
    Scales,
    combine_evidence,
    scale_evidence,
    status_for,
    update_confidence,
)
from app.models.journey import HypothesisStatus
from tests.conftest import auth_headers
from tests.test_routes import ROBOTICS

LOVED = {"interest": 5, "competence": 4, "environment": 5, "future": 5}
HATED = {"interest": 1, "competence": 2, "environment": 3, "future": 1}


# ---------- модель пересчёта ----------


def test_scale_evidence_is_symmetric() -> None:
    assert scale_evidence(Scales(5, 5, 5, 5)) == 1.0
    assert scale_evidence(Scales(3, 3, 3, 3)) == 0.0
    assert scale_evidence(Scales(1, 1, 1, 1)) == -1.0


def test_comment_tone_shifts_evidence() -> None:
    neutral = Scales(3, 3, 3, 3)
    assert combine_evidence(neutral, 1.0, has_text=True) > 0
    assert combine_evidence(neutral, -1.0, has_text=True) < 0
    assert combine_evidence(neutral, 0.0, has_text=False) == 0


def test_sentiment_of_feedback_texts() -> None:
    assert sentiment("Было очень интересно, понравилось паять") == 1.0
    assert sentiment("не понравилось, скучно и я устал") == -1.0
    assert sentiment("мастер классный, но писанины слишком много и это утомительно") == 0.0


def test_confidence_update_is_bounded_and_monotonic() -> None:
    assert update_confidence(0.5, 1.0) > 0.5 > update_confidence(0.5, -1.0)
    assert update_confidence(0.9, 10) == 0.95
    assert update_confidence(0.1, -10) == 0.05
    # одно и то же свидетельство сдвигает уверенность меньше у краёв, чем в середине
    assert update_confidence(0.5, 0.5) - 0.5 > update_confidence(0.9, 0.5) - 0.9


def test_status_rules() -> None:
    assert status_for(0.8, direct_feedback=1, last_evidence=0.9) is HypothesisStatus.CONFIRMED
    assert status_for(0.8, direct_feedback=0, last_evidence=None) is HypothesisStatus.TESTING
    assert status_for(0.5, direct_feedback=1, last_evidence=-0.6) is HypothesisStatus.DOUBTFUL
    assert status_for(0.15, direct_feedback=2, last_evidence=-0.8) is HypothesisStatus.REJECTED


# ---------- API ----------


def _routes(client: TestClient, headers: dict[str, str]) -> list[dict[str, Any]]:
    assert client.post("/api/diagnostics", json=ROBOTICS, headers=headers).status_code == 201
    return client.get("/api/routes/me", headers=headers).json()  # type: ignore[no-any-return]


def _trial(route: dict[str, Any]) -> dict[str, Any]:
    return next(s for s in route["steps"] if s["stage"] == "try" and s["kind"] == "opportunity")


def test_positive_trial_raises_confidence(seeded: None, client: TestClient) -> None:
    headers = auth_headers(client)
    route = _routes(client, headers)[0]
    before = route["hypothesis"]["confidence"]
    step = _trial(route)

    resp = client.post(
        f"/api/route-steps/{step['id']}/feedback",
        json={**LOVED, "comment": "Очень понравилось, получилось собрать манипулятор!"},
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["feedback"]["sentiment"] > 0
    main = next(c for c in body["changes"] if c["hypothesis_id"] == route["hypothesis"]["id"])
    assert main["kind"] == "feedback"
    assert main["confidence_after"] > before
    assert main["status_after"] == "confirmed"

    again = client.post(f"/api/route-steps/{step['id']}/feedback", json=LOVED, headers=headers)
    assert again.status_code == 409

    steps = client.get("/api/routes/me", headers=headers).json()[0]["steps"]
    saved = next(s for s in steps if s["id"] == step["id"])
    assert saved["status"] == "done" and saved["feedback"]["interest"] == 5

    events = client.get(
        f"/api/hypotheses/{route['hypothesis']['id']}/events", headers=headers
    ).json()
    assert [e["kind"] for e in events] == ["created", "feedback"]


def test_negative_trial_lowers_hypothesis_and_spills_over(seeded: None, client: TestClient) -> None:
    headers = auth_headers(client)
    routes = _routes(client, headers)
    target = routes[0]
    step = _trial(target)

    body = client.post(
        f"/api/route-steps/{step['id']}/feedback",
        json={**HATED, "comment": "Скучно, не понравилось программировать"},
        headers=headers,
    ).json()
    main = next(c for c in body["changes"] if c["hypothesis_id"] == target["hypothesis"]["id"])
    assert main["confidence_after"] < main["confidence_before"]
    assert main["status_after"] in {"doubtful", "rejected"}

    spill = [c for c in body["changes"] if c["kind"] == "spillover"]
    assert spill, "общие навыки затрагивают соседние гипотезы"
    assert all(c["confidence_after"] < c["confidence_before"] for c in spill)
    assert all("Общие навыки" in c["reason"] for c in spill)


def test_feedback_validation_and_access(seeded: None, client: TestClient) -> None:
    headers = auth_headers(client)
    step = _trial(_routes(client, headers)[0])
    url = f"/api/route-steps/{step['id']}/feedback"
    assert client.post(url, json={**LOVED, "interest": 6}, headers=headers).status_code == 422
    counselor = auth_headers(client, "counselor")
    assert client.post(url, json=LOVED, headers=counselor).status_code == 403
