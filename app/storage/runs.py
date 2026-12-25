"""Historique SQLite append-only : le rejeu conserve l'original."""
from contextlib import closing
from pathlib import Path
import sqlite3
from app.run_models import RecordedRun


class RunStore:
    def __init__(self, path: str | Path):
        self.path = Path(path)

    def initialize(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("CREATE TABLE IF NOT EXISTS runs (id TEXT PRIMARY KEY, payload TEXT NOT NULL)")
            db.commit()

    def add(self, run: RecordedRun) -> None:
        with closing(sqlite3.connect(self.path)) as db:
            db.execute("INSERT INTO runs (id, payload) VALUES (?, ?)", (run.id, run.model_dump_json()))
            db.commit()

    def get(self, run_id: str) -> RecordedRun | None:
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute("SELECT payload FROM runs WHERE id = ?", (run_id,)).fetchone()
        return RecordedRun.model_validate_json(row[0]) if row else None
