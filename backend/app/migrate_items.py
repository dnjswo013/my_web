"""Operator-run one-shot items->todos migration.

This module is deliberately NOT wired to server startup or to any API
request. It runs only when the operator executes it explicitly after
the separate operational approval (roadmap v0.2, process D).

Usage (from the repository root):

    ITEM_DB=<path-to-items.db> python -m backend.app.migrate_items

Target selection (aborts before any write):
- ITEM_DB is required; an unset or empty value aborts.
- The file must exist and be non-empty, and is opened read-write only
  (file URI with mode=rw), so a missing or mistyped path is never
  created and never silently "migrated" as an empty database.
- The existing items table must have id/title/done columns; any other
  schema aborts before the new schema is applied.

Behavior (reuses backend/app/db.py SCHEMA and migrate_items_to_todos
on the same connection; get_db is never used):
- Single BEGIN IMMEDIATE transaction; completion is recorded in
  _migration_log / _migrated_item_ids, so a second run is a no-op.
- Legacy /api/items writes are serialized against this transaction:
  a write that committed before the migration is included in it, and
  a write that arrives after completion is rejected read-only by the
  gate in items.py, so no successfully acknowledged write is lost.
- On ID collision or constraint violation the whole transaction is
  rolled back, nothing is recorded, and legacy writes stay allowed.
  Exit code is 1; the operator can fix the cause and re-run.
"""
import os
import sqlite3
import sys
from pathlib import Path

from . import db

REQUIRED_ITEM_COLUMNS = ("id", "title", "done")


def _abort(message: str) -> int:
    print(f"migration aborted before any write: {message}")
    return 1


def _open_existing_items_db() -> sqlite3.Connection:
    """Open the existing legacy DB read-write; raise on any bad target."""
    item_db = os.environ.get("ITEM_DB")
    if not item_db or not item_db.strip():
        raise ValueError("ITEM_DB is required (path to the existing items.db)")
    path = Path(item_db).resolve()
    if not path.is_file():
        raise ValueError(f"ITEM_DB does not exist or is not a file: {path}")
    if path.stat().st_size == 0:
        raise ValueError(f"ITEM_DB file is empty: {path}")
    # mode=rw opens an existing file read-write and never creates one.
    conn = sqlite3.connect(path.as_uri() + "?mode=rw", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def _verify_items_schema(conn: sqlite3.Connection) -> None:
    """Verify the legacy items table before any write; raise on mismatch."""
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='items'"
    ).fetchone()
    if row is None:
        raise ValueError("ITEM_DB has no items table (unexpected schema)")
    columns = {r["name"] for r in conn.execute("PRAGMA table_info(items)")}
    missing = [c for c in REQUIRED_ITEM_COLUMNS if c not in columns]
    if missing:
        raise ValueError(
            "items table is missing required column(s): " + ", ".join(missing)
        )


def main() -> int:
    try:
        conn = _open_existing_items_db()
    except (ValueError, OSError, sqlite3.Error) as exc:
        return _abort(str(exc))
    try:
        try:
            _verify_items_schema(conn)
        except (ValueError, sqlite3.Error) as exc:
            return _abort(str(exc))
        # Verified: apply the new schema and migrate on this connection.
        conn.execute("PRAGMA foreign_keys = ON")
        conn.executescript(db.SCHEMA)
        conn.commit()
        migrated = db.migrate_items_to_todos(conn)
    except Exception as exc:
        print(f"migration failed: {exc}", file=sys.stderr)
        return 1
    finally:
        conn.close()
    if migrated:
        print(
            f"migrated {migrated} item(s) to todos; "
            "/api/items is now read-only (use /api/todos)"
        )
    else:
        print("nothing to migrate (already completed or no items)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
