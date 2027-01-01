"""Endpoints d'enregistrement et rejeu B8."""
from copy import deepcopy
from datetime import datetime, timezone
import json
import logging
import sqlite3
from uuid import UUID, uuid4
from fastapi import APIRouter, Depends, HTTPException, Request, status
from pydantic import ValidationError
from app.dependencies.auth import get_current_user
from app.errors import InvalidScenario
from app.run_models import RecordedRun, RunRequest
from app.services.run_engine import EngineUnavailable
from app.storage.users import UserRecord

router = APIRouter(prefix="/runs", tags=["runs"])
logger = logging.getLogger(__name__)


def read_run(request: Request, run_id: UUID, user_id: str) -> RecordedRun:
    try:
        run = request.app.state.run_store.get(str(run_id), user_id)
    except (sqlite3.Error, ValidationError) as exc:
        logger.exception("Impossible de lire une exécution")
        raise HTTPException(503, "Historique indisponible") from exc
    if run is None:
        raise HTTPException(404, "Exécution introuvable")
    return run


def execute_and_record(
    request: Request, body: RunRequest, user_id: str, replay_of: str | None = None
) -> RecordedRun:
    try:
        json.dumps(body.model_dump(), allow_nan=False)
    except ValueError as exc:
        raise HTTPException(422, "Les entrées doivent contenir des nombres finis") from exc
    try:
        # Une mutation du moteur ne doit pas modifier le scénario sauvegardé.
        execution = request.app.state.run_engine(deepcopy(body.scenario), deepcopy(body.parameters), body.seed)
    except InvalidScenario:
        raise
    except (EngineUnavailable, NotImplementedError) as exc:
        raise HTTPException(503, "Le moteur de calcul n'est pas encore disponible") from exc
    except Exception as exc:
        logger.exception("Échec du calcul enregistré")
        raise HTTPException(502, "Le calcul a échoué ; aucune exécution n'a été enregistrée") from exc
    try:
        if not execution.engine_version.strip():
            raise ValueError("Version du moteur manquante")
        json.dumps(execution.result, allow_nan=False)
        run = RecordedRun(
            **body.model_dump(), id=str(uuid4()), created_at=datetime.now(timezone.utc),
            engine_version=execution.engine_version, result=execution.result, replay_of=replay_of,
        )
    except (AttributeError, TypeError, ValueError, ValidationError) as exc:
        logger.exception("Résultat du moteur invalide")
        raise HTTPException(502, "Le moteur a renvoyé un résultat non enregistrable") from exc
    try:
        request.app.state.run_store.add(run, user_id)
    except sqlite3.Error as exc:
        logger.exception("Échec d'enregistrement")
        raise HTTPException(503, "Historique indisponible ; résultat non enregistré") from exc
    return run


@router.get("", response_model=list[RecordedRun])
def list_runs(request: Request, current_user: UserRecord = Depends(get_current_user)):
    try:
        return request.app.state.run_store.list_by_user(current_user.id)
    except (sqlite3.Error, ValidationError) as exc:
        logger.exception("Impossible de lister les exécutions")
        raise HTTPException(503, "Historique indisponible") from exc


@router.post("", response_model=RecordedRun, status_code=status.HTTP_201_CREATED)
def create_run(body: RunRequest, request: Request, current_user: UserRecord = Depends(get_current_user)):
    return execute_and_record(request, body, current_user.id)


@router.get("/{run_id}", response_model=RecordedRun)
def get_run(run_id: UUID, request: Request, current_user: UserRecord = Depends(get_current_user)):
    return read_run(request, run_id, current_user.id)


@router.post("/{run_id}/replay", response_model=RecordedRun, status_code=status.HTTP_201_CREATED)
def replay_run(run_id: UUID, request: Request, current_user: UserRecord = Depends(get_current_user)):
    original = read_run(request, run_id, current_user.id)
    body = RunRequest(scenario=original.scenario, parameters=original.parameters, seed=original.seed)
    return execute_and_record(request, body, current_user.id, replay_of=original.id)
