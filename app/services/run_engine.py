"""Runner backend vers le moteur optimizer (B4), également utilisé par B8."""
from dataclasses import dataclass
from importlib.metadata import PackageNotFoundError, version
import os
from typing import Any, Callable
from fastapi.encoders import jsonable_encoder
from pydantic import ValidationError
from app.errors import InvalidScenario
from app.schemas import Scenario


class EngineUnavailable(Exception):
    pass


@dataclass(frozen=True)
class EngineExecution:
    result: dict[str, Any]
    engine_version: str


Runner = Callable[[dict, dict, int | None], EngineExecution]


def run_engine(scenario: dict, parameters: dict, seed: int | None) -> EngineExecution:
    """Ne substitue aucun résultat fictif si B4/O5 sont absents."""
    try:
        import plaqu_optim  # noqa: F401 — vérifie la dépendance moteur avant l'adaptateur.
        from app.services.optimizer_service import optimize_scenario
        installed_version = version("plaqu-optim-optimizer")
    except (ImportError, PackageNotFoundError) as exc:
        raise EngineUnavailable("Moteur non installé") from exc
    # B8 passe le scénario et les paramètres séparément. Valider le contrat B2
    # avec le vrai moteur avant le calcul, sans imposer B2 aux runners injectés.
    try:
        Scenario.model_validate({
            **scenario,
            "searchParameters": {key: value for key, value in parameters.items() if key != "seed"},
        })
    except ValidationError as exc:
        raise InvalidScenario(exc.errors()) from exc
    effective_parameters = dict(parameters)
    if seed is not None:
        effective_parameters["seed"] = seed
    try:
        result = optimize_scenario(scenario, effective_parameters)
    except NotImplementedError as exc:
        raise EngineUnavailable("Moteur ou adaptateur non implémenté") from exc
    encoded = jsonable_encoder(result)
    if not isinstance(encoded, dict):
        raise TypeError("Le moteur doit fournir un résultat structuré")
    # En editable, configurer le commit testé plutôt que la seule version.
    engine_version = os.getenv("PLAQU_OPTIM_ENGINE_VERSION") or installed_version
    return EngineExecution(encoded, engine_version)
