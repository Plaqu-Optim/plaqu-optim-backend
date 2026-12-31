import csv
from io import StringIO
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.schemas import OptimizationResult, Scenario
from app.services.csv_export import OPERATION_COLUMNS, SUMMARY_COLUMNS, operations_csv, summary_csv

ROOT = Path(__file__).resolve().parents[1]
EXAMPLES = ROOT / "examples"
SCENARIO = json.loads((EXAMPLES / "scenario_abc.json").read_text(encoding="utf-8"))
REFERENCE = json.loads((EXAMPLES / "reference_result.json").read_text(encoding="utf-8"))
EMPTY = json.loads((EXAMPLES / "empty_result.json").read_text(encoding="utf-8"))


def fixture():
    return json.loads(json.dumps(SCENARIO))


def test_examples_match_b2_contract():
    scenario = Scenario.model_validate(SCENARIO)
    assert scenario.depot == "O"
    assert len(scenario.distances) == 4
    assert OptimizationResult.model_validate(REFERENCE).costBreakdown.total == 22
    assert OptimizationResult.model_validate(EMPTY).costBreakdown.total == 80


@pytest.mark.parametrize("field,bad", [
    ("date", "2026-1-5"), ("date", "2026-02-30"), ("date", 20261201),
    ("vehicleCapacity", 0), ("vehicleCapacity", 1.5), ("vehicleCapacity", True),
    ("costParameters", {"perKm": -1, "perShortage": 10, "perExpired": 2}),
    ("searchParameters", {"maxIterations": 0, "tabuTenure": 5, "maxWithoutImprovement": 20}),
])
def test_invalid_scalar_fields(field, bad):
    value = fixture()
    value[field] = bad
    with pytest.raises(ValidationError):
        Scenario.model_validate(value)


def test_partial_distances_and_forbidden_links():
    value = fixture()
    value["distances"][0]["km"] = None
    assert Scenario.model_validate(value).distances[0].km is None
    value["distances"] = [d for d in value["distances"] if (d["origin"], d["destination"]) != ("A", "C")]
    value["forbiddenLinks"] = [{"origin": "A", "destination": "C"}]
    assert len(Scenario.model_validate(value).forbiddenLinks) == 1
    value["forbiddenLinks"] = [{"origin": "O", "destination": "A"}]
    with pytest.raises(ValidationError, match="à la fois interdite"):
        Scenario.model_validate(value)
    value["forbiddenLinks"] = [{"origin": "A", "destination": "Z"}]
    with pytest.raises(ValidationError, match="liaison invalide"):
        Scenario.model_validate(value)


def test_references_categories_and_unknown_fields():
    value = fixture()
    value["lots"][0]["category"] = "Z"
    with pytest.raises(ValidationError):
        Scenario.model_validate(value)
    value = fixture()
    value["unknown"] = 1
    with pytest.raises(ValidationError):
        Scenario.model_validate(value)
    value = fixture()
    value["demands"][0]["hospitalId"] = "Z"
    with pytest.raises(ValidationError, match="hôpital inconnu"):
        Scenario.model_validate(value)


def test_result_validation():
    value = json.loads(json.dumps(REFERENCE))
    value["costBreakdown"]["total"] = 999
    with pytest.raises(ValidationError, match="somme"):
        OptimizationResult.model_validate(value)
    value = json.loads(json.dumps(REFERENCE))
    value["route"][0]["operations"][0]["loadAfter"] = 99
    with pytest.raises(ValidationError):
        OptimizationResult.model_validate(value)


def test_b9_operations_csv_uses_only_computed_values():
    content = operations_csv(OptimizationResult.model_validate(REFERENCE))
    rows = list(csv.reader(StringIO(content)))
    assert tuple(rows[0]) == OPERATION_COLUMNS
    assert len(rows) == 5
    assert rows[1][1:8] == ["V1", "A", "pickup", "AX", "X", "4", "4"]
    assert rows[3][1:8] == ["V2", "B", "pickup", "BY", "Y", "3", "3"]


def test_b9_summary_csv_for_one_and_several_results():
    reference = OptimizationResult.model_validate(REFERENCE)
    empty = OptimizationResult.model_validate(EMPTY)
    content = summary_csv([reference, empty])
    rows = list(csv.reader(StringIO(content)))
    assert tuple(rows[0]) == SUMMARY_COLUMNS
    assert rows[1][0] == "reference" and rows[1][-2] == "22.0"
    assert rows[2][0] == "no-sharing" and rows[2][-2] == "80.0"
