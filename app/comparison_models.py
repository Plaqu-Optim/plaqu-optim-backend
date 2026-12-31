"""Contrat provisoire B7/F7, à raccorder au scénario commun B2."""
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, JsonValue, StringConstraints, model_validator

Identifier = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
Quantity = Annotated[int, Field(ge=0)]
Metric = Annotated[float, Field(ge=0)]


class ComparisonModel(BaseModel):
    model_config = ConfigDict(strict=True, allow_inf_nan=False)


class SearchParameters(ComparisonModel):
    model_config = ConfigDict(extra="allow")
    seed: int | None = None


class ComparisonScenario(ComparisonModel):
    model_config = ConfigDict(extra="allow")
    date: Identifier
    hospitals: list[dict[str, JsonValue] | Identifier] = Field(min_length=1)
    lots: list[dict[str, JsonValue]]
    demands: list[dict[str, JsonValue]]
    depot: Identifier
    distances: list[JsonValue] | dict[str, JsonValue]
    vehicleCapacity: int = Field(gt=0)
    costParameters: dict[str, JsonValue]
    searchParameters: SearchParameters


class Visit(ComparisonModel):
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


class Plan(ComparisonModel):
    route: list[Visit]
    indicators: Indicators

    @classmethod
    def from_engine(cls, result: dict, mode: str) -> "Plan":
        """Accepter la vue F7 ou projeter un résultat B2 sur ses indicateurs."""
        if "mode" in result and result["mode"] != mode:
            raise ValueError("Le mode retourné ne correspond pas au mode demandé")
        if "indicators" in result:
            return cls.model_validate(result)
        # B2 expose les indicateurs à la racine et nomme les passages visitId.
        return cls(
            route=[Visit(id=v["visitId"], hospitalId=v["hospitalId"]) for v in result["route"]],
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
    convention: Literal["separated-minus-combined"] = "separated-minus-combined"
    combined: Plan
    separated: Plan
    differences: Differences
