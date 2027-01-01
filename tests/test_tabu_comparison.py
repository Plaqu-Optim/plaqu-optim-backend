"""Intégration avec la branche O7 installée en dépendance de développement."""
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.main import create_app

pytest.importorskip("plaqu_optim.tabu_modes")


def test_compare_reacts_to_scenario_without_mock(tmp_path):
    path = Path(__file__).parents[1] / "examples" / "scenario_abc.json"
    scenario = json.loads(path.read_text(encoding="utf-8"))
    with TestClient(create_app(tmp_path / "runs.db")) as client:
        response = client.post("/compare", json=scenario)
        assert response.status_code == 200
        data = response.json()
        assert data["method"] == "tabu"
        assert data["separated"]["search"]["stopReason"] == "no_admissible_neighbor"
        assert data["separated"]["search"]["iterations"] == 0
        assert data["combined"]["missingTransfers"] == []
        assert data["separated"]["missingTransfers"] == [
            {"lotId": "AX", "destination": "B", "quantity": 4},
            {"lotId": "BY", "destination": "C", "quantity": 3},
        ]
        assert [v["hospitalId"] for v in data["combined"]["route"]] == ["A", "B", "C"]
        assert data["combined"]["indicators"]["costBreakdown"]["total"] == 22
        stop = data["combined"]["route"][1]
        assert (stop["loadOnArrival"], stop["loadAfterDelivery"], stop["loadAfterCollection"]) == (4, 0, 3)
        assert [(op["type"], op["quantity"], op["loadAfter"]) for op in stop["operations"]] == [
            ("delivery", 4, 0), ("pickup", 3, 3),
        ]
        assert data["separated"]["route"] == []
        assert data["differences"] == {
            "distanceKm": -20, "visits": -3, "totalCost": 58, "shortageUnits": 7,
        }

        scenario["distances"][0]["km"] = None
        blocked = client.post("/compare", json=scenario).json()
        assert blocked["combined"]["route"] == []
        assert blocked["differences"]["totalCost"] == 0

        scenario["distances"][0]["km"] = 8
        scenario["distances"].append({"origin": "B", "destination": "O", "km": 3})
        scenario["searchParameters"]["maxIterations"] = 1
        partial = client.post("/compare", json=scenario).json()
        combined = partial["combined"]
        assert combined["indicators"]["initialGreedy"]["totalCost"] == 46
        assert combined["indicators"]["costBreakdown"]["total"] == 22
        assert combined["search"] == {
            "greedyAttempts": 1, "iterations": 1, "improvements": 1, "stopReason": "max_iterations",
        }
        assert partial["separated"]["indicators"]["remainingShortages"] == [
            {"hospitalId": "C", "category": "A+", "quantity": 3}
        ]


def test_detour_preserves_both_visits_and_all_demand(tmp_path):
    path = Path(__file__).parents[1] / "examples" / "scenario_detour.json"
    with TestClient(create_app(tmp_path / "runs.db")) as client:
        response = client.post("/compare", json=json.loads(path.read_text()))
    assert response.status_code == 200
    data = response.json()
    assert data["combined"]["missingTransfers"] == data["separated"]["missingTransfers"] == []
    route = data["separated"]["route"]
    assert [v["hospitalId"] for v in route] == list("ABDBC")
    assert route[1]["id"] != route[3]["id"]
    assert [op["type"] for op in route[1]["operations"]] == ["delivery"]
    assert [op["type"] for op in route[3]["operations"]] == ["pickup"]
    assert (route[3]["loadOnArrival"], route[3]["loadAfterCollection"]) == (1, 4)
    assert data["combined"]["indicators"]["costBreakdown"]["total"] == 23
    assert data["separated"]["indicators"]["costBreakdown"]["total"] == 26
    assert data["differences"] == {"distanceKm": 3, "visits": 1, "totalCost": 3, "shortageUnits": 0}


@pytest.mark.parametrize("name,total", [("scenario_abc", 22), ("scenario_detour", 23)])
def test_optimize_matches_combined_route_and_cost(tmp_path, name, total):
    path = Path(__file__).parents[1] / "examples" / f"{name}.json"
    scenario = json.loads(path.read_text(encoding="utf-8"))
    with TestClient(create_app(tmp_path / "runs.db")) as client:
        single = client.post("/optimize", json=scenario)
        comparison = client.post("/compare", json=scenario)
    assert single.status_code == comparison.status_code == 200
    plan = single.json()
    combined = comparison.json()["combined"]
    assert plan["costBreakdown"]["total"] == total
    for key in ("initialGreedy", "costBreakdown", "remainingShortages", "expiredUnits", "distanceKm"):
        assert plan[key] == combined["indicators"][key]
    for visit in plan["route"]:
        visit["id"] = visit.pop("visitId")
    assert plan["route"] == combined["route"]
