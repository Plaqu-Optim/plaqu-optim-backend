"""Adaptation B2 vers O7 pour le calcul glouton des deux modes."""
from time import perf_counter

from app.comparison_models import ComparisonScenario, Plan
from app.services.run_engine import EngineUnavailable


def greedy_plans(body: ComparisonScenario) -> tuple[Plan, Plan]:
    try:
        from plaqu_optim.greedy_modes import search_mode
        from plaqu_optim.models import CostParameters, Demand, Distance, Hospital, Lot, Scenario
    except ImportError as exc:
        raise EngineUnavailable("Installer la version O7 du moteur") from exc

    costs = body.costParameters
    scenario = Scenario(
        date=body.date,
        hospitals=tuple(Hospital(h.id, h.name or "") for h in body.hospitals),
        lots=tuple(Lot(lot.id, lot.hospitalId, lot.category, lot.quantity, lot.expiresOn)
                   for lot in body.lots),
        demands=tuple(Demand(d.hospitalId, d.category, d.quantity) for d in body.demands),
        depot_id=body.depot,
        distances=tuple(Distance(d.origin, d.destination, d.km)
                        for d in body.distances if d.km is not None),
        vehicle_capacity=body.vehicleCapacity,
        costs=CostParameters(costs.perKm, costs.perShortage, costs.perExpired),
    )

    def calculate(mode: str) -> Plan:
        start = perf_counter()
        result = search_mode(scenario, mode, budget=body.searchParameters.maxIterations)
        elapsed = (perf_counter() - start) * 1000
        cost = result.cost
        return Plan.model_validate({
            "route": [{"id": v.id, "hospitalId": v.hospital_id} for v in result.plan.visits],
            "indicators": {
                "distanceKm": cost.distance_km,
                "runtimeMs": elapsed,
                "expiredUnits": sum(cost.expired_by_lot.values()),
                "remainingShortages": [
                    {"hospitalId": hospital, "category": category, "quantity": quantity}
                    for (hospital, category), quantity in cost.remaining_shortages.items()
                    if quantity > 0
                ],
                "costBreakdown": {
                    "transport": cost.transport, "shortage": cost.shortage,
                    "expiration": cost.expiration, "total": cost.total,
                },
            },
        })

    return calculate("combined"), calculate("separated")
