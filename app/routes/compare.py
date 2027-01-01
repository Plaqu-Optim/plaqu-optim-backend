"""B7 — Comparaison des visites combinées et séparées."""
import logging

from fastapi import APIRouter, Depends, HTTPException, Request

from app.dependencies.auth import get_current_user
from app.errors import InvalidScenario
from app.comparison_models import ComparisonResponse, ComparisonScenario
from app.services.comparison import compare_scenario
from app.services.run_engine import EngineUnavailable

router = APIRouter(tags=["comparaison"], dependencies=[Depends(get_current_user)])
logger = logging.getLogger(__name__)


@router.post("/compare", response_model=ComparisonResponse, response_model_exclude_none=True)
def compare(body: ComparisonScenario, request: Request) -> ComparisonResponse:
    """Comparer deux modes sur un scénario. Écarts = séparé moins combiné."""
    try:
        return compare_scenario(body, request.app.state.comparison_runner)
    except InvalidScenario:
        raise
    except (EngineUnavailable, NotImplementedError) as exc:
        raise HTTPException(503, "Le moteur de comparaison est indisponible") from exc
    except Exception as exc:
        logger.exception("Échec de la comparaison des modes de visite")
        raise HTTPException(502, "Le moteur n’a pas fourni deux plans valides") from exc
