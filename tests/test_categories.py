import sqlite3
import sys
import time
from datetime import datetime
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.app import db as db_module
from backend.app.categories import router as categories_router


@pytest.fixture
def client(tmp_path, monkeypatch):
    """Create a test client with a temporary SQLite DB per test."""
    db_file = tmp_path / "test.db"
    monkeypatch.setattr(db_module, "DB_PATH", str(db_file))

    app = FastAPI()
    app.include_router(categories_router)

    with TestClient(app) as c:
        yield c


def _direct_db(tmp_path: Path) -> sqlite3.Connection:
    """Open a direct connection to the test DB (schema must already exist)."""
    conn = sqlite3.connect(str(tmp_path / "test.db"))
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


class TestGetCategories:
    def test_empty_list(self, client):
        resp = client.get("/api/categories")
        assert resp.status_code == 200
        assert resp.json() == []

    def test_populated_list(self, client):
        client.post("/api/categories", json={"name": "Work"})
        client.post("/api/categories", json={"name": "Personal"})
        resp = client.get("/api/categories")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 2
        assert data[0]["name"] == "Work"
        assert data[1]["name"] == "Personal"
        assert data[0]["id"] < data[1]["id"]


class TestPostCategory:
    def test_create_success(self, client):
        resp = client.post("/api/categories", json={"name": "Work"})
        assert resp.status_code == 201
        data = resp.json()
        assert data["name"] == "Work"
        assert "id" in data
        assert "created_at" in data
        assert "updated_at" in data

    def test_duplicate_name(self, client):
        client.post("/api/categories", json={"name": "Work"})
        resp = client.post("/api/categories", json={"name": "Work"})
        assert resp.status_code == 409

    def test_strips_whitespace(self, client):
        resp = client.post("/api/categories", json={"name": "  Work  "})
        assert resp.status_code == 201
        assert resp.json()["name"] == "Work"


class TestPatchCategory:
    def test_update_success(self, client):
        created = client.post("/api/categories", json={"name": "Work"}).json()
        cat_id = created["id"]
        resp = client.patch(f"/api/categories/{cat_id}", json={"name": "Personal"})
        assert resp.status_code == 200
        data = resp.json()
        assert data["name"] == "Personal"
        assert data["id"] == cat_id

    def test_duplicate_name(self, client):
        client.post("/api/categories", json={"name": "Work"})
        client.post("/api/categories", json={"name": "Personal"})
        work_id = client.get("/api/categories").json()[0]["id"]
        resp = client.patch(f"/api/categories/{work_id}", json={"name": "Personal"})
        assert resp.status_code == 409

    def test_not_found(self, client):
        resp = client.patch("/api/categories/9999", json={"name": "New"})
        assert resp.status_code == 404

    def test_empty_body_keeps_name(self, client):
        created = client.post("/api/categories", json={"name": "Work"}).json()
        cat_id = created["id"]
        resp = client.patch(f"/api/categories/{cat_id}", json={})
        assert resp.status_code == 200
        assert resp.json()["name"] == "Work"


class TestDeleteCategory:
    def test_delete_success(self, client):
        created = client.post("/api/categories", json={"name": "Work"}).json()
        cat_id = created["id"]
        resp = client.delete(f"/api/categories/{cat_id}")
        assert resp.status_code == 204
        assert client.get("/api/categories").json() == []

    def test_not_found(self, client):
        resp = client.delete("/api/categories/9999")
        assert resp.status_code == 404


class TestValidation:
    def test_empty_name(self, client):
        resp = client.post("/api/categories", json={"name": ""})
        assert resp.status_code == 422

    def test_whitespace_only_name(self, client):
        resp = client.post("/api/categories", json={"name": "   "})
        assert resp.status_code == 422

    def test_missing_name(self, client):
        resp = client.post("/api/categories", json={})
        assert resp.status_code == 422

    def test_patch_explicit_null_name(self, client):
        created = client.post("/api/categories", json={"name": "Work"}).json()
        cat_id = created["id"]
        resp = client.patch(f"/api/categories/{cat_id}", json={"name": None})
        assert resp.status_code == 422

    def test_patch_empty_name(self, client):
        created = client.post("/api/categories", json={"name": "Work"}).json()
        cat_id = created["id"]
        resp = client.patch(f"/api/categories/{cat_id}", json={"name": ""})
        assert resp.status_code == 422


class TestTimestamps:
    def test_utc_format_on_create(self, client):
        data = client.post("/api/categories", json={"name": "Work"}).json()
        for field in ("created_at", "updated_at"):
            assert data[field].endswith("Z")
            datetime.strptime(data[field], "%Y-%m-%dT%H:%M:%SZ")

    def test_updated_at_changes_on_patch(self, client):
        created = client.post("/api/categories", json={"name": "Work"}).json()
        cat_id = created["id"]
        original_updated = created["updated_at"]
        time.sleep(1.1)
        data = client.patch(f"/api/categories/{cat_id}", json={"name": "Personal"}).json()
        assert data["updated_at"] != original_updated
        assert data["created_at"] == created["created_at"]


class TestCascadeDelete:
    def test_event_and_todo_preserved_with_null_category(self, client, tmp_path):
        created = client.post("/api/categories", json={"name": "Work"}).json()
        cat_id = created["id"]

        conn = _direct_db(tmp_path)
        try:
            ts = "2026-12-05T10:00:00Z"
            conn.execute(
                "INSERT INTO events (title, category_id, priority, notes, start_at, end_at, all_day, created_at, updated_at) "
                "VALUES (?, ?, 'medium', '', '2026-12-05T10:00:00+09:00', '2026-12-05T11:00:00+09:00', 0, ?, ?)",
                ("Test Event", cat_id, ts, ts),
            )
            conn.execute(
                "INSERT INTO todos (title, category_id, priority, due_at, done, created_at, updated_at) "
                "VALUES (?, ?, 'medium', NULL, 0, ?, ?)",
                ("Test Todo", cat_id, ts, ts),
            )
            conn.commit()
        finally:
            conn.close()

        resp = client.delete(f"/api/categories/{cat_id}")
        assert resp.status_code == 204

        conn = _direct_db(tmp_path)
        try:
            event = conn.execute("SELECT * FROM events WHERE title = 'Test Event'").fetchone()
            assert event is not None
            assert event["category_id"] is None

            todo = conn.execute("SELECT * FROM todos WHERE title = 'Test Todo'").fetchone()
            assert todo is not None
            assert todo["category_id"] is None
        finally:
            conn.close()


class TestDataPreservation:
    def test_original_data_preserved_after_duplicate_error(self, client):
        created = client.post("/api/categories", json={"name": "Work"}).json()
        original_id = created["id"]
        original_created = created["created_at"]

        resp = client.post("/api/categories", json={"name": "Work"})
        assert resp.status_code == 409

        data = client.get("/api/categories").json()
        assert len(data) == 1
        assert data[0]["id"] == original_id
        assert data[0]["name"] == "Work"
        assert data[0]["created_at"] == original_created
