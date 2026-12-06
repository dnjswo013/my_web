"""14-05-F-03: backend integration tests.

Exercises the real ``backend.app.items`` application (no independent router
registration) with both the legacy DB module (``backend.app.db``) and
``backend.app.items`` pointed at the same temporary SQLite file.

Covers:
- real router wiring for the four new APIs
- Category / Todo / Event / Dashboard data linkage
- Todo / Event preservation after category deletion (ON DELETE SET NULL)
- 400 validation_error, 404 not_found, 409 conflict,
  405 method_not_allowed (+ Allow header), unknown subpath 404
- 500 internal_error for HTTPException and unhandled exceptions
  (sensitive detail must not leak)
- legacy /api/items CRUD and 422 error format preservation
- migration inactive state (items are not migrated to todos)
"""

import sqlite3
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from backend.app import categories as categories_module  # noqa: E402
from backend.app import db as db_module  # noqa: E402
from backend.app import items as items_module  # noqa: E402
from backend.app import todos as todos_module  # noqa: E402
from backend.app.items import app  # noqa: E402

TOKYO = ZoneInfo("Asia/Tokyo")


@pytest.fixture()
def db_file(tmp_path, monkeypatch):
    """Point both the legacy DB module and items.py at one temp SQLite file."""
    f = tmp_path / "test_items.db"
    monkeypatch.setenv("ITEM_DB", str(f))
    monkeypatch.setattr(items_module, "DB_PATH", str(f))
    monkeypatch.setattr(db_module, "DB_PATH", str(f))
    return f


@pytest.fixture()
def client(db_file):
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


def _create_category(client, name):
    r = client.post("/api/categories", json={"name": name})
    assert r.status_code == 201, r.text
    return r.json()


def _create_todo(client, title, category_id=None, **kw):
    body = {"title": title}
    if category_id is not None:
        body["category_id"] = category_id
    body.update(kw)
    r = client.post("/api/todos", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def _create_event(client, title, category_id=None, **kw):
    body = {
        "title": title,
        "all_day": True,
        "start_at": datetime.now(TOKYO).date().isoformat(),
    }
    if category_id is not None:
        body["category_id"] = category_id
    body.update(kw)
    r = client.post("/api/events", json=body)
    assert r.status_code == 201, r.text
    return r.json()


class TestRouterWiring:
    def test_new_api_routes_respond(self, client):
        assert client.get("/api/categories").status_code == 200
        assert client.get("/api/todos").status_code == 200
        assert client.get("/api/events").status_code == 200
        r = client.get("/api/dashboard")
        assert r.status_code == 200
        body = r.json()
        assert set(body) == {"date", "today_events", "pending_todos", "priority_counts"}
        assert set(body["priority_counts"]) == {"high", "medium", "low"}


class TestDataLinkage:
    def test_category_todo_event_dashboard(self, client):
        today = datetime.now(TOKYO).date().isoformat()
        cat = _create_category(client, "Work")
        todo = _create_todo(client, "Write report", category_id=cat["id"], priority="high")
        event = _create_event(client, "Standup", category_id=cat["id"])

        cats = client.get("/api/categories").json()
        assert any(c["id"] == cat["id"] for c in cats)

        todos = client.get("/api/todos", params={"category_id": cat["id"]}).json()
        assert [t["id"] for t in todos] == [todo["id"]]

        events = client.get("/api/events", params={"category_id": cat["id"]}).json()
        assert [e["id"] for e in events] == [event["id"]]

        dash = client.get("/api/dashboard").json()
        assert dash["date"] == today
        assert [t["id"] for t in dash["pending_todos"]] == [todo["id"]]
        assert [e["id"] for e in dash["today_events"]] == [event["id"]]
        assert dash["priority_counts"] == {"high": 1, "medium": 0, "low": 0}

        r = client.patch(f"/api/todos/{todo['id']}", json={"done": True})
        assert r.status_code == 200
        dash = client.get("/api/dashboard").json()
        assert dash["pending_todos"] == []
        assert dash["priority_counts"] == {"high": 0, "medium": 0, "low": 0}


class TestCategoryDeletePreservation:
    def test_delete_category_preserves_todo_and_event(self, client):
        cat = _create_category(client, "Temp")
        todo = _create_todo(client, "Keep me", category_id=cat["id"])
        event = _create_event(client, "Keep me too", category_id=cat["id"])

        r = client.delete(f"/api/categories/{cat['id']}")
        assert r.status_code == 204

        assert client.get("/api/categories").json() == []
        assert client.delete(f"/api/categories/{cat['id']}").status_code == 404

        todos = client.get("/api/todos").json()
        assert len(todos) == 1
        assert todos[0]["id"] == todo["id"]
        assert todos[0]["category_id"] is None

        events = client.get("/api/events").json()
        assert len(events) == 1
        assert events[0]["id"] == event["id"]
        assert events[0]["category_id"] is None


class TestValidationError400:
    def test_category_empty_name(self, client):
        r = client.post("/api/categories", json={"name": "   "})
        assert r.status_code == 400
        assert r.json() == {
            "error": {"code": "validation_error", "message": "validation error"}
        }

    def test_todo_invalid_priority(self, client):
        r = client.post("/api/todos", json={"title": "x", "priority": "urgent"})
        assert r.status_code == 400
        assert r.json()["error"]["code"] == "validation_error"

    def test_event_timed_requires_end_at(self, client):
        r = client.post(
            "/api/events",
            json={"title": "x", "all_day": False, "start_at": "2026-12-06T10:00:00"},
        )
        assert r.status_code == 400
        assert r.json()["error"]["code"] == "validation_error"

    def test_todo_query_invalid_due_bound(self, client):
        r = client.get("/api/todos", params={"due_at_from": "not-a-date"})
        assert r.status_code == 400
        assert r.json()["error"]["code"] == "validation_error"

    def test_todo_query_from_after_to(self, client):
        r = client.get(
            "/api/todos",
            params={"due_at_from": "2026-12-06", "due_at_to": "2026-12-05"},
        )
        assert r.status_code == 400
        assert r.json()["error"]["code"] == "validation_error"


class TestNotFound404:
    def test_category_patch_missing(self, client):
        r = client.patch("/api/categories/9999", json={"name": "x"})
        assert r.status_code == 404
        assert r.json() == {"error": {"code": "not_found", "message": "category not found"}}

    def test_todo_delete_missing(self, client):
        r = client.delete("/api/todos/9999")
        assert r.status_code == 404
        assert r.json()["error"]["code"] == "not_found"

    def test_event_patch_missing(self, client):
        r = client.patch("/api/events/9999", json={"title": "x"})
        assert r.status_code == 404
        assert r.json()["error"]["code"] == "not_found"

    def test_todo_create_with_missing_category(self, client):
        r = client.post("/api/todos", json={"title": "x", "category_id": 9999})
        assert r.status_code == 404
        assert r.json()["error"]["code"] == "not_found"

    def test_event_create_with_missing_category(self, client):
        r = client.post(
            "/api/events",
            json={
                "title": "x",
                "all_day": True,
                "start_at": "2026-12-06",
                "category_id": 9999,
            },
        )
        assert r.status_code == 404
        assert r.json()["error"]["code"] == "not_found"

    def test_todo_list_with_missing_category(self, client):
        r = client.get("/api/todos", params={"category_id": 9999})
        assert r.status_code == 404
        assert r.json()["error"]["code"] == "not_found"


class TestConflict409:
    def test_duplicate_category_create(self, client):
        _create_category(client, "Work")
        r = client.post("/api/categories", json={"name": "Work"})
        assert r.status_code == 409
        assert r.json() == {
            "error": {"code": "conflict", "message": "category name already exists"}
        }

    def test_duplicate_category_patch(self, client):
        a = _create_category(client, "A")
        _create_category(client, "B")
        r = client.patch(f"/api/categories/{a['id']}", json={"name": "B"})
        assert r.status_code == 409
        assert r.json()["error"]["code"] == "conflict"


class TestMethodNotAllowed405:
    def test_put_categories(self, client):
        r = client.put("/api/categories", json={"name": "x"})
        assert r.status_code == 405
        assert r.json()["error"]["code"] == "method_not_allowed"
        allow = r.headers.get("allow")
        assert allow is not None
        methods = [m.strip().upper() for m in allow.split(",") if m.strip()]
        assert len(methods) >= 1
        assert "PUT" not in methods

    def test_delete_dashboard(self, client):
        r = client.delete("/api/dashboard")
        assert r.status_code == 405
        assert r.json()["error"]["code"] == "method_not_allowed"
        assert "GET" in r.headers["allow"]

    def test_post_todo_detail(self, client):
        r = client.post("/api/todos/1", json={"title": "x"})
        assert r.status_code == 405
        assert r.json()["error"]["code"] == "method_not_allowed"
        assert "PATCH" in r.headers["allow"]


class TestUnknownSubpath404:
    def test_category_subpath(self, client):
        r = client.get("/api/categories/1/extra")
        assert r.status_code == 404
        assert r.json()["error"]["code"] == "not_found"

    def test_todo_subpath(self, client):
        r = client.get("/api/todos/1/2")
        assert r.status_code == 404
        assert r.json()["error"]["code"] == "not_found"

    def test_event_subpath(self, client):
        r = client.get("/api/events/1/notes")
        assert r.status_code == 404
        assert r.json()["error"]["code"] == "not_found"

    def test_dashboard_subpath(self, client):
        r = client.get("/api/dashboard/extra")
        assert r.status_code == 404
        assert r.json()["error"]["code"] == "not_found"


class TestInternalError500:
    def test_new_api_http_exception_500(self, client, monkeypatch):
        def boom():
            raise HTTPException(status_code=500, detail="secret internal detail")

        monkeypatch.setattr(categories_module, "get_db", boom)
        r = client.get("/api/categories")
        assert r.status_code == 500
        assert r.json() == {
            "error": {"code": "internal_error", "message": "internal server error"}
        }
        assert "secret" not in r.text

    def test_new_api_unhandled_exception(self, client, monkeypatch):
        def boom():
            raise RuntimeError("secret traceback info")

        monkeypatch.setattr(todos_module, "get_db", boom)
        r = client.get("/api/todos")
        assert r.status_code == 500
        assert r.json() == {
            "error": {"code": "internal_error", "message": "internal server error"}
        }
        assert "secret" not in r.text

    def test_old_api_http_exception_500(self, client, monkeypatch):
        def boom():
            raise HTTPException(status_code=500, detail="legacy detail")

        monkeypatch.setattr(items_module, "get_db", boom)
        r = client.get("/api/items")
        assert r.status_code == 500
        assert r.json() == {"detail": "legacy detail"}

    def test_old_api_unhandled_exception(self, client, monkeypatch):
        def boom():
            raise RuntimeError("legacy boom")

        monkeypatch.setattr(items_module, "get_db", boom)
        r = client.get("/api/items")
        assert r.status_code == 500
        assert r.text == "Internal Server Error"


class TestLegacyItemsApi:
    def test_crud_roundtrip(self, client):
        r = client.post("/api/items", json={"title": "legacy item"})
        assert r.status_code == 201
        item = r.json()
        assert item["title"] == "legacy item"
        assert item["done"] is False
        item_id = item["id"]

        items = client.get("/api/items").json()
        assert [i["id"] for i in items] == [item_id]

        r = client.patch(f"/api/items/{item_id}", json={"done": True, "title": "updated"})
        assert r.status_code == 200
        assert r.json() == {"id": item_id, "title": "updated", "done": True}

        r = client.delete(f"/api/items/{item_id}")
        assert r.status_code == 204
        assert client.get("/api/items").json() == []

    def test_delete_missing_404_default_format(self, client):
        r = client.delete("/api/items/9999")
        assert r.status_code == 404
        assert r.json() == {"detail": "item not found"}

    def test_validation_422_default_format(self, client):
        r = client.post("/api/items", json={"title": ""})
        assert r.status_code == 422
        body = r.json()
        assert "detail" in body
        assert isinstance(body["detail"], list)
        assert body["detail"][0]["loc"] == ["body", "title"]
        assert body["detail"][0]["type"]


class TestMigrationInactive:
    def test_items_not_migrated_on_startup(self, db_file):
        # Insert pre-existing items data before the server starts.
        conn = sqlite3.connect(db_file)
        try:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL,
                    done INTEGER NOT NULL DEFAULT 0
                )
                """
            )
            conn.execute(
                "INSERT INTO items (title, done) VALUES ('pre-existing', 0)"
            )
            conn.commit()
        finally:
            conn.close()

        # Start the server — migration would run here if it were wired.
        with TestClient(app, raise_server_exceptions=False) as c:
            assert c.get("/api/categories").status_code == 200

        # Verify migration did not run.
        conn = sqlite3.connect(db_file)
        try:
            conn.row_factory = sqlite3.Row
            assert conn.execute("SELECT * FROM _migration_log").fetchall() == []
            assert conn.execute("SELECT * FROM todos").fetchall() == []
            rows = conn.execute("SELECT id, title, done FROM items").fetchall()
            assert len(rows) == 1
            assert rows[0]["title"] == "pre-existing"
            assert rows[0]["done"] == 0
        finally:
            conn.close()

    def test_both_modules_share_same_db_file(self, client, db_file):
        client.post("/api/items", json={"title": "shared"})
        client.post("/api/categories", json={"name": "shared-cat"})
        conn = sqlite3.connect(db_file)
        try:
            tables = {
                r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
            }
            assert {
                "items",
                "categories",
                "todos",
                "events",
                "_migration_log",
                "_migrated_item_ids",
            } <= tables
        finally:
            conn.close()
