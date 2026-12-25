"""Enveloppes d'historique B8, indépendantes du schéma métier B2."""
from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field, JsonValue, StrictInt, model_validator


class RunRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    scenario: dict[str, JsonValue]
    parameters: dict[str, JsonValue] = Field(default_factory=dict)
    seed: StrictInt | None = None

    @model_validator(mode="after")
    def consistent_seed(self):
        if "seed" in self.parameters:
            seed = self.parameters["seed"]
            if type(seed) is not int:
                raise ValueError("parameters.seed doit être un entier")
            if self.seed is not None and self.seed != seed:
                raise ValueError("Les deux graines sont contradictoires")
            self.seed = seed
        return self


class RecordedRun(RunRequest):
    id: str
    created_at: datetime
    engine_version: str
    result: dict[str, JsonValue]
    replay_of: str | None = None
