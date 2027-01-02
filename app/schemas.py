"""B2 — Contrat Pydantic d'entrée et de sortie, aligné sur le frontend et O1/O2."""
from datetime import date
from math import isclose
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

Identifier = Annotated[str, Field(min_length=1, max_length=100, pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")]
Quantity = Annotated[int, Field(strict=True, ge=0)]
PositiveQuantity = Annotated[int, Field(strict=True, gt=0)]
Metric = Annotated[float, Field(strict=True, ge=0, allow_inf_nan=False)]
Category = Literal["O-", "O+", "A-", "A+", "B-", "B+", "AB-", "AB+", "X", "Y"]


class Schema(BaseModel):
    model_config = ConfigDict(extra="forbid")


def validate_date(value):
    if type(value) is date:
        return value
    if not isinstance(value, str):
        raise ValueError("Date attendue au format AAAA-MM-JJ")
    try:
        parsed = date.fromisoformat(value)
    except ValueError:
        raise ValueError("Date invalide, format AAAA-MM-JJ") from None
    if parsed.isoformat() != value:
        raise ValueError("Date attendue au format AAAA-MM-JJ")
    return parsed


class Hospital(Schema):
    id: Identifier
    name: str | None = None


class Lot(Schema):
    id: Identifier
    hospitalId: Identifier
    category: Category
    quantity: Quantity
    expiresOn: date

    _iso_date = field_validator("expiresOn", mode="before")(validate_date)


class Demand(Schema):
    hospitalId: Identifier
    category: Category
    quantity: Quantity


class Link(Schema):
    origin: Identifier
    destination: Identifier


class Distance(Schema):
    origin: Identifier
    destination: Identifier
    km: Metric | None


class CostParameters(Schema):
    perKm: Metric
    perShortage: Metric
    perExpired: Metric


class SearchParameters(Schema):
    maxIterations: PositiveQuantity
    tabuTenure: PositiveQuantity
    maxWithoutImprovement: PositiveQuantity


def unique(values, label):
    if len(values) != len(set(values)):
        raise ValueError(f"{label} : doublon interdit")


class Scenario(Schema):
    date: date
    depot: Identifier
    hospitals: Annotated[list[Hospital], Field(min_length=1)]
    lots: list[Lot]
    demands: list[Demand]
    distances: list[Distance]
    forbiddenLinks: list[Link] = Field(default_factory=list)
    vehicleCapacity: PositiveQuantity
    costParameters: CostParameters
    searchParameters: SearchParameters

    _iso_date = field_validator("date", mode="before")(validate_date)

    @model_validator(mode="after")
    def validate_references(self):
        hospitals = [h.id for h in self.hospitals]
        unique(hospitals, "hospitals.id")
        unique([lot.id for lot in self.lots], "lots.id")
        unique([(d.hospitalId, d.category) for d in self.demands], "demands")
        if self.depot in hospitals:
            raise ValueError("depot doit être distinct des hôpitaux")
        sites = set(hospitals) | {self.depot}
        for field in ("lots", "demands"):
            for i, item in enumerate(getattr(self, field)):
                if item.hospitalId not in hospitals:
                    raise ValueError(f"{field}[{i}].hospitalId : hôpital inconnu")
        pairs = [(d.origin, d.destination) for d in self.distances]
        unique(pairs, "distances")
        for i, (origin, destination) in enumerate(pairs):
            if origin not in sites or destination not in sites or origin == destination:
                raise ValueError(f"distances[{i}] : liaison invalide")
        forbidden = [(link.origin, link.destination) for link in self.forbiddenLinks]
        unique(forbidden, "forbiddenLinks")
        for i, (origin, destination) in enumerate(forbidden):
            if origin not in sites or destination not in sites or origin == destination:
                raise ValueError(f"forbiddenLinks[{i}] : liaison invalide")
        if set(pairs) & set(forbidden):
            raise ValueError("Une liaison ne peut pas être à la fois interdite et distancée")
        return self


class Operation(Schema):
    transferId: Identifier
    type: Literal["delivery", "pickup"]
    lotId: Identifier
    category: Category
    quantity: PositiveQuantity
    loadAfter: Quantity


class Visit(Schema):
    visitId: Identifier
    hospitalId: Identifier
    loadOnArrival: Quantity
    loadAfterDelivery: Quantity
    loadAfterCollection: Quantity
    operations: Annotated[list[Operation], Field(min_length=1)]

    @model_validator(mode="after")
    def validate_loads(self):
        load = self.loadOnArrival
        collected = False
        after_delivery = load
        for op in self.operations:
            if op.type == "pickup":
                collected = True
                load += op.quantity
            else:
                if collected:
                    raise ValueError("Dépôt avant collecte dans une visite")
                load -= op.quantity
                after_delivery = load
            if load < 0 or op.loadAfter != load:
                raise ValueError("Charge après opération incohérente")
        if self.loadAfterDelivery != after_delivery or self.loadAfterCollection != load:
            raise ValueError("Charges de visite incohérentes")
        return self


class Transfer(Schema):
    id: Identifier
    lotId: Identifier
    origin: Identifier
    destination: Identifier
    category: Category
    quantity: PositiveQuantity


class CostBreakdown(Schema):
    transport: Metric
    shortage: Metric
    expiration: Metric
    total: Metric

    @model_validator(mode="after")
    def validate_total(self):
        if not isclose(self.total, self.transport + self.shortage + self.expiration,
                       rel_tol=1e-9, abs_tol=1e-9):
            raise ValueError("Le coût total doit être la somme des trois composantes")
        return self


class GreedyIndicators(Schema):
    totalCost: Metric


class ShortageDetail(Schema):
    """Couverture par demande après réservation locale et transferts du plan."""
    hospitalId: Identifier
    category: Category
    initialShortage: Quantity
    delivered: Quantity
    remaining: Quantity
    status: Literal["covered", "partial", "uncovered"]

    @model_validator(mode="after")
    def validate_coverage(self):
        if self.initialShortage != self.delivered + self.remaining:
            raise ValueError("Déficit initial incohérent avec livré et restant")
        expected = "covered" if self.remaining == 0 else "partial" if self.delivered else "uncovered"
        if self.status != expected:
            raise ValueError("Statut de couverture incohérent")
        return self


class OptimizationResult(Schema):
    mode: Identifier
    route: list[Visit]
    transfers: list[Transfer]
    remainingShortages: list[Demand]
    expiredUnits: Quantity
    distanceKm: Metric
    costBreakdown: CostBreakdown
    runtimeMs: Metric
    initialGreedy: GreedyIndicators | None = None
    # Absent dans les résultats historiques V1.
    shortageDetails: list[ShortageDetail] | None = None

    @model_validator(mode="after")
    def validate_result(self):
        unique([v.visitId for v in self.route], "route.visitId")
        unique([t.id for t in self.transfers], "transfers.id")
        unique([(d.hospitalId, d.category) for d in self.remainingShortages], "remainingShortages")
        if self.shortageDetails is not None:
            unique([(d.hospitalId, d.category) for d in self.shortageDetails], "shortageDetails")
            remaining = {(d.hospitalId, d.category): d.quantity for d in self.remainingShortages if d.quantity}
            details = {(d.hospitalId, d.category): d.remaining for d in self.shortageDetails if d.remaining}
            if remaining != details:
                raise ValueError("Détails de couverture et déficits restants incohérents")
        transfers = {t.id: t for t in self.transfers}
        pickups, deliveries = set(), set()
        load = 0
        for visit in self.route:
            if visit.loadOnArrival != load:
                raise ValueError("Charge incohérente entre visites")
            for op in visit.operations:
                t = transfers.get(op.transferId)
                if t is None or (t.lotId, t.category, t.quantity) != (op.lotId, op.category, op.quantity):
                    raise ValueError("Opération et transfert incohérents")
                if op.type == "pickup":
                    if t.id in pickups or visit.hospitalId != t.origin:
                        raise ValueError("Collecte incohérente")
                    pickups.add(t.id)
                else:
                    if t.id not in pickups or t.id in deliveries or visit.hospitalId != t.destination:
                        raise ValueError("Livraison incohérente")
                    deliveries.add(t.id)
            load = visit.loadAfterCollection
        if load != 0 or pickups != set(transfers) or deliveries != set(transfers):
            raise ValueError("Transferts incomplets ou retour non vide")
        return self
