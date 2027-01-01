import hashlib
import sqlite3
from pathlib import Path

from app.main import app
from app.run_models import RecordedRun

print("SCHEMA", sorted(RecordedRun.model_fields))
for route in app.routes:
    path = getattr(route, "path", "")
    name = type(route).__name__
    if "run" not in str(path) and name != "APIRoute":
        continue
    dependant = getattr(route, "dependant", None)
    deps = []
    if dependant is not None:
        for dep in dependant.dependencies:
            call = getattr(dep, "call", None)
            deps.append(getattr(call, "__name__", repr(call)))
    print(repr(path), name, getattr(route, "methods", None), deps)

for name in ("data/runs.sqlite3", "data/users.sqlite3"):
    raw = Path(name).read_bytes()
    print("FILE", name, len(raw), hashlib.sha256(raw).hexdigest()[:16])
    con = sqlite3.connect(name)
    tables = [row[0] for row in con.execute("SELECT name FROM sqlite_master WHERE type='table'")]
    print(" tables", tables)
    for table in tables:
        count = con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        print(" ", table, "count", count)
        if table == "runs":
            print("  cols", [row[1] for row in con.execute("PRAGMA table_info(runs)")])
