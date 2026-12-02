from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.graph.loader import load_graph
from app.graph.quality import check_graph
from app.graph.schema import GraphData, load_graph_data
from app.models.graph import Opportunity


@pytest.fixture(scope="module")
def data() -> GraphData:
    return load_graph_data()


@pytest.fixture
def graph(db: Session, data: GraphData) -> Session:
    load_graph(db, data)
    db.commit()
    return db


def test_seed_data_is_consistent(data: GraphData) -> None:
    assert len(data.professions) >= 35
    assert sum(len(o.opportunities) for o in data.organizations) >= 100


def test_dangling_reference_is_rejected(data: GraphData) -> None:
    raw = data.model_dump(mode="json")
    raw["organizations"][0]["opportunities"][0]["professions"] = ["astronaut"]
    with pytest.raises(ValidationError, match="неизвестная профессия astronaut"):
        GraphData.model_validate(raw)


def test_format_stage_mismatch_is_rejected(data: GraphData) -> None:
    raw = data.model_dump(mode="json")
    opp = next(
        o for org in raw["organizations"] for o in org["opportunities"] if o["format"] == "trial"
    )
    opp["stage"] = "employer"
    with pytest.raises(ValidationError, match="несовместим со стадией"):
        GraphData.model_validate(raw)


def test_loaded_graph_has_no_issues(graph: Session) -> None:
    report = check_graph(graph)
    assert report.ok, [i.message for i in report.issues]
    assert report.warnings == 0
    assert report.coverage["full_path"] == 1.0


def test_stale_data_is_flagged(graph: Session) -> None:
    graph.execute(
        update(Opportunity)
        .where(Opportunity.id == "urfu-robot-trial")
        .values(valid_until=date.today() - timedelta(days=1))
    )
    report = check_graph(graph)
    assert any(i.code == "opp_stale" and i.node == "urfu-robot-trial" for i in report.issues)
    graph.rollback()


def test_opportunities_api_filters(client: TestClient, graph: Session) -> None:
    resp = client.get("/api/graph/opportunities", params={"profession": "welder", "stage": "try"})
    assert resp.status_code == 200
    items = resp.json()
    assert items
    for item in items:
        assert item["stage"] == "try"
        assert "welder" in {p["id"] for p in item["professions"]}

    ntagil = client.get(
        "/api/graph/opportunities", params={"municipality": "ntagil", "grade": 9}
    ).json()
    for item in ntagil:
        assert item["municipality"]["id"] == "ntagil" or item["online"]
        assert item["grade_min"] <= 9 <= item["grade_max"]


def test_quality_and_network_api(client: TestClient, graph: Session) -> None:
    q = client.get("/api/graph/quality").json()
    assert q["ok"] is True
    assert q["counts"]["professions"] >= 35

    net = client.get("/api/graph/network", params={"profession": "npp_engineer"}).json()
    ids = {n["id"] for n in net["nodes"]}
    assert {"npp_engineer", "baes", "utk-reactor-trial"} <= ids
    assert client.get("/api/graph/network", params={"profession": "nope"}).status_code == 404
