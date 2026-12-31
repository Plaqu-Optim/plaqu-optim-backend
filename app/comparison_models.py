"""Comparaison B7/F7 à partir du scénario B2."""
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, StringConstraints, model_validator

from app.schemas import Identifier as VisitId, Visit as BaseVisit
from app.schemas import Scenario, SearchParameters as BaseSearchParameters

Identifier = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Quantity = Annotated[int, Field(ge=0)]
Metric = Annotated[float, Field(ge=0)]


class ComparisonModel(BaseModel):
    model_config = ConfigDict(strict=True, allow_inf_nan=False)


class SearchParameters(BaseSearchParameters):
    seed: StrictInt | None = None


class ComparisonScenario(Scenario):
    searchParameters: SearchParameters


class DetailedVisit(BaseVisit):
    visitId: VisitId = Field(alias="id")

    @property
    def id(self) -> str:
        return self.visitId


class Visit(ComparisonModel):
    model_config = ConfigDict(extra="forbid")

    id: Identifier
    hospitalId: Identifier


class Shortage(ComparisonModel):
    hospitalId: Identifier
    category: Identifier
    quantity: Quantity


class CostBreakdown(ComparisonModel):
    transport: Metric
    shortage: Metric
    expiration: Metric
    total: Metric


class Greedy(ComparisonModel):
    totalCost: Metric


class Indicators(ComparisonModel):
    distanceKm: Metric
    runtimeMs: Metric
    expiredUnits: Quantity
    costBreakdown: CostBreakdown
    remainingShortages: list[Shortage]
    initialGreedy: Greedy | None = None

    @property
    def shortage_units(self) -> int:
        return sum(item.quantity for item in self.remainingShortages)


class MissingTransfer(ComparisonModel):
    lotId: Identifier
    destination: Identifier
    quantity: Annotated[int, Field(gt=0)]


class SearchStats(ComparisonModel):
    greedyAttempts: Quantity
    iterations: Quantity
    improvements: Quantity
    stopReason: Literal["max_iterations", "max_without_improvement", "no_admissible_neighbor"]


class Plan(ComparisonModel):
    search: SearchStats | None = None
    missingTransfers: list[MissingTransfer] | None = None
    route: list[DetailedVisit | Visit]
    indicators: Indicators

    @classmethod
    def from_engine(cls, result: dict, mode: str) -> "Plan":
        """Accepter la vue F7 ou projeter un résultat B2 sur ses indicateurs."""
        if "mode" in result and result["mode"] != mode:
            raise ValueError("Le mode retourné ne correspond pas au mode demandé")
        if "indicators" in result:
            return cls.model_validate(result)
        # B2 expose les indicateurs à la racine et nomme les passages visitId.
        route = []
        for stop in result["route"]:
            visit = dict(stop)
            visit["id"] = visit.pop("visitId")
            route.append(visit)
        return cls(
            route=route,
            indicators=Indicators.model_validate(result),
        )

    @model_validator(mode="after")
    def unique_visit_ids(self):
        if len({visit.id for visit in self.route}) != len(self.route):
            raise ValueError("Chaque passage doit avoir un identifiant distinct")
        return self


class Differences(ComparisonModel):
    distanceKm: float
    visits: int
    totalCost: float
    shortageUnits: int


class ComparisonResponse(ComparisonModel):
    method: Literal["greedy", "tabu"] | None = None
    convention: Literal["separated-minus-combined"] = "separated-minus-combined"
    combined: Plan
    separated: Plan
    differences: Differences
