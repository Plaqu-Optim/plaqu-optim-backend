"""Historique SQLite append-only : le rejeu conserve l'original."""
from contextlib import closing
from pathlib import Path
import sqlite3
from app.run_models import RecordedRun


class RunStore:
    def __init__(self, path: str | Path):
        self.path = Path(path)

    def initialize(self) -> None:
        """Crée la table, ou ajoute ``user_id`` sans effacer les exécutions déjà présentes.

        Les lignes antérieures aux comptes utilisateur restent avec ``user_id`` NULL
        et ne sont donc rattachées à personne. L'opération peut être répétée.
        """
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path)) as db:
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS runs (
                    id TEXT PRIMARY KEY,
                    payload TEXT NOT NULL,
                    user_id TEXT
                )
                """
            )
            columns = {row[1] for row in db.execute("PRAGMA table_info(runs)")}
            if "user_id" not in columns:
                db.execute("ALTER TABLE runs ADD COLUMN user_id TEXT")
            db.execute("CREATE INDEX IF NOT EXISTS idx_runs_user_id_id ON runs (user_id, id)")
            db.commit()

    def add(self, run: RecordedRun, user_id: str) -> None:
        if not isinstance(user_id, str) or not user_id.strip():
            raise ValueError("Un propriétaire est requis pour enregistrer une exécution")
        with closing(sqlite3.connect(self.path)) as db:
            db.execute(
                "INSERT INTO runs (id, payload, user_id) VALUES (?, ?, ?)",
                (run.id, run.model_dump_json(), user_id),
            )
            db.commit()

    def get(self, run_id: str, user_id: str) -> RecordedRun | None:
        if not isinstance(user_id, str) or not user_id.strip():
            return None
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute(
                "SELECT payload FROM runs WHERE id = ? AND user_id = ?",
                (run_id, user_id),
            ).fetchone()
        return RecordedRun.model_validate_json(row[0]) if row else None

    def list_by_user(self, user_id: str) -> list[RecordedRun]:
        if not isinstance(user_id, str) or not user_id.strip():
            return []
        with closing(sqlite3.connect(self.path)) as db:
            rows = db.execute(
                "SELECT payload FROM runs WHERE user_id = ? ORDER BY rowid DESC",
                (user_id,),
            ).fetchall()
        return [RecordedRun.model_validate_json(row[0]) for row in rows]
