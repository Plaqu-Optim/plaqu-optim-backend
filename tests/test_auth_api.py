from datetime import timedelta
import json
from pathlib import Path

from fastapi.testclient import TestClient
import pytest

from app.main import create_app
from app.security import create_access_token
from app.services.run_engine import EngineExecution

ROOT = Path(__file__).resolve().parents[1]
SCENARIO = json.loads((ROOT / "examples" / "scenario_abc.json").read_text(encoding="utf-8"))
RESULT = json.loads((ROOT / "examples" / "reference_result.json").read_text(encoding="utf-8"))


@pytest.fixture(autouse=True)
def _auth_env(monkeypatch, tmp_path):
    monkeypatch.setenv("PLAQU_OPTIM_JWT_SECRET", "integration-test-secret-at-least-32-bytes!")
    monkeypatch.setenv("PLAQU_OPTIM_USERS_DB", str(tmp_path / "users.sqlite3"))


def _client(tmp_path, runner=None):
    return TestClient(
        create_app(
            database_path=tmp_path / "runs.sqlite3",
            runner=runner,
            users_database_path=tmp_path / "users.sqlite3",
        )
    )


def test_register_success_and_duplicate_409(tmp_path):
    with _client(tmp_path) as client:
        res = client.post("/auth/register", json={"email": "  Nurse@Hospital.FR ", "password": "Password123!"})
        assert res.status_code == 201
        body = res.json()
        assert body["email"] == "nurse@hospital.fr"
        assert "id" in body and "created_at" in body
        assert "hashed_password" not in body
        assert "password" not in body

        dup = client.post("/auth/register", json={"email": "nurse@hospital.fr", "password": "OtherPassword123!"})
        assert dup.status_code == 409


def test_login_success_and_equivalent_401_for_unknown_or_wrong_password(tmp_path):
    with _client(tmp_path) as client:
        client.post("/auth/register", json={"email": "doc@hospital.fr", "password": "ValidPassword1!"})

        ok = client.post("/auth/login", json={"email": "DOC@hospital.fr", "password": "ValidPassword1!"})
        assert ok.status_code == 200
        data = ok.json()
        assert data["token_type"] == "bearer"
        assert data["access_token"]
        assert data["user"]["email"] == "doc@hospital.fr"
        assert "hashed_password" not in data["user"]

        unknown = client.post("/auth/login", json={"email": "nobody@hospital.fr", "password": "ValidPassword1!"})
        wrong_pw = client.post("/auth/login", json={"email": "doc@hospital.fr", "password": "WrongPassword!"})
        assert unknown.status_code == 401
        assert wrong_pw.status_code == 401
        assert unknown.json() == wrong_pw.json()
        assert unknown.headers.get("www-authenticate") == "Bearer"


def test_auth_me_and_token_error_cases(tmp_path):
    with _client(tmp_path) as client:
        client.post("/auth/register", json={"email": "me@hospital.fr", "password": "ValidPassword1!"})
        token = client.post("/auth/login", json={"email": "me@hospital.fr", "password": "ValidPassword1!"}).json()["access_token"]

        me_ok = client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert me_ok.status_code == 200
        assert me_ok.json()["email"] == "me@hospital.fr"
        assert "hashed_password" not in me_ok.json()

        assert client.get("/auth/me").status_code == 401
        assert client.get("/auth/me", headers={"Authorization": "Bearer invalid.jwt.token"}).status_code == 401

        expired = create_access_token("any-user", expires_delta=timedelta(seconds=-5))
        assert client.get("/auth/me", headers={"Authorization": f"Bearer {expired}"}).status_code == 401

        unknown_user_token = create_access_token("00000000-0000-0000-0000-000000000000")
        assert client.get("/auth/me", headers={"Authorization": f"Bearer {unknown_user_token}"}).status_code == 401


def test_health_is_public_and_protected_endpoints_require_auth(tmp_path):
    runner = lambda *args: EngineExecution(RESULT, "test-v1")
    with _client(tmp_path, runner=runner) as client:
        assert client.get("/health").status_code == 200

        assert client.post("/optimize", json=SCENARIO).status_code == 401
        assert client.post("/compare", json=SCENARIO).status_code == 401
        assert client.post("/runs", json={"scenario": SCENARIO, "parameters": {}}).status_code == 401
        assert client.get("/runs/00000000-0000-0000-0000-000000000000").status_code == 401
        assert client.post("/runs/00000000-0000-0000-0000-000000000000/replay").status_code == 401

        client.post("/auth/register", json={"email": "ops@hospital.fr", "password": "ValidPassword1!"})
        token = client.post("/auth/login", json={"email": "ops@hospital.fr", "password": "ValidPassword1!"}).json()["access_token"]
        headers = {"Authorization": f"Bearer {token}"}

        assert client.post("/optimize", json=SCENARIO, headers=headers).status_code == 200
        run_res = client.post("/runs", json={"scenario": SCENARIO, "parameters": {}}, headers=headers)
        assert run_res.status_code == 201
        run_id = run_res.json()["id"]
        assert client.get("/runs", headers=headers).status_code == 200
        assert [r["id"] for r in client.get("/runs", headers=headers).json()] == [run_id]
        assert client.get(f"/runs/{run_id}", headers=headers).status_code == 200
        assert client.post(f"/runs/{run_id}/replay", headers=headers).status_code == 201
