"""B3 — calcul d'optimisation d'un scénario validé par B2."""
import logging

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import ValidationError

from app.dependencies.auth import get_current_user
from app.errors import InvalidScenario
from app.schemas import OptimizationResult, Scenario
from app.services.run_engine import EngineUnavailable

router = APIRouter(tags=["optimisation"], dependencies=[Depends(get_current_user)])
logger = logging.getLogger(__name__)


@router.post("/optimize", response_model=OptimizationResult, response_model_exclude_unset=True)
def optimize(body: Scenario, request: Request) -> OptimizationResult:
    """Valider le contrat B2, déléguer le calcul au moteur et valider sa sortie."""
    scenario = body.model_dump(mode="json", exclude={"searchParameters"})
    parameters = body.searchParameters.model_dump()
    try:
        execution = request.app.state.run_engine(scenario, parameters, None)
    except InvalidScenario:
        raise
    except (EngineUnavailable, NotImplementedError) as exc:
        raise HTTPException(503, "Le moteur de calcul n'est pas encore disponible") from exc
    except Exception as exc:
        logger.exception("Échec du calcul d'optimisation")
        raise HTTPException(502, "Le calcul d'optimisation a échoué") from exc

    try:
        result = OptimizationResult.model_validate(execution.result)
        # Conserver le défaut V1 tout en omettant shortageDetails pour les
        # moteurs ou réponses historiques qui ne le fournissent pas.
        if "initialGreedy" not in result.model_fields_set:
            result.initialGreedy = None
        return result
    except (AttributeError, TypeError, ValidationError) as exc:
        logger.exception("Résultat du moteur invalide")
        raise HTTPException(502, "Le moteur a renvoyé un résultat invalide") from exc
