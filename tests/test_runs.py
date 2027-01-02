from copy import deepcopy
from contextlib import closing
import sqlite3
from uuid import uuid4
import pytest
from fastapi.testclient import TestClient
from app.main import create_app
from app.services.run_engine import EngineExecution, EngineUnavailable

PAYLOAD = {"scenario": {"date": "2026-12-01", "hospitals": ["A", "B"]}, "parameters": {"iterations": 50}, "seed": 17}


def engine(scenario, parameters, seed):
    return EngineExecution({"cost": 22, "receivedSeed": seed}, "test-engine-v1")


def test_create_run_is_listed_once_and_refresh_does_not_insert(tmp_path):
    with TestClient(create_app(tmp_path / "history.sqlite3", engine)) as client:
        created = client.post("/runs", json=PAYLOAD)
        assert created.status_code == 201
        run = created.json()
        assert run["result"]["cost"] == 22
        for _ in range(2):
            history = client.get("/runs")
            assert history.status_code == 200
            assert [item["id"] for item in history.json()] == [run["id"]]


def test_save_read_replay_and_reopen(tmp_path):
    path = tmp_path / "history.sqlite3"
    application = create_app(path, engine)
    with TestClient(application) as client:
        response = client.post("/runs", json=PAYLOAD)
        assert response.status_code == 201
        original = response.json()
        assert original["scenario"] == PAYLOAD["scenario"]
        assert original["parameters"] == PAYLOAD["parameters"]
        assert original["seed"] == 17 and original["engine_version"] == "test-engine-v1"
        assert original["created_at"] and original["replay_of"] is None
        assert client.get(f"/runs/{original['id']}").json() == original

        def new_engine(scenario, parameters, seed):
            assert scenario == PAYLOAD["scenario"]
            assert parameters == PAYLOAD["parameters"]
            assert seed == PAYLOAD["seed"]
            return EngineExecution({"cost": 24}, "test-engine-v2")

        application.state.run_engine = new_engine
        replay = client.post(f"/runs/{original['id']}/replay")
        assert replay.status_code == 201
        replay = replay.json()
        assert replay["id"] != original["id"]
        assert replay["replay_of"] == original["id"]
        assert replay["engine_version"] == "test-engine-v2"
        assert replay["result"]["cost"] == 24
        assert client.get(f"/runs/{original['id']}").json() == original
        assert replay["scenario"] == original["scenario"] and replay["seed"] == original["seed"]
    with TestClient(create_app(path, engine)) as client:
        assert client.get(f"/runs/{original['id']}").json() == original
        assert client.get(f"/runs/{replay['id']}").json() == replay


def test_runner_receives_copies(tmp_path):
    def mutate(scenario, parameters, seed):
        scenario["hospitals"].append("C")
        parameters["iterations"] = 0
        return EngineExecution({"cost": 0}, "test-v1")
    with TestClient(create_app(tmp_path / "runs.db", mutate)) as client:
        result = client.post("/runs", json=deepcopy(PAYLOAD)).json()
        assert result["scenario"] == PAYLOAD["scenario"]
        assert result["parameters"] == PAYLOAD["parameters"]


def test_unknown_and_invalid_ids(tmp_path):
    with TestClient(create_app(tmp_path / "runs.db", engine)) as client:
        assert client.get(f"/runs/{uuid4()}").status_code == 404
        assert client.post(f"/runs/{uuid4()}/replay").status_code == 404
        assert client.get("/runs/not-a-uuid").status_code == 422
        assert client.post("/runs", json={}).status_code == 422
        assert client.post("/runs", json={**PAYLOAD, "seed": True}).status_code == 422
        assert client.post("/runs", json={**PAYLOAD, "parameters": {"seed": 99}}).status_code == 422


@pytest.mark.parametrize("error,status_code", [(EngineUnavailable(), 503), (RuntimeError("private failure"), 502)])
def test_failed_calculation_is_not_saved(tmp_path, error, status_code):
    def fail(*args):
        raise error
    app = create_app(tmp_path / "runs.db", fail)
    with TestClient(app) as client:
        response = client.post("/runs", json=PAYLOAD)
        assert response.status_code == status_code
        assert "private failure" not in response.text
        with closing(sqlite3.connect(tmp_path / "runs.db")) as db:
            assert db.execute("SELECT COUNT(*) FROM runs").fetchone()[0] == 0


def test_seed_in_parameters_and_zero_values(tmp_path):
    with TestClient(create_app(tmp_path / "runs.db", engine)) as client:
        response = client.post("/runs", json={"scenario": {}, "parameters": {"seed": 0}})
        assert response.status_code == 201
        assert response.json()["seed"] == 0
        assert response.json()["result"]["receivedSeed"] == 0


def test_failed_replay_preserves_original(tmp_path):
    app = create_app(tmp_path / "runs.db", engine)
    with TestClient(app) as client:
        original = client.post("/runs", json=PAYLOAD).json()
        def fail(*args):
            raise EngineUnavailable()
        app.state.run_engine = fail
        assert client.post(f"/runs/{original['id']}/replay").status_code == 503
        assert client.get(f"/runs/{original['id']}").json() == original


def test_unserializable_engine_result(tmp_path):
    def bad(*args):
        return EngineExecution({"cost": float("inf")}, "v1")
    with TestClient(create_app(tmp_path / "runs.db", bad)) as client:
        assert client.post("/runs", json=PAYLOAD).status_code == 502


def test_partial_result_is_a_success(tmp_path):
    partial = {"remainingShortages": [{"hospitalId": "B", "category": "X", "quantity": 2}]}
    with TestClient(create_app(tmp_path / "runs.db", lambda *args: EngineExecution(partial, "v1"))) as client:
        response = client.post("/runs", json=PAYLOAD)
        assert response.status_code == 201
        assert response.json()["result"] == partial


def test_default_adapter_unavailable(monkeypatch):
    import sys
    from app.services.run_engine import run_engine
    monkeypatch.setitem(sys.modules, "plaqu_optim", None)
    with pytest.raises(EngineUnavailable):
        run_engine({}, {}, None)


def test_empty_engine_version_is_not_recorded(tmp_path):
    with TestClient(create_app(tmp_path / "runs.db", lambda *args: EngineExecution({}, ""))) as client:
        assert client.post("/runs", json=PAYLOAD).status_code == 502


def test_duplicate_insert_never_overwrites(tmp_path):
    from app.run_models import RecordedRun
    app = create_app(tmp_path / "runs.db", engine)
    with TestClient(app) as client:
        original = client.post("/runs", json=PAYLOAD).json()
        replacement = RecordedRun.model_validate({**original, "result": {"cost": 999}})
        with pytest.raises(sqlite3.IntegrityError):
            app.state.run_store.add(replacement, "test-user-id")
        assert client.get(f"/runs/{original['id']}").json() == original
