from pathlib import Path

import pytest
from pydantic import ValidationError

from app.comparison_models import ComparisonResponse, Plan
from app.services.comparison import compare_plans


def example():
    path = Path(__file__).parents[1] / "examples" / "compare-response.json"
    return ComparisonResponse.model_validate_json(path.read_text(encoding="utf-8"))


def test_reference_and_reverse_deltas():
    data = example()
    assert compare_plans(data.combined, data.separated) == data
    reverse = compare_plans(data.separated, data.combined)
    assert reverse.differences.model_dump() == {
        "visits": -2, "distanceKm": -6, "totalCost": -16, "shortageUnits": -1,
    }


def test_empty_routes_and_multiple_shortages():
    first = example().combined
    first.route = []
    second = first.model_copy(deep=True)
    second.indicators.remainingShortages = [
        first.indicators.remainingShortages[0].model_copy(update={"quantity": 2}),
        first.indicators.remainingShortages[0].model_copy(update={"hospitalId": "B", "quantity": 3}),
    ]
    delta = compare_plans(first, second).differences
    assert delta.visits == delta.distanceKm == delta.totalCost == 0
    assert delta.shortageUnits == 5


def test_repeated_hospital_requires_distinct_visit_ids():
    plan = example().separated.model_dump()
    plan["route"][3]["id"] = plan["route"][1]["id"]
    with pytest.raises(ValidationError):
        Plan.model_validate(plan)


@pytest.mark.parametrize("field,value", [
    ("distanceKm", float("inf")), ("runtimeMs", -1), ("expiredUnits", 0.5),
])
def test_invalid_metrics(field, value):
    plan = example().combined.model_dump()
    plan["indicators"][field] = value
    with pytest.raises(ValidationError):
        Plan.model_validate(plan)
