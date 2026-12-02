from datetime import date

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.assistant.rag import template_answer, ts_query, validate_answer
from app.models.graph import Municipality, Opportunity, Stage
from app.models.journey import Hypothesis, RouteStep, StepKind, StepOrigin
from app.planning.route import STAGE_ORDER, StudentContext, distance_km, plan_steps
from tests.conftest import auth_headers

ROBOTICS = {
    "riasec": [0.9, 0.8, 0.2, 0.2, 0.3, 0.5],
    "klimov": [0.1, 1.0, 0.1, 0.5, 0.1],
    "strong_subjects": ["physics", "informatics"],
    "interests_text": "собираю роботов в кружке и программирую ардуино",
}


def _submit(client: TestClient, headers: dict[str, str]) -> dict[str, object]:
    resp = client.post("/api/diagnostics", json=ROBOTICS, headers=headers)
    assert resp.status_code == 201, resp.text
    return resp.json()


# ---------- построение маршрута ----------


def test_distance_between_municipalities(seeded: None, db: Session) -> None:
    ekb = db.get(Municipality, "ekb")
    ntagil = db.get(Municipality, "ntagil")
    assert ekb is not None and ntagil is not None
    assert 110 < distance_km(ekb, ntagil) < 140


def test_plan_respects_grade_dates_and_stage_order(seeded: None, db: Session) -> None:
    ctx = StudentContext(grade=9, home=db.get(Municipality, "ekb"), today=date.today())
    steps = plan_steps(db, "mechatronics_engineer", ctx)
    stages = [s.stage for s in steps]
    assert stages == sorted(stages, key=STAGE_ORDER.index), "шаги идут по стадиям"
    assert {Stage.TRY, Stage.CHOOSE, Stage.EMPLOYER} <= set(stages)

    for step in steps:
        if step.kind is StepKind.OPPORTUNITY:
            opp = db.get(Opportunity, step.opportunity_id)
            assert opp is not None
            assert opp.grade_min <= 9 <= opp.grade_max
            assert opp.valid_until >= ctx.today
    programs = [s for s in steps if s.kind is StepKind.PROGRAM]
    assert programs and any("после 9 класса" in (s.note or "") for s in programs), (
        "девятикласснику предлагаем и колледж после 9-го"
    )


def test_high_schooler_gets_no_after_9_programs(seeded: None, db: Session) -> None:
    ctx = StudentContext(grade=11, home=db.get(Municipality, "ekb"), today=date.today())
    steps = plan_steps(db, "mechatronics_engineer", ctx)
    assert all("после 9 класса" not in (s.note or "") for s in steps)


def test_nearby_opportunities_rank_first(seeded: None, db: Session) -> None:
    ctx = StudentContext(grade=9, home=db.get(Municipality, "ntagil"), today=date.today())
    steps = plan_steps(db, "metallurgist", ctx)
    first = next(s for s in steps if s.kind is not StepKind.PROGRAM)
    assert first.note and ("рядом" in first.note or "онлайн" in first.note)


# ---------- API маршрутов ----------


def test_routes_are_built_with_diagnostic(seeded: None, client: TestClient) -> None:
    headers = auth_headers(client)
    body = _submit(client, headers)
    routes = client.get("/api/routes/me", headers=headers).json()
    assert [r["hypothesis"]["id"] for r in routes] == [h["id"] for h in body["hypotheses"]]  # type: ignore[union-attr]
    for route in routes:
        assert route["steps"], route["hypothesis"]["profession"]["name"]
        assert [s["position"] for s in route["steps"]] == list(range(len(route["steps"])))
        for step in route["steps"]:
            target = {"opportunity": step["opportunity"], "program": step["program"]}
            if step["kind"] in target:
                assert target[step["kind"]] is not None


def test_step_status_and_rebuild_keep_user_progress(
    seeded: None, client: TestClient, db: Session
) -> None:
    headers = auth_headers(client)
    _submit(client, headers)
    route = client.get("/api/routes/me", headers=headers).json()[0]
    hyp_id = route["hypothesis"]["id"]
    step = route["steps"][0]

    done = client.patch(f"/api/route-steps/{step['id']}", json={"status": "done"}, headers=headers)
    assert done.status_code == 200 and done.json()["status"] == "done"

    # профориентолог добавил свой шаг (полноценный редактор — в кабинете профориентолога)
    hyp = db.get(Hypothesis, hyp_id)
    assert hyp is not None
    db.add(
        RouteStep(
            hypothesis_id=hyp.id,
            stage=Stage.TRY,
            position=99,
            kind=StepKind.CUSTOM,
            title="Поговорить с инженером на дне открытых дверей",
            origin=StepOrigin.COUNSELOR,
        )
    )
    db.commit()

    rebuilt = client.post(f"/api/hypotheses/{hyp_id}/route/rebuild", headers=headers).json()
    ids = {s["id"]: s for s in rebuilt["steps"]}
    assert ids[step["id"]]["status"] == "done", "отметка школьника сохраняется"
    assert any(s["origin"] == "counselor" for s in rebuilt["steps"]), "шаг наставника сохраняется"
    refs = [
        (s["kind"], (s["opportunity"] or {}).get("id"), (s["program"] or {}).get("id"))
        for s in rebuilt["steps"]
        if s["kind"] != "custom"
    ]
    assert len(refs) == len(set(refs)), "без дублей после пересборки"


def test_route_access_rules(seeded: None, client: TestClient, db: Session) -> None:
    student = auth_headers(client)
    _submit(client, student)
    route = client.get("/api/routes/me", headers=student).json()[0]
    hyp_id = route["hypothesis"]["id"]

    counselor = auth_headers(client, "counselor")
    assert client.get(f"/api/hypotheses/{hyp_id}/route", headers=counselor).status_code == 200
    partner = auth_headers(client, "partner")
    assert client.get(f"/api/hypotheses/{hyp_id}/route", headers=partner).status_code == 403
    step_id = route["steps"][0]["id"]
    assert (
        client.patch(
            f"/api/route-steps/{step_id}", json={"status": "done"}, headers=counselor
        ).status_code
        == 403
    )
    assert db.scalar(select(RouteStep).limit(1)) is not None


# ---------- ассистент (RAG) ----------


def test_ts_query_drops_intent_words() -> None:
    assert ts_query("Где учиться на сварщика после 9 класса?") == "сварщика"
    assert ts_query("где как что") is None


def test_validate_answer_requires_real_citations() -> None:
    assert validate_answer("Профессия востребована в регионе [1], проба есть [7].", 3) == (
        "Профессия востребована в регионе [1], проба есть .",
        [1],
    )
    assert validate_answer("Ответ без ссылок на источники вообще.", 3) is None
    assert validate_answer(None, 3) is None


def test_template_answer_without_sources() -> None:
    text, cited = template_answer([])
    assert "не нашлось" in text and cited == []


def test_assistant_finds_relevant_graph_nodes(seeded: None, client: TestClient) -> None:
    headers = auth_headers(client)
    resp = client.post(
        "/api/assistant/ask", json={"question": "хочу работать с животными"}, headers=headers
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["origin"] == "template"
    assert body["sources"][0]["id"] == "veterinarian"
    assert any(s["kind"] == "opportunity" and s["cited"] for s in body["sources"])

    off_topic = client.post(
        "/api/assistant/ask", json={"question": "как стать космонавтом"}, headers=headers
    ).json()
    assert all(s["kind"] != "profession" for s in off_topic["sources"])

    assert (
        client.post("/api/assistant/ask", json={"question": "?"}, headers=headers).status_code
        == 422
    )
