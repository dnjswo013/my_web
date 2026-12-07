import os
import sqlite3
from datetime import datetime, timezone

DB_PATH = os.environ.get("ITEM_DB", "items.db")

MIGRATION_NAME = "items_to_todos_v1"

SCHEMA = """
CREATE TABLE IF NOT EXISTS categories (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL CHECK(length(title) BETWEEN 1 AND 200),
    category_id INTEGER REFERENCES categories(id) ON DELETE SET NULL,
    priority TEXT NOT NULL DEFAULT 'medium'
        CHECK(priority IN ('high', 'medium', 'low')),
    notes TEXT NOT NULL DEFAULT '',
    start_at TEXT NOT NULL,
    end_at TEXT,
    all_day INTEGER NOT NULL DEFAULT 0 CHECK(all_day IN (0, 1)),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS todos (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL CHECK(length(title) BETWEEN 1 AND 200),
    category_id INTEGER REFERENCES categories(id) ON DELETE SET NULL,
    priority TEXT NOT NULL DEFAULT 'medium'
        CHECK(priority IN ('high', 'medium', 'low')),
    due_at TEXT,
    done INTEGER NOT NULL DEFAULT 0 CHECK(done IN (0, 1)),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS _migration_log (
    migration_name TEXT PRIMARY KEY,
    completed_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS _migrated_item_ids (
    item_id INTEGER PRIMARY KEY,
    migrated_at TEXT NOT NULL
);
"""


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    conn.commit()
    return conn


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _items_table_exists(conn: sqlite3.Connection) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='items'"
    ).fetchone()
    return row is not None


def migrate_items_to_todos(conn: sqlite3.Connection) -> int:
    """One-shot migration of items rows into todos.

    - Acquires the write lock with BEGIN IMMEDIATE before checking
      completion, so concurrent migrations cannot interleave.
    - Refuses to run if the caller already has an open transaction.
    - Preserves original items rows (no delete).
    - Preserves existing todos rows (no overwrite).
    - Aborts with full rollback on todo ID collision or constraint
      violation (e.g. item title outside todos CHECK range).
    - Skips item ids already recorded in _migrated_item_ids, which
      prevents duplicate migration and regeneration of deleted todos.
    - Safe when the items table does not exist (marks migration done).
    Returns the number of rows migrated in this call.
    """
    if conn.in_transaction:
        raise sqlite3.OperationalError(
            "migrate_items_to_todos: caller already has an open transaction"
        )
    conn.execute("BEGIN IMMEDIATE")
    try:
        done = conn.execute(
            "SELECT 1 FROM _migration_log WHERE migration_name = ?",
            (MIGRATION_NAME,),
        ).fetchone()
        if done is not None:
            conn.execute("COMMIT")
            return 0
        if not _items_table_exists(conn):
            conn.execute(
                "INSERT INTO _migration_log (migration_name, completed_at) "
                "VALUES (?, ?)",
                (MIGRATION_NAME, _now()),
            )
            conn.execute("COMMIT")
            return 0
        migrated = 0
        for item in conn.execute("SELECT id, title, done FROM items ORDER BY id"):
            if conn.execute(
                "SELECT 1 FROM _migrated_item_ids WHERE item_id = ?",
                (item["id"],),
            ).fetchone() is not None:
                continue
            if conn.execute(
                "SELECT 1 FROM todos WHERE id = ?", (item["id"],)
            ).fetchone() is not None:
                raise sqlite3.IntegrityError(
                    f"todo id {item['id']} collides with item id {item['id']}"
                )
            ts = _now()
            conn.execute(
                "INSERT INTO todos (id, title, done, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?)",
                (item["id"], item["title"], item["done"], ts, ts),
            )
            conn.execute(
                "INSERT INTO _migrated_item_ids (item_id, migrated_at) "
                "VALUES (?, ?)",
                (item["id"], ts),
            )
            migrated += 1
        conn.execute(
            "INSERT INTO _migration_log (migration_name, completed_at) "
            "VALUES (?, ?)",
            (MIGRATION_NAME, _now()),
        )
        conn.execute("COMMIT")
        return migrated
    except BaseException:
        conn.execute("ROLLBACK")
        raise
