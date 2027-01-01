from datetime import timedelta
import pytest

from app.config import jwt_secret, token_expire_minutes, users_db_path
from app.security import (
    TokenError,
    create_access_token,
    decode_access_token,
    hash_password,
    verify_password,
)
from app.storage.users import DuplicateEmailError, UserStore


def test_user_store_create_and_lookup_normalizes_email(tmp_path):
    store = UserStore(tmp_path / "users.sqlite3")
    store.initialize()

    hashed = hash_password("SecretPass123!")
    created = store.create_user("  Alice.Martin@Hospital.FR ", hashed)

    assert created.email == "alice.martin@hospital.fr"
    assert created.hashed_password == hashed
    assert created.hashed_password != "SecretPass123!"
    assert store.get_by_email("ALICE.MARTIN@hospital.fr") == created
    assert store.get_by_id(created.id) == created
    assert store.get_by_email("absent@hospital.fr") is None


def test_user_store_rejects_duplicate_normalized_email(tmp_path):
    store = UserStore(tmp_path / "users.sqlite3")
    store.initialize()

    store.create_user("user@example.org", hash_password("Pass1!"))
    with pytest.raises(DuplicateEmailError):
        store.create_user("  USER@Example.org ", hash_password("Pass2!"))


def test_argon2_password_hashing_and_verification():
    hashed = hash_password("MyStrongPassword!99")
    assert hashed.startswith("$argon2")
    assert verify_password("MyStrongPassword!99", hashed) is True
    assert verify_password("WrongPassword", hashed) is False
    assert verify_password("", hashed) is False
    assert verify_password("MyStrongPassword!99", "not-a-valid-argon2-hash") is False


def test_jwt_create_and_decode_with_env_secret(monkeypatch):
    monkeypatch.setenv("PLAQU_OPTIM_JWT_SECRET", "test-secret-key-at-least-32-chars-long")
    monkeypatch.setenv("PLAQU_OPTIM_TOKEN_EXPIRE_MINUTES", "30")

    token = create_access_token("user-123")
    payload = decode_access_token(token)

    assert payload["sub"] == "user-123"
    assert payload["exp"] > payload["iat"]
    assert token_expire_minutes() == 30


def test_jwt_rejects_expired_and_tampered_tokens(monkeypatch):
    monkeypatch.setenv("PLAQU_OPTIM_JWT_SECRET", "test-secret-key-at-least-32-chars-long")

    expired = create_access_token("user-123", expires_delta=timedelta(seconds=-10))
    with pytest.raises(TokenError):
        decode_access_token(expired)

    with pytest.raises(TokenError):
        decode_access_token("not.a.valid.jwt")

    valid = create_access_token("user-123")
    with pytest.raises(TokenError):
        decode_access_token(valid, secret="another-secret-key-32-characters!!")


def test_missing_or_short_jwt_secret_fails_safely(monkeypatch):
    monkeypatch.delenv("PLAQU_OPTIM_JWT_SECRET", raising=False)
    with pytest.raises(RuntimeError, match="PLAQU_OPTIM_JWT_SECRET"):
        jwt_secret()

    monkeypatch.setenv("PLAQU_OPTIM_JWT_SECRET", "too-short-secret")
    with pytest.raises(RuntimeError, match="32 octets"):
        jwt_secret()


def test_users_db_path_reads_env_or_default(monkeypatch):
    monkeypatch.delenv("PLAQU_OPTIM_USERS_DB", raising=False)
    assert users_db_path() == "data/users.sqlite3"
    monkeypatch.setenv("PLAQU_OPTIM_USERS_DB", "custom/users.db")
    assert users_db_path() == "custom/users.db"
