"""Application HTTP ; les règles métier appartiennent au moteur."""
from contextlib import asynccontextmanager
import os
from pathlib import Path
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import cors_origins
from app.errors import register_error_handlers
from app.routes.compare import router as compare_router
from app.routes.health import router as health_router
from app.routes.optimize import router as optimize_router
from app.routes.runs import router as runs_router
from app.services.run_engine import Runner, run_engine
from app.storage.runs import RunStore

def create_app(database_path: str | Path | None = None, runner: Runner | None = None) -> FastAPI:
    store = RunStore(database_path if database_path is not None else os.getenv("PLAQU_OPTIM_RUNS_DB", "data/runs.sqlite3"))

    @asynccontextmanager
    async def lifespan(application: FastAPI):
        store.initialize()
        yield

    application = FastAPI(title="Plaqu'Optim API", version="0.1.0", lifespan=lifespan)
    origins = cors_origins()
    application.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
        allow_credentials=False,
    )
    register_error_handlers(application, origins)
    application.state.run_store = store
    application.state.run_engine = runner if runner is not None else run_engine
    application.state.comparison_runner = runner
    application.include_router(health_router)
    application.include_router(optimize_router)
    application.include_router(compare_router)
    application.include_router(runs_router)
    return application


app = create_app()
