"""Persistance SQLite des utilisateurs (table dédiée, requêtes paramétrées)."""
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
from uuid import uuid4


class DuplicateEmailError(Exception):
    """Levée lorsqu'un e-mail normalisé existe déjà."""


@dataclass(frozen=True)
class UserRecord:
    id: str
    email: str
    hashed_password: str
    created_at: datetime


def normalize_email(email: str) -> str:
    if not isinstance(email, str):
        raise ValueError("L'adresse e-mail doit être une chaîne")
    normalized = email.strip().lower()
    if not normalized or "@" not in normalized:
        raise ValueError("Adresse e-mail invalide")
    return normalized


class UserStore:
    def __init__(self, path: str | Path):
        self.path = Path(path)

    def initialize(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with closing(sqlite3.connect(self.path)) as db:
            db.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id TEXT PRIMARY KEY,
                    email TEXT UNIQUE NOT NULL,
                    hashed_password TEXT NOT NULL,
                    created_at TEXT NOT NULL
                )
                """
            )
            db.commit()

    def create_user(self, email: str, hashed_password: str) -> UserRecord:
        normalized = normalize_email(email)
        if not hashed_password:
            raise ValueError("Le mot de passe haché ne peut pas être vide")
        record = UserRecord(
            id=str(uuid4()),
            email=normalized,
            hashed_password=hashed_password,
            created_at=datetime.now(timezone.utc),
        )
        try:
            with closing(sqlite3.connect(self.path)) as db:
                db.execute(
                    "INSERT INTO users (id, email, hashed_password, created_at) VALUES (?, ?, ?, ?)",
                    (record.id, record.email, record.hashed_password, record.created_at.isoformat()),
                )
                db.commit()
        except sqlite3.IntegrityError as exc:
            raise DuplicateEmailError("Un compte existe déjà pour cette adresse e-mail") from exc
        return record

    def get_by_email(self, email: str) -> UserRecord | None:
        normalized = normalize_email(email)
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute(
                "SELECT id, email, hashed_password, created_at FROM users WHERE email = ?",
                (normalized,),
            ).fetchone()
        if row is None:
            return None
        return UserRecord(
            id=row[0],
            email=row[1],
            hashed_password=row[2],
            created_at=datetime.fromisoformat(row[3]),
        )

    def get_by_id(self, user_id: str) -> UserRecord | None:
        with closing(sqlite3.connect(self.path)) as db:
            row = db.execute(
                "SELECT id, email, hashed_password, created_at FROM users WHERE id = ?",
                (user_id,),
            ).fetchone()
        if row is None:
            return None
        return UserRecord(
            id=row[0],
            email=row[1],
            hashed_password=row[2],
            created_at=datetime.fromisoformat(row[3]),
        )
