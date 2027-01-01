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
