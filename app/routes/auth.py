"""Routes d'authentification : inscription, connexion et profil courant."""
import sqlite3

from fastapi import APIRouter, Depends, HTTPException, Request, status

from app.auth_schemas import LoginRequest, RegisterRequest, TokenResponse, UserResponse
from app.dependencies.auth import get_current_user
from app.security import create_access_token, hash_password, verify_password
from app.storage.users import DuplicateEmailError, UserRecord

router = APIRouter(prefix="/auth", tags=["auth"])


def _to_user_response(user: UserRecord) -> UserResponse:
    return UserResponse(id=user.id, email=user.email, created_at=user.created_at)


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(body: RegisterRequest, request: Request) -> UserResponse:
    hashed = hash_password(body.password)
    try:
        user = request.app.state.user_store.create_user(body.email, hashed)
    except DuplicateEmailError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Un compte existe déjà pour cette adresse e-mail",
        ) from exc
    except sqlite3.Error as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Service utilisateurs indisponible",
        ) from exc
    return _to_user_response(user)


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, request: Request) -> TokenResponse:
    try:
        user = request.app.state.user_store.get_by_email(body.email)
    except sqlite3.Error as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Service utilisateurs indisponible",
        ) from exc

    if user is None or not verify_password(body.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Identifiants invalides",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = create_access_token(user.id)
    return TokenResponse(access_token=token, user=_to_user_response(user))


@router.get("/me", response_model=UserResponse)
def me(current_user: UserRecord = Depends(get_current_user)) -> UserResponse:
    return _to_user_response(current_user)
