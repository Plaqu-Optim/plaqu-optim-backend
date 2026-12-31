"""Adaptation B2 vers O7 pour le calcul glouton des deux modes."""
from time import perf_counter

from app.comparison_models import ComparisonScenario, MissingTransfer, Plan
from app.services.run_engine import EngineUnavailable


def greedy_plans(body: ComparisonScenario) -> tuple[Plan, Plan]:
    try:
        from plaqu_optim.comparison import compare_modes
        from plaqu_optim.visit_modes import check_visits, VisitMode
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

    lots = {lot.id: lot for lot in scenario.lots}

    def calculate(mode: str):
        start = perf_counter()
        result = search_mode(scenario, mode, budget=body.searchParameters.maxIterations)
        elapsed = (perf_counter() - start) * 1000
        cost = result.cost
        loads = check_visits(scenario, result.plan, VisitMode(mode))
        transfers = {t.id: t for t in result.plan.transfers}
        route = []
        for visit, trace in zip(result.plan.visits, loads, strict=True):
            operations = []
            load = trace.arrival
            for kind, ids in (("delivery", visit.deliveries), ("pickup", visit.pickups)):
                for key in ids:
                    transfer = transfers[key]
                    lot = lots[transfer.lot_id]
                    load += transfer.quantity if kind == "pickup" else -transfer.quantity
                    operations.append({
                        "type": kind, "transferId": key, "lotId": lot.id,
                        "category": lot.category, "quantity": transfer.quantity, "loadAfter": load,
                    })
            route.append({
                "id": visit.id, "hospitalId": visit.hospital_id,
                "loadOnArrival": trace.arrival, "loadAfterDelivery": trace.after_delivery,
                "loadAfterCollection": trace.departure, "operations": operations,
            })
        return result.plan, Plan.model_validate({
            "route": route,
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

    first, combined = calculate("combined")
    second, separated = calculate("separated")
    report = compare_modes(scenario, first, second)

    def missing(amounts: dict[tuple[str, str], int]) -> list[MissingTransfer]:
        return [MissingTransfer(lotId=lot, destination=site, quantity=quantity)
                for (lot, site), quantity in sorted(amounts.items())]

    combined.missingTransfers = missing(report.missing_in_combined)
    separated.missingTransfers = missing(report.missing_in_separated)
    return combined, separated
