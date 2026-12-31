import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import create_app
from app.services.run_engine import EngineExecution, EngineUnavailable, run_engine

ROOT = Path(__file__).resolve().parents[1]
SCENARIO = json.loads((ROOT / "examples" / "scenario_abc.json").read_text(encoding="utf-8"))
RESULT = json.loads((ROOT / "examples" / "reference_result.json").read_text(encoding="utf-8"))


def test_optimize_returns_validated_engine_result(tmp_path):
    received = {}

    def runner(scenario, parameters, seed):
        received.update(scenario=scenario, parameters=parameters, seed=seed)
        return EngineExecution(RESULT, "test-engine-v1")

    with TestClient(create_app(tmp_path / "runs.db", runner)) as client:
        response = client.post("/optimize", json=SCENARIO)

    assert response.status_code == 200
    assert response.json() == RESULT
    assert received["scenario"]["depot"] == "O"
    assert "searchParameters" not in received["scenario"]
    assert received["parameters"] == SCENARIO["searchParameters"]
    assert received["seed"] is None


def test_optimize_rejects_invalid_scenario(tmp_path):
    invalid = {**SCENARIO, "vehicleCapacity": 0}
    with TestClient(create_app(tmp_path / "runs.db", lambda *args: None)) as client:
        response = client.post("/optimize", json=invalid)
    assert response.status_code == 422


def test_optimize_returns_503_when_engine_is_unavailable(tmp_path):
    def runner(*args):
        raise EngineUnavailable("detail interne")

    with TestClient(create_app(tmp_path / "runs.db", runner)) as client:
        response = client.post("/optimize", json=SCENARIO)
    assert response.status_code == 503
    assert "detail interne" not in response.text


def test_optimize_rejects_invalid_engine_result(tmp_path):
    runner = lambda *args: EngineExecution({"costBreakdown": {"total": 999}}, "test-v1")
    with TestClient(create_app(tmp_path / "runs.db", runner)) as client:
        response = client.post("/optimize", json=SCENARIO)
    assert response.status_code == 502


def test_optimize_maps_engine_failure_to_502(tmp_path):
    def runner(*args):
        raise RuntimeError("detail interne")

    with TestClient(create_app(tmp_path / "runs.db", runner)) as client:
        response = client.post("/optimize", json=SCENARIO)
    assert response.status_code == 502
    assert "detail interne" not in response.text


def test_optimize_end_to_end_with_b4_runner(tmp_path):
    with TestClient(create_app(tmp_path / "runs.db", run_engine)) as client:
        response = client.post("/optimize", json=SCENARIO)

    assert response.status_code == 200
    assert response.json()["mode"] == "tabu"
    assert response.json()["costBreakdown"]["total"] >= 0
