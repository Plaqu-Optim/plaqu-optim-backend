import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.services.run_engine import EngineExecution, EngineUnavailable


@pytest.fixture
def scenario():
    path = Path(__file__).parents[1] / "examples" / "scenario_abc.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    data["searchParameters"]["seed"] = 7
    return data


def test_compare_isolates_modes_and_returns_partial_coverage(tmp_path, scenario):
    path = Path(__file__).parents[1] / "examples" / "compare-response.json"
    expected = json.loads(path.read_text(encoding="utf-8"))
    modes = []

    def run(data, options, seed):
        mode = options.pop("visitMode")
        modes.append(mode)
        assert seed == 7
        assert options == {"maxIterations": 100, "tabuTenure": 5, "maxWithoutImprovement": 20}
        assert data == {k: v for k, v in scenario.items() if k != "searchParameters"}
        data["hospitals"].clear()
        options["maxIterations"] = 0
        return EngineExecution(expected[mode], "test")

    with TestClient(create_app(tmp_path / "runs.db", run)) as client:
        response = client.post("/compare", json=scenario)
    assert response.status_code == 200
    assert modes == ["combined", "separated"]
    assert response.json() == expected


@pytest.mark.parametrize("error,status", [
    (EngineUnavailable("internal"), 503),
    (NotImplementedError("internal"), 503),
    (RuntimeError("internal"), 502),
])
def test_engine_failure_does_not_return_example(tmp_path, scenario, error, status):
    def run(*args):
        raise error

    with TestClient(create_app(tmp_path / "runs.db", run)) as client:
        response = client.post("/compare", json=scenario)
    assert response.status_code == status
    assert "internal" not in response.text
    assert "combined" not in response.json()


def test_rejects_incomplete_second_result(tmp_path, scenario):
    path = Path(__file__).parents[1] / "examples" / "compare-response.json"
    combined = json.loads(path.read_text(encoding="utf-8"))["combined"]

    def run(data, options, seed):
        return EngineExecution(combined if options["visitMode"] == "combined" else {}, "test")

    with TestClient(create_app(tmp_path / "runs.db", run)) as client:
        response = client.post("/compare", json=scenario)
    assert response.status_code == 502
    assert "combined" not in response.json()


@pytest.mark.parametrize("invalid", [
    {"vehicleCapacity": 0}, {"searchParameters": {"seed": True, "maxIterations": 1, "tabuTenure": 1, "maxWithoutImprovement": 1}}, {"hospitals": []},
    {"date": "2026-02-30"}, {"depot": "A"}, {"costParameters": {"perKm": 1}},
])
def test_invalid_input_skips_engine(tmp_path, scenario, invalid):
    with TestClient(create_app(tmp_path / "runs.db", lambda *_: pytest.fail("engine called"))) as client:
        response = client.post("/compare", json=scenario | invalid)
    assert response.status_code == 422


def test_b2_result_to_f7_preserves_repeated_visits_and_shortages(tmp_path, scenario):
    path = Path(__file__).parents[1] / "examples" / "compare-response.json"
    expected = json.loads(path.read_text(encoding="utf-8"))

    def run(data, options, seed):
        mode = options["visitMode"]
        plan = expected[mode]
        return EngineExecution({
            "mode": mode, **plan["indicators"], "initialGreedy": None,
            "route": [{"visitId": v["id"], "hospitalId": v["hospitalId"]} for v in plan["route"]],
        }, "test")

    with TestClient(create_app(tmp_path / "runs.db", run)) as client:
        response = client.post("/compare", json=scenario)
    assert response.status_code == 200
    assert response.json() == expected


def test_rejects_wrong_visit_mode(tmp_path, scenario):
    path = Path(__file__).parents[1] / "examples" / "compare-response.json"
    plan = json.loads(path.read_text(encoding="utf-8"))["combined"]

    def run(*args):
        return EngineExecution({"mode": "combined", **plan}, "test")

    with TestClient(create_app(tmp_path / "runs.db", run)) as client:
        assert client.post("/compare", json=scenario).status_code == 502
