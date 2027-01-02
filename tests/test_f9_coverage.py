import json
from copy import deepcopy
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.main import create_app
from app.schemas import OptimizationResult, ShortageDetail
from app.services.optimizer_service import optimize_scenario


EXAMPLE = Path(__file__).resolve().parents[1] / "examples" / "scenario_abc.json"


def scenario_for_test():
    return json.loads(EXAMPLE.read_text(encoding="utf-8"))


@pytest.mark.parametrize("capacity, expected_status", [(4, "covered"), (1, "partial")])
def test_real_engine_coverage_matches_remaining(capacity, expected_status):
    scenario = scenario_for_test()
    scenario["vehicleCapacity"] = capacity
    parameters = scenario.pop("searchParameters")
    result = OptimizationResult.model_validate(optimize_scenario(scenario, parameters))
    assert result.shortageDetails
    assert {row.status for row in result.shortageDetails} == {expected_status}
    remaining = {(r.hospitalId, r.category): r.quantity for r in result.remainingShortages}
    for row in result.shortageDetails:
        assert row.initialShortage == row.delivered + row.remaining
        assert row.remaining == remaining.get((row.hospitalId, row.category), 0)


def test_no_transport_and_local_reservation_are_distinct():
    scenario = scenario_for_test()
    scenario["distances"] = []
    scenario["demands"].append({"hospitalId": "A", "category": "O-", "quantity": 1})
    parameters = scenario.pop("searchParameters")
    result = OptimizationResult.model_validate(optimize_scenario(scenario, parameters))
    rows = {(r.hospitalId, r.category): r for r in result.shortageDetails}
    assert (rows["A", "O-"].initialShortage, rows["A", "O-"].delivered,
            rows["A", "O-"].remaining, rows["A", "O-"].status) == (0, 0, 0, "covered")
    assert rows["B", "O-"].status == "uncovered"
    assert sum(r.remaining for r in rows.values()) == 7


def test_detail_rejects_inconsistent_quantities_and_status():
    row = dict(hospitalId="A", category="O-", initialShortage=5, delivered=2,
               remaining=3, status="partial")
    for changes in ({"delivered": 1}, {"status": "uncovered"}, {"remaining": -1}):
        with pytest.raises(ValidationError):
            ShortageDetail.model_validate({**row, **changes})


def test_http_response_preserves_legacy_and_adds_coverage(tmp_path):
    scenario = deepcopy(scenario_for_test())
    scenario["vehicleCapacity"] = 1
    with TestClient(create_app(tmp_path / "runs.db")) as client:
        response = client.post("/optimize", json=scenario)
    assert response.status_code == 200
    result = response.json()
    assert result["remainingShortages"]
    assert sum(r["quantity"] for r in result["remainingShortages"]) == sum(
        r["remaining"] for r in result["shortageDetails"]
    )
    assert all(r["initialShortage"] == r["delivered"] + r["remaining"]
               for r in result["shortageDetails"])
