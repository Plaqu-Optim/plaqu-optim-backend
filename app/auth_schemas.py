"""Schémas Pydantic pour l'authentification (sans jamais exposer hashed_password)."""
from datetime import datetime
import re

from pydantic import BaseModel, ConfigDict, Field, field_validator

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def _normalize_and_validate_email(value: str) -> str:
    if not isinstance(value, str):
        raise ValueError("Adresse e-mail invalide")
    normalized = value.strip().lower()
    if len(normalized) > 254 or not _EMAIL_RE.match(normalized):
        raise ValueError("Adresse e-mail invalide")
    return normalized


class AuthModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class RegisterRequest(AuthModel):
    email: str
    password: str = Field(min_length=8, max_length=128)

    _email = field_validator("email", mode="before")(_normalize_and_validate_email)


class LoginRequest(AuthModel):
    email: str
    password: str = Field(min_length=1, max_length=128)

    _email = field_validator("email", mode="before")(_normalize_and_validate_email)


class UserResponse(BaseModel):
    id: str
    email: str
    created_at: datetime


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse
