"""B5 : intégration HTTP avec B4/O5, CORS et erreurs consommables par React."""
import json
from copy import deepcopy
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from app.services.run_engine import EngineExecution, EngineUnavailable


ROOT = Path(__file__).resolve().parents[1]
ORIGIN = "http://localhost:5173"
REFERENCE = json.loads((ROOT / "examples" / "reference_result.json").read_text(encoding="utf-8"))


@pytest.fixture
def scenario():
    return json.loads((ROOT / "examples" / "scenario_abc.json").read_text(encoding="utf-8"))


@pytest.fixture(autouse=True)
def default_origins(monkeypatch):
    monkeypatch.delenv("PLAQU_OPTIM_CORS_ORIGINS", raising=False)


def test_preflight_allows_development_origins(tmp_path):
    with TestClient(create_app(tmp_path / "runs.db")) as client:
        for origin in (ORIGIN, "http://127.0.0.1:5173"):
            for route in ("/optimize", "/compare", "/runs"):
                response = client.options(route, headers={
                    "Origin": origin,
                    "Access-Control-Request-Method": "POST",
                    "Access-Control-Request-Headers": "content-type",
                })
                assert response.status_code == 200
                assert response.headers["access-control-allow-origin"] == origin
                assert "POST" in response.headers["access-control-allow-methods"]
                assert "Origin" in response.headers["vary"]
                assert "access-control-allow-credentials" not in response.headers


def test_cors_rejects_other_origins(tmp_path):
    origin = "https://unlisted.example"
    with TestClient(create_app(tmp_path / "runs.db")) as client:
        preflight = client.options("/optimize", headers={
            "Origin": origin, "Access-Control-Request-Method": "POST",
        })
        assert preflight.status_code == 400
        assert "access-control-allow-origin" not in preflight.headers
        assert "access-control-allow-origin" not in client.get("/health", headers={"Origin": origin}).headers


def test_cors_environment_replaces_defaults(tmp_path, monkeypatch):
    monkeypatch.setenv("PLAQU_OPTIM_CORS_ORIGINS", " https://frontend.example/ , https://frontend.example ")
    with TestClient(create_app(tmp_path / "runs.db")) as client:
        assert client.get("/health", headers={"Origin": "https://frontend.example"}).headers[
            "access-control-allow-origin"
        ] == "https://frontend.example"
        assert "access-control-allow-origin" not in client.get("/health", headers={"Origin": ORIGIN}).headers


def test_cors_empty_disables_cross_origin_access(tmp_path, monkeypatch):
    monkeypatch.setenv("PLAQU_OPTIM_CORS_ORIGINS", "")
    response = TestClient(create_app(tmp_path / "runs.db")).get("/health", headers={"Origin": ORIGIN})
    assert response.status_code == 200
    assert "access-control-allow-origin" not in response.headers


@pytest.mark.parametrize("origin", ["*", "https://example.com/path", "ftp://example.com", "https://example.com:bad"])
def test_cors_rejects_invalid_configuration(tmp_path, monkeypatch, origin):
    monkeypatch.setenv("PLAQU_OPTIM_CORS_ORIGINS", origin)
    with pytest.raises(ValueError, match="PLAQU_OPTIM_CORS_ORIGINS"):
        create_app(tmp_path / "runs.db")


def test_real_optimizer_and_partial_coverage(tmp_path, scenario):
    with TestClient(create_app(tmp_path / "runs.db")) as client:
        result = client.post("/optimize", json=scenario, headers={"Origin": ORIGIN})
        assert result.status_code == 200
        assert result.headers["access-control-allow-origin"] == ORIGIN
        assert result.json()["mode"] == "tabu"
        assert result.json()["costBreakdown"]["total"] >= 0
        assert "code" not in result.json()

        limited = deepcopy(scenario)
        limited["vehicleCapacity"] = 1
        response = client.post("/optimize", json=limited, headers={"Origin": ORIGIN})
    assert response.status_code == 200
    assert response.json()["transfers"]
    assert response.json()["remainingShortages"]
    assert response.json()["costBreakdown"]["shortage"] > 0
    assert "code" not in response.json()


def test_invalid_field_and_malformed_json_do_not_call_engine(tmp_path, scenario):
    def fail(*args):
        pytest.fail("Le moteur ne doit pas être appelé")

    with TestClient(create_app(tmp_path / "runs.db", fail)) as client:
        invalid = client.post("/optimize", json={**scenario, "vehicleCapacity": 0}, headers={"Origin": ORIGIN})
        malformed = client.post("/optimize", content="{invalid", headers={"Origin": ORIGIN, "Content-Type": "application/json"})
    for response in (invalid, malformed):
        assert response.status_code == 422
        assert response.headers["access-control-allow-origin"] == ORIGIN
        assert response.json()["code"] == "INVALID_INPUT"
        assert all(set(detail) == {"loc", "msg", "type"} for detail in response.json()["detail"])
    assert invalid.json()["detail"][0]["loc"] == ["body", "vehicleCapacity"]
    assert malformed.json()["detail"][0]["type"] == "json_invalid"


def test_invalid_reference_has_useful_message(tmp_path, scenario):
    scenario["lots"][0]["hospitalId"] = "UNKNOWN"
    with TestClient(create_app(tmp_path / "runs.db", lambda *_: pytest.fail("engine called"))) as client:
        response = client.post("/optimize", json=scenario)
    assert response.status_code == 422
    assert "lots[0].hospitalId" in response.json()["detail"][0]["msg"]


def test_nonfinite_input_has_json_error_not_server_error(tmp_path, scenario):
    scenario["costParameters"]["perKm"] = float("nan")
    with TestClient(create_app(tmp_path / "runs.db", lambda *_: pytest.fail("engine called"))) as client:
        result = client.post("/optimize", content=json.dumps(scenario), headers={"Content-Type": "application/json"})
    assert result.status_code == 422
    assert result.json()["code"] == "INVALID_INPUT"


@pytest.mark.parametrize("failure,status,code", [
    (EngineUnavailable("private failure"), 503, "SERVICE_UNAVAILABLE"),
    (NotImplementedError("private failure"), 503, "SERVICE_UNAVAILABLE"),
    (RuntimeError("private failure"), 502, "ENGINE_FAILURE"),
])
def test_engine_errors_are_distinct_and_cors_visible(tmp_path, scenario, failure, status, code):
    def fail(*args):
        raise failure

    with TestClient(create_app(tmp_path / "runs.db", fail)) as client:
        for route in ("/optimize", "/compare"):
            response = client.post(route, json=scenario, headers={"Origin": ORIGIN})
            assert response.status_code == status
            assert response.json()["code"] == code
            assert isinstance(response.json()["detail"], str)
            assert "private failure" not in response.text
            assert response.headers["access-control-allow-origin"] == ORIGIN


def test_invalid_engine_output_is_not_a_success(tmp_path, scenario):
    with TestClient(create_app(tmp_path / "runs.db", lambda *_: EngineExecution({}, "test"))) as client:
        response = client.post("/optimize", json=scenario)
    assert response.status_code == 502
    assert response.json()["code"] == "ENGINE_FAILURE"


def test_reference_loads_and_deficits_not_modified(tmp_path, scenario):
    with TestClient(create_app(tmp_path / "runs.db", lambda *_: EngineExecution(REFERENCE, "test"))) as client:
        response = client.post("/optimize", json=scenario)
    assert response.status_code == 200
    assert response.json() == REFERENCE
    b = next(v for v in response.json()["route"] if v["hospitalId"] == "B")
    assert [b["loadOnArrival"], b["loadAfterDelivery"], b["loadAfterCollection"]] == [4, 0, 3]


def test_history_rejects_invalid_scenario_with_real_engine(tmp_path, scenario):
    parameters = scenario.pop("searchParameters")
    scenario["vehicleCapacity"] = 0
    with TestClient(create_app(tmp_path / "runs.db")) as client:
        response = client.post("/runs", json={"scenario": scenario, "parameters": parameters})
    assert response.status_code == 422
    assert response.json()["code"] == "INVALID_INPUT"
    assert any(d["loc"] == ["vehicleCapacity"] for d in response.json()["detail"])


def test_unknown_route_preserves_http_code_and_headers(tmp_path):
    with TestClient(create_app(tmp_path / "runs.db")) as client:
        unknown = client.get("/not-found")
        wrong_method = client.put("/optimize")
    assert unknown.status_code == 404 and unknown.json()["code"] == "NOT_FOUND"
    assert wrong_method.status_code == 405 and wrong_method.json()["code"] == "METHOD_NOT_ALLOWED"
    assert "POST" in wrong_method.headers["allow"]


def test_unexpected_server_error_has_safe_json_and_cors(tmp_path):
    app = create_app(tmp_path / "runs.db")

    @app.get("/test-error")
    def bad():
        raise RuntimeError("private failure")

    with TestClient(app, raise_server_exceptions=False) as client:
        response = client.get("/test-error", headers={"Origin": ORIGIN})
    assert response.status_code == 500
    assert response.json()["code"] == "INTERNAL_ERROR"
    assert "private failure" not in response.text
    assert response.headers["access-control-allow-origin"] == ORIGIN
