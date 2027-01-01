"""B20 — smoke checks for the public API surface and OpenAPI contract."""
from fastapi.testclient import TestClient

from app.main import app


def test_api_health_and_openapi_are_available():
    with TestClient(app) as client:
        health = client.get("/health")
        docs = client.get("/openapi.json")

    assert health.status_code == 200
    assert health.json() == {"status": "ok"}
    assert docs.status_code == 200
    assert docs.json()["info"]["title"] == "Plaqu'Optim API"


def test_expected_api_routes_are_registered_in_openapi():
    with TestClient(app) as client:
        paths = client.get("/openapi.json").json()["paths"]

    assert "/health" in paths
    assert "/optimize" in paths and "post" in paths["/optimize"]
    assert "/compare" in paths and "post" in paths["/compare"]
    assert "/runs" in paths and "post" in paths["/runs"]
    assert "/runs/{run_id}" in paths and "get" in paths["/runs/{run_id}"]
    assert "/runs/{run_id}/replay" in paths
