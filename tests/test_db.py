import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.app import db  # noqa: E402


@pytest.fixture()
def conn(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    c = db.get_db()
    yield c
    c.close()


def _insert_item(conn, title, done=0):
    conn.execute(
        "CREATE TABLE IF NOT EXISTS items ("
        "id INTEGER PRIMARY KEY AUTOINCREMENT, "
        "title TEXT NOT NULL, "
        "done INTEGER NOT NULL DEFAULT 0)"
    )
    cur = conn.execute(
        "INSERT INTO items (title, done) VALUES (?, ?)", (title, done)
    )
    conn.commit()
    return cur.lastrowid


def test_schema_tables_created(conn):
    tables = {
        r[0]
        for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
    }
    assert {
        "categories",
        "events",
        "todos",
        "_migration_log",
        "_migrated_item_ids",
    } <= tables


def test_schema_rerun_idempotent(conn):
    conn2 = db.get_db()
    try:
        tables = {
            r[0]
            for r in conn2.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        assert "events" in tables
    finally:
        conn2.close()


def test_foreign_keys_enabled(conn):
    assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1


def test_fk_violation_rejected(conn):
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO events (title, category_id, start_at, created_at, updated_at) "
            "VALUES ('t', 999, '2026-12-05', '2026-12-05T00:00:00Z', '2026-12-05T00:00:00Z')"
        )


def test_priority_check_rejected(conn):
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO events (title, start_at, priority, created_at, updated_at) "
            "VALUES ('t', '2026-12-05', 'urgent', '2026-12-05T00:00:00Z', '2026-12-05T00:00:00Z')"
        )


def test_bool_check_rejected(conn):
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO todos (title, done, created_at, updated_at) "
            "VALUES ('t', 2, '2026-12-05T00:00:00Z', '2026-12-05T00:00:00Z')"
        )


def test_title_length_check_rejected(conn):
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO todos (title, created_at, updated_at) "
            "VALUES ('', '2026-12-05T00:00:00Z', '2026-12-05T00:00:00Z')"
        )


def test_migration_moves_items_to_todos(conn):
    _insert_item(conn, "a")
    _insert_item(conn, "b", done=1)
    assert db.migrate_items_to_todos(conn) == 2
    rows = conn.execute("SELECT id, title, done FROM todos ORDER BY id").fetchall()
    assert [(r["title"], r["done"]) for r in rows] == [("a", 0), ("b", 1)]
    items = conn.execute("SELECT id, title, done FROM items ORDER BY id").fetchall()
    assert len(items) == 2  # originals preserved


def test_migration_idempotent(conn):
    _insert_item(conn, "a")
    assert db.migrate_items_to_todos(conn) == 1
    assert db.migrate_items_to_todos(conn) == 0
    assert conn.execute("SELECT count(*) FROM todos").fetchone()[0] == 1


def test_migration_preserves_existing_todos(conn):
    conn.execute(
        "INSERT INTO todos (id, title, done, created_at, updated_at) "
        "VALUES (100, 'keep', 1, '2026-01-01T00:00:00Z', '2026-01-01T00:00:00Z')"
    )
    conn.commit()
    _insert_item(conn, "a")
    db.migrate_items_to_todos(conn)
    row = conn.execute("SELECT title, done FROM todos WHERE id = 100").fetchone()
    assert row["title"] == "keep" and row["done"] == 1


def test_migration_id_collision_aborts(conn):
    conn.execute(
        "INSERT INTO todos (id, title, created_at, updated_at) "
        "VALUES (1, 'x', '2026-01-01T00:00:00Z', '2026-01-01T00:00:00Z')"
    )
    conn.commit()
    _insert_item(conn, "a")  # item id 1 collides with todo id 1
    with pytest.raises(sqlite3.IntegrityError):
        db.migrate_items_to_todos(conn)
    assert conn.execute("SELECT count(*) FROM todos").fetchone()[0] == 1
    assert conn.execute("SELECT count(*) FROM _migration_log").fetchone()[0] == 0
    assert conn.execute("SELECT count(*) FROM _migrated_item_ids").fetchone()[0] == 0


def test_migration_no_regeneration_of_deleted_todo(conn):
    _insert_item(conn, "a")
    db.migrate_items_to_todos(conn)
    conn.execute("DELETE FROM todos WHERE id = 1")
    conn.commit()
    assert db.migrate_items_to_todos(conn) == 0
    assert conn.execute("SELECT count(*) FROM todos").fetchone()[0] == 0


def test_migration_missing_items_table(conn):
    assert db.migrate_items_to_todos(conn) == 0
    assert conn.execute("SELECT count(*) FROM _migration_log").fetchone()[0] == 1
    assert db.migrate_items_to_todos(conn) == 0


def test_migration_rollback_on_invalid_title(conn):
    _insert_item(conn, "ok")
    _insert_item(conn, "")  # violates todos title CHECK
    with pytest.raises(sqlite3.IntegrityError):
        db.migrate_items_to_todos(conn)
    assert conn.execute("SELECT count(*) FROM todos").fetchone()[0] == 0
    assert conn.execute("SELECT count(*) FROM _migration_log").fetchone()[0] == 0
    assert conn.execute("SELECT count(*) FROM _migrated_item_ids").fetchone()[0] == 0


def test_migration_refuses_open_transaction(conn):
    conn.execute("BEGIN")
    try:
        with pytest.raises(sqlite3.OperationalError):
            db.migrate_items_to_todos(conn)
    finally:
        conn.execute("ROLLBACK")
    assert conn.execute("SELECT count(*) FROM todos").fetchone()[0] == 0
    assert conn.execute("SELECT count(*) FROM _migration_log").fetchone()[0] == 0


def test_migration_concurrent_second_writer_blocked(tmp_path, monkeypatch):
    monkeypatch.setattr(db, "DB_PATH", str(tmp_path / "test.db"))
    c1 = db.get_db()
    c2 = db.get_db()
    try:
        _insert_item(c1, "a")
        c1.execute("BEGIN IMMEDIATE")
        with pytest.raises(sqlite3.OperationalError):
            db.migrate_items_to_todos(c2)
        c1.execute("ROLLBACK")
        assert db.migrate_items_to_todos(c2) == 1
        assert c2.execute("SELECT count(*) FROM todos").fetchone()[0] == 1
    finally:
        c1.close()
        c2.close()
