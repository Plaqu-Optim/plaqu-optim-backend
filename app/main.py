"""Application HTTP ; les règles métier appartiennent au moteur."""
from fastapi import FastAPI
from app.routes.health import router as health_router

app = FastAPI(title="Plaqu'Optim API", version="0.1.0")
app.include_router(health_router)
