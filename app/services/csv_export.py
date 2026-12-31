"""B9 — Conversion des résultats déjà calculés, sans relancer le moteur."""
import csv
from io import StringIO

from fastapi.responses import Response

from app.schemas import OptimizationResult

OPERATION_COLUMNS = ("visit_number", "visit_id", "hospital", "operation_type", "lot_id",
                     "category", "quantity", "load_after_operation")
SUMMARY_COLUMNS = ("mode", "distance_km", "visits", "shortage_units", "expired_units",
                   "transport_cost", "shortage_penalty", "expiration_penalty", "total_cost",
                   "runtime_ms")


def to_csv(columns, rows):
    stream = StringIO(newline="")
    writer = csv.writer(stream)
    writer.writerow(columns)
    writer.writerows(rows)
    return stream.getvalue()


def operations_csv(result: OptimizationResult) -> str:
    rows = []
    for number, visit in enumerate(result.route, 1):
        for op in visit.operations:
            rows.append((number, visit.visitId, visit.hospitalId, op.type, op.lotId,
                         op.category, op.quantity, op.loadAfter))
    return to_csv(OPERATION_COLUMNS, rows)


def summary_csv(results: list[OptimizationResult]) -> str:
    rows = []
    for result in results:
        cost = result.costBreakdown
        rows.append((result.mode, result.distanceKm, len(result.route),
                     sum(d.quantity for d in result.remainingShortages),
                     result.expiredUnits, cost.transport, cost.shortage,
                     cost.expiration, cost.total, result.runtimeMs))
    return to_csv(SUMMARY_COLUMNS, rows)


def download(content: str, filename: str) -> Response:
    return Response(content=content.encode("utf-8"), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": f'attachment; filename="{filename}"'})
