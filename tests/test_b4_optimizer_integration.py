import json
from copy import deepcopy
from pathlib import Path

from app.schemas import OptimizationResult
from app.services.optimizer_service import optimize_scenario

ROOT = Path(__file__).resolve().parents[1]
SCENARIO = json.loads((ROOT / "examples" / "scenario_abc.json").read_text(encoding="utf-8"))


def test_b4_converts_reference_scenario_and_returns_b2_contract():
    scenario = deepcopy(SCENARIO)
    parameters = scenario.pop("searchParameters")
    result = optimize_scenario(scenario, parameters)
    validated = OptimizationResult.model_validate(result)

    assert validated.mode == "tabu"
    assert validated.costBreakdown.total == (
        validated.costBreakdown.transport
        + validated.costBreakdown.shortage
        + validated.costBreakdown.expiration
    )
    assert validated.runtimeMs >= 0
    assert validated.initialGreedy is not None


def test_b4_preserves_partial_coverage_as_normal_result():
    scenario = json.loads((ROOT / "examples" / "scenario_abc.json").read_text(encoding="utf-8"))
    scenario["vehicleCapacity"] = 1
    parameters = scenario.pop("searchParameters")

    result = OptimizationResult.model_validate(optimize_scenario(scenario, parameters))

    assert result.remainingShortages
    assert result.costBreakdown.shortage > 0


def test_b4_rejects_unconvertible_scenario():
    parameters = SCENARIO["searchParameters"]
    try:
        optimize_scenario({"date": "bad"}, parameters)
    except ValueError as exc:
        assert "incompatible" in str(exc)
    else:
        raise AssertionError("Un scénario invalide doit être refusé")
