"""B4 — conversion du contrat backend vers O1/O3/O5 et retour."""
from datetime import date
from time import perf_counter

from plaqu_optim.cost import evaluate_plan
from plaqu_optim.greedy_modes import search_mode
from plaqu_optim.visit_modes import VisitMode
from plaqu_optim.models import (
    CostParameters, Demand, Distance, Hospital, Lot, Scenario, Transfer,
)
from plaqu_optim.stock import prepare_stock
from plaqu_optim.tabu import optimize_tabu
from plaqu_optim.validator import validate_plan


def optimize_scenario(scenario_data: dict, parameters: dict) -> dict:
    """Exécuter O3 puis O5 et produire une réponse conforme au contrat B2."""
    try:
        scenario = Scenario(
            date=date.fromisoformat(scenario_data["date"]),
            hospitals=tuple(Hospital(h["id"], h.get("name") or "") for h in scenario_data["hospitals"]),
            lots=tuple(Lot(l["id"], l["hospitalId"], l["category"], l["quantity"], date.fromisoformat(l["expiresOn"])) for l in scenario_data["lots"]),
            demands=tuple(Demand(d["hospitalId"], d["category"], d["quantity"]) for d in scenario_data["demands"]),
            depot_id=scenario_data["depot"],
            distances=tuple(Distance(d["origin"], d["destination"], d["km"]) for d in scenario_data["distances"] if d["km"] is not None),
            vehicle_capacity=scenario_data["vehicleCapacity"],
            costs=CostParameters(
                per_km=scenario_data["costParameters"]["perKm"],
                per_shortage=scenario_data["costParameters"]["perShortage"],
                per_expired=scenario_data["costParameters"]["perExpired"],
            ),
        )
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("Scénario B2 incompatible avec le moteur optimizer") from exc

    started = perf_counter()
    # Même amorce O7 que /compare, y compris quand deux envois sont nécessaires.
    greedy = search_mode(scenario, VisitMode.COMBINED, budget=parameters["maxIterations"])
    result = optimize_tabu(
        scenario,
        initial_plan=greedy.plan,
        max_iterations=parameters["maxIterations"],
        tabu_tenure=parameters["tabuTenure"],
        max_without_improvement=parameters["maxWithoutImprovement"],
    )
    plan = result.plan
    validation = validate_plan(scenario, plan)
    if not validation.is_valid:
        raise ValueError("L'optimizer a renvoyé une tournée infaisable")
    breakdown = evaluate_plan(scenario, plan)
    # Même réservation locale que evaluate_plan. La différence représente les
    # livraisons interhospitalières effectivement retenues dans le plan.
    initial = prepare_stock(scenario).deficits
    shortage_details = []
    for (hospital, category), shortage in sorted(initial.items()):
        remaining = breakdown.remaining_shortages[hospital, category]
        delivered = shortage - remaining
        status = "covered" if remaining == 0 else "partial" if delivered else "uncovered"
        shortage_details.append({
            "hospitalId": hospital, "category": category,
            "initialShortage": shortage, "delivered": delivered,
            "remaining": remaining, "status": status,
        })

    transfers = {transfer.id: transfer for transfer in plan.transfers}
    lots = {lot.id: lot for lot in scenario.lots}
    route = []
    for visit, loads in zip(plan.visits, validation.loads):
        operations = []
        current_load = loads.arrival
        for transfer_id in visit.deliveries:
            transfer = transfers[transfer_id]
            current_load -= transfer.quantity
            operations.append({
                "transferId": transfer_id, "type": "delivery", "lotId": transfer.lot_id,
                "category": lots[transfer.lot_id].category, "quantity": transfer.quantity,
                "loadAfter": current_load,
            })
        for transfer_id in visit.pickups:
            transfer = transfers[transfer_id]
            current_load += transfer.quantity
            operations.append({
                "transferId": transfer_id, "type": "pickup", "lotId": transfer.lot_id,
                "category": lots[transfer.lot_id].category, "quantity": transfer.quantity,
                "loadAfter": current_load,
            })
        route.append({
            "visitId": visit.id, "hospitalId": visit.hospital_id,
            "loadOnArrival": loads.arrival, "loadAfterDelivery": loads.after_delivery,
            "loadAfterCollection": loads.departure, "operations": operations,
        })

    return {
        "mode": "tabu",
        "route": route,
        "transfers": [
            {"id": t.id, "lotId": t.lot_id, "origin": lots[t.lot_id].hospital_id,
             "destination": t.destination_id, "category": lots[t.lot_id].category,
             "quantity": t.quantity}
            for t in plan.transfers
        ],
        "remainingShortages": [
            {"hospitalId": hospital, "category": category, "quantity": quantity}
            for (hospital, category), quantity in sorted(breakdown.remaining_shortages.items()) if quantity
        ],
        "shortageDetails": shortage_details,
        "expiredUnits": sum(breakdown.expired_by_lot.values()),
        "distanceKm": breakdown.distance_km,
        "costBreakdown": {"transport": breakdown.transport, "shortage": breakdown.shortage,
                          "expiration": breakdown.expiration, "total": breakdown.total},
        "runtimeMs": (perf_counter() - started) * 1000,
        "initialGreedy": {"totalCost": result.initial_cost},
    }
