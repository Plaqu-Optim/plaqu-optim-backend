"""Configuration B5 des origines HTTP autorisées."""
import os
from urllib.parse import urlsplit


DEFAULT_CORS_ORIGINS = ("http://localhost:5173", "http://127.0.0.1:5173")


def cors_origins() -> list[str]:
    """Lire la liste à la création de l'application (vide = aucune origine)."""
    configured = os.getenv("PLAQU_OPTIM_CORS_ORIGINS")
    if configured is None:
        return list(DEFAULT_CORS_ORIGINS)

    origins = []
    for item in configured.split(","):
        origin = item.strip().rstrip("/")
        if not origin:
            continue
        try:
            parsed = urlsplit(origin)
            # Accéder au port vérifie aussi qu'il est numérique et valide.
            parsed.port
            valid = (
                parsed.scheme in ("http", "https") and bool(parsed.hostname)
                and parsed.username is None and parsed.password is None
                and not parsed.path and not parsed.query and not parsed.fragment
                and not any(c.isspace() for c in origin) and "*" not in origin
            )
        except ValueError:
            valid = False
        if not valid:
            raise ValueError("PLAQU_OPTIM_CORS_ORIGINS doit contenir des origines HTTP(S) explicites")
        if origin not in origins:
            origins.append(origin)
    return origins


def users_db_path() -> str:
    """Chemin SQLite dédié aux utilisateurs (indépendant de runs.sqlite3)."""
    return os.getenv("PLAQU_OPTIM_USERS_DB", "data/users.sqlite3")


def jwt_secret() -> str:
    """Lire le secret de signature JWT depuis l'environnement (aucun secret codé en dur)."""
    secret = os.getenv("PLAQU_OPTIM_JWT_SECRET", "").strip()
    if len(secret.encode("utf-8")) < 32:
        raise RuntimeError(
            "PLAQU_OPTIM_JWT_SECRET doit être configuré (au moins 32 octets)."
        )
    return secret


def token_expire_minutes() -> int:
    """Durée de validité des jetons d'accès en minutes."""
    raw = os.getenv("PLAQU_OPTIM_TOKEN_EXPIRE_MINUTES", "60")
    try:
        minutes = int(raw)
    except ValueError as exc:
        raise ValueError("PLAQU_OPTIM_TOKEN_EXPIRE_MINUTES doit être un entier positif") from exc
    if minutes <= 0:
        raise ValueError("PLAQU_OPTIM_TOKEN_EXPIRE_MINUTES doit être strictement positif")
    return minutes
