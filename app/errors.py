"""B5 : réponses JSON cohérentes, sans données brutes ni exceptions internes."""
import logging
from http import HTTPStatus

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException


logger = logging.getLogger(__name__)
ERROR_CODES = {
    400: "BAD_REQUEST",
    404: "NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
    422: "INVALID_INPUT",
    500: "INTERNAL_ERROR",
    502: "ENGINE_FAILURE",
    503: "SERVICE_UNAVAILABLE",
}


def validation_details(errors: list[dict]) -> list[dict]:
    # Pydantic peut inclure le corps reçu, des NaN et des exceptions dans ctx.
    # Seuls les champs exploitables par l'interface sont retournés.
    return [
        {"loc": list(error.get("loc", ())), "msg": error["msg"], "type": error["type"]}
        for error in errors
    ]


class InvalidScenario(Exception):
    """Entrée rejetée par le contrat B2, avant tout calcul du moteur."""

    def __init__(self, errors: list[dict]):
        super().__init__("Scénario invalide")
        self.errors = errors


def error_response(status: int, detail: str | list[dict], *, headers=None) -> JSONResponse:
    return JSONResponse(
        status_code=status,
        content={"code": ERROR_CODES.get(status, "HTTP_ERROR"), "detail": detail},
        headers=headers,
    )


def register_error_handlers(app: FastAPI, allowed_origins: list[str]) -> None:
    @app.exception_handler(RequestValidationError)
    async def request_validation_error(request: Request, exc: RequestValidationError):
        return error_response(422, validation_details(exc.errors()))

    @app.exception_handler(InvalidScenario)
    async def scenario_validation_error(request: Request, exc: InvalidScenario):
        return error_response(422, validation_details(exc.errors))

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException):
        detail = exc.detail
        # Les routes publient leurs messages métier, et non les exceptions du moteur.
        if not isinstance(detail, str):
            try:
                detail = HTTPStatus(exc.status_code).phrase
            except ValueError:
                detail = "Erreur HTTP"
        return error_response(exc.status_code, detail, headers=exc.headers)

    @app.exception_handler(Exception)
    async def unexpected_error(request: Request, exc: Exception):
        logger.error("Erreur interne non traitée", exc_info=exc)
        # Le ServerErrorMiddleware de Starlette est externe au CORSMiddleware.
        # Appliquer la même liste d'origines aux réponses 500 non interceptées.
        origin = request.headers.get("origin")
        headers = {"Access-Control-Allow-Origin": origin, "Vary": "Origin"} if origin in allowed_origins else None
        return error_response(500, "Une erreur interne est survenue", headers=headers)
