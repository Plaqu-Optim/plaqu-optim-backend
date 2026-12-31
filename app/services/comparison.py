"""B7 : soumettre deux copies du même scénario et comparer les résultats."""
from copy import deepcopy

from app.comparison_models import ComparisonResponse, ComparisonScenario, Differences, Plan
from app.services.run_engine import Runner


def compare_plans(combined: Plan, separated: Plan) -> ComparisonResponse:
    first, second = combined.indicators, separated.indicators
    return ComparisonResponse(
        combined=combined,
        separated=separated,
        differences=Differences(
            visits=len(separated.route) - len(combined.route),
            distanceKm=second.distanceKm - first.distanceKm,
            totalCost=second.costBreakdown.total - first.costBreakdown.total,
            shortageUnits=second.shortage_units - first.shortage_units,
        ),
    )


def compare_scenario(body: ComparisonScenario, runner: Runner | None) -> ComparisonResponse:
    if runner is None:
        from app.services.greedy_comparison import greedy_plans

        combined, separated = greedy_plans(body)
        return compare_plans(combined, separated).model_copy(update={"method": "greedy"})

    scenario = body.model_dump(mode="json", exclude_unset=True)
    parameters = scenario.pop("searchParameters")
    seed = parameters.pop("seed", None)

    def calculate(mode: str) -> Plan:
        options = deepcopy(parameters)
        options["visitMode"] = mode
        execution = runner(deepcopy(scenario), options, seed)
        return Plan.from_engine(execution.result, mode)

    return compare_plans(calculate("combined"), calculate("separated"))
