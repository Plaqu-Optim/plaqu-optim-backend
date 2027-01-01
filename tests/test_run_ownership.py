"""Historique privé : chaque exécution n'est visible que par son propriétaire."""
from contextlib import closing
from datetime import datetime, timezone
import sqlite3
from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import create_app
from app.run_models import RecordedRun
from app.security import decode_access_token
from app.services.run_engine import EngineExecution
from app.storage.runs import RunStore
from app.storage.users import UserStore

PAYLOAD = {"scenario": {"date": "2026-12-01", "hospitals": ["A", "B"]}, "parameters": {"iterations": 50}, "seed": 17}
PASSWORD = "ValidPassword1!"


def engine(scenario, parameters, seed):
    return EngineExecution({"cost": 22, "receivedSeed": seed}, "test-engine-v1")


def _recorded(run_id: str, version: str = "legacy-engine") -> RecordedRun:
    return RecordedRun(
        scenario={"date": "2020-01-01"},
        parameters={},
        seed=1,
        id=run_id,
        created_at=datetime(2020, 1, 1, tzinfo=timezone.utc),
        engine_version=version,
        result={"cost": 1},
    )


def _owners(path) -> dict[str, str | None]:
    with closing(sqlite3.connect(path)) as db:
        return {row[0]: row[1] for row in db.execute("SELECT id, user_id FROM runs")}


def test_legacy_runs_stay_stored_but_unowned(tmp_path):
    path = tmp_path / "legacy.sqlite3"
    legacy = _recorded(str(uuid4()))
    with closing(sqlite3.connect(path)) as db:
        db.execute("CREATE TABLE runs (id TEXT PRIMARY KEY, payload TEXT NOT NULL)")
        db.execute("INSERT INTO runs (id, payload) VALUES (?, ?)", (legacy.id, legacy.model_dump_json()))
        db.commit()

    store = RunStore(path)
    store.initialize()
    store.initialize()

    with closing(sqlite3.connect(path)) as db:
        columns = [row[1] for row in db.execute("PRAGMA table_info(runs)")]
        indexes = [row[1] for row in db.execute("PRAGMA index_list(runs)")]
        preserved = db.execute("SELECT payload, user_id FROM runs WHERE id = ?", (legacy.id,)).fetchone()
    assert columns == ["id", "payload", "user_id"]
    assert "idx_runs_user_id_id" in indexes
    assert preserved[1] is None
    assert RecordedRun.model_validate_json(preserved[0]).id == legacy.id
    assert store.get(legacy.id, "any-authenticated-user") is None
    assert store.get(legacy.id, "") is None

    owner = "user-after-migration"
    created = _recorded(str(uuid4()), version="owned-engine")
    store.add(created, owner)
    store.initialize()
    assert store.get(created.id, owner).id == created.id
    assert store.get(created.id, "someone-else") is None
    assert store.get(legacy.id, owner) is None
    owners = _owners(path)
    assert owners[legacy.id] is None
    assert owners[created.id] == owner
    assert len(owners) == 2


def test_fresh_store_requires_an_owner(tmp_path):
    path = tmp_path / "fresh.sqlite3"
    store = RunStore(path)
    store.initialize()
    store.initialize()
    created = _recorded(str(uuid4()), version="fresh-engine")
    store.add(created, "owner-a")
    assert store.get(created.id, "owner-a").engine_version == "fresh-engine"
    assert store.get(created.id, "owner-b") is None
    assert _owners(path) == {created.id: "owner-a"}


def test_two_users_have_private_histories(tmp_path, monkeypatch):
    path = tmp_path / "runs.sqlite3"
    lookups = {"count": 0}
    original_get_by_id = UserStore.get_by_id

    def _counting_get_by_id(self, user_id):
        lookups["count"] += 1
        return original_get_by_id(self, user_id)

    monkeypatch.setattr(UserStore, "get_by_id", _counting_get_by_id)
    application = create_app(path, engine, users_database_path=tmp_path / "users.sqlite3")

    def replay_engine(scenario, parameters, seed):
        return EngineExecution({"cost": 24, "receivedSeed": seed}, "test-engine-v2")

    with TestClient(application) as client:
        headers_a, user_a = _register(client, "alice@hospital.fr")
        headers_b, user_b = _register(client, "bob@hospital.fr")
        assert user_a != user_b
        assert user_a != "test-user-id"
        assert decode_access_token(headers_a["Authorization"].removeprefix("Bearer "))["sub"] == user_a
        assert decode_access_token(headers_b["Authorization"].removeprefix("Bearer "))["sub"] == user_b

        created = client.post("/runs", json=PAYLOAD, headers=headers_a)
        assert created.status_code == 201
        original = created.json()
        assert "user_id" not in original
        assert client.get(f"/runs/{original['id']}", headers=headers_a).json() == original

        application.state.run_engine = replay_engine
        replay = client.post(f"/runs/{original['id']}/replay", headers=headers_a)
        assert replay.status_code == 201
        replay_body = replay.json()
        assert replay_body["id"] != original["id"]
        assert replay_body["replay_of"] == original["id"]
        assert replay_body["engine_version"] == "test-engine-v2"
        assert replay_body["result"]["cost"] == 24
        assert "user_id" not in replay_body
        assert client.get(f"/runs/{original['id']}", headers=headers_a).json() == original
        assert client.get(f"/runs/{replay_body['id']}", headers=headers_a).json() == replay_body

        created_b = client.post("/runs", json=PAYLOAD, headers=headers_b)
        assert created_b.status_code == 201
        owned_by_b = created_b.json()
        assert client.get(f"/runs/{owned_by_b['id']}", headers=headers_b).json() == owned_by_b

        unknown = client.get(f"/runs/{uuid4()}", headers=headers_b)
        foreign = client.get(f"/runs/{original['id']}", headers=headers_b)
        assert foreign.status_code == 404
        assert foreign.json() == unknown.json()
        foreign_replay = client.post(f"/runs/{original['id']}/replay", headers=headers_b)
        unknown_replay = client.post(f"/runs/{uuid4()}/replay", headers=headers_b)
        assert foreign_replay.status_code == 404
        assert foreign_replay.json() == unknown_replay.json()
        assert client.get(f"/runs/{original['id']}", headers=headers_a).json() == original
        assert client.get(f"/runs/{owned_by_b['id']}", headers=headers_a).status_code == 404

        before_b = client.get(f"/runs/{owned_by_b['id']}", headers=headers_b).json()
        replay_b = client.post(f"/runs/{owned_by_b['id']}/replay", headers=headers_b)
        assert replay_b.status_code == 201
        assert replay_b.json()["replay_of"] == owned_by_b["id"]
        assert client.get(f"/runs/{owned_by_b['id']}", headers=headers_b).json() == before_b

        lookups["count"] = 0
        assert client.get(f"/runs/{original['id']}", headers=headers_a).status_code == 200
        assert lookups["count"] == 1

    owners = _owners(path)
    assert owners[original["id"]] == user_a
    assert owners[replay_body["id"]] == user_a
    assert owners[owned_by_b["id"]] == user_b
    assert owners[replay_b.json()["id"]] == user_b
    assert None not in owners.values()


def _register(client: TestClient, email: str) -> tuple[dict[str, str], str]:
    created = client.post("/auth/register", json={"email": email, "password": PASSWORD})
    assert created.status_code == 201
    logged = client.post("/auth/login", json={"email": email, "password": PASSWORD})
    assert logged.status_code == 200
    token = logged.json()["access_token"]
    user_id = logged.json()["user"]["id"]
    assert user_id == created.json()["id"]
    return {"Authorization": f"Bearer {token}"}, user_id
