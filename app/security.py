"""Sécurité applicative : hachage Argon2 et jetons JWT (PyJWT)."""
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from jwt import InvalidTokenError
from pwdlib import PasswordHash
from pwdlib.hashers.argon2 import Argon2Hasher

from app.config import jwt_secret, token_expire_minutes

_password_hasher = PasswordHash((Argon2Hasher(),))
JWT_ALGORITHM = "HS256"


class TokenError(Exception):
    """Jeton JWT manquant, expiré ou invalide."""


def hash_password(plain_password: str) -> str:
    if not isinstance(plain_password, str) or not plain_password:
        raise ValueError("Le mot de passe ne peut pas être vide")
    return _password_hasher.hash(plain_password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    if not plain_password or not hashed_password:
        return False
    try:
        return _password_hasher.verify(plain_password, hashed_password)
    except Exception:
        return False


def create_access_token(
    user_id: str,
    *,
    expires_delta: timedelta | None = None,
    secret: str | None = None,
) -> str:
    if not user_id or not isinstance(user_id, str):
        raise ValueError("user_id requis")
    signing_key = secret if secret is not None else jwt_secret()
    now = datetime.now(timezone.utc)
    expire = now + (expires_delta if expires_delta is not None else timedelta(minutes=token_expire_minutes()))
    payload: dict[str, Any] = {
        "sub": user_id,
        "iat": int(now.timestamp()),
        "exp": int(expire.timestamp()),
    }
    return jwt.encode(payload, signing_key, algorithm=JWT_ALGORITHM)


def decode_access_token(token: str, *, secret: str | None = None) -> dict[str, Any]:
    if not token or not isinstance(token, str):
        raise TokenError("Jeton manquant")
    signing_key = secret if secret is not None else jwt_secret()
    try:
        payload = jwt.decode(
            token,
            signing_key,
            algorithms=[JWT_ALGORITHM],
            options={"require": ["sub", "exp", "iat"]},
        )
    except InvalidTokenError as exc:
        raise TokenError("Jeton invalide ou expiré") from exc
    if not isinstance(payload.get("sub"), str) or not payload["sub"].strip():
        raise TokenError("Sujet du jeton invalide")
    return payload
