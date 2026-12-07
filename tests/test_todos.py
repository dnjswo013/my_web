import sqlite3
import sys
from datetime import datetime
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.app import db as db_module
from backend.app.categories import router as categories_router
from backend.app.todos import router as todos_router


@pytest.fixture
def client(tmp_path, monkeypatch):
    """Create a test client with a temporary SQLite DB per test."""
    db_file = tmp_path / "test.db"
    monkeypatch.setattr(db_module, "DB_PATH", str(db_file))

    app = FastAPI()
    app.include_router(categories_router)
    app.include_router(todos_router)

    with TestClient(app) as c:
        yield c


def _make_category(client, name="Work") -> int:
    resp = client.post("/api/categories", json={"name": name})
    assert resp.status_code == 201
    return resp.json()["id"]


class TestCreateTodo:
    def test_create_success(self, client):
        resp = client.post("/api/todos", json={"title": "Buy milk"})
        assert resp.status_code == 201
        data = resp.json()
        assert data["title"] == "Buy milk"
        assert data["priority"] == "medium"
        assert data["done"] is False
        assert data["category_id"] is None
        assert data["due_at"] is None
        assert "id" in data
        assert "created_at" in data
        assert "updated_at" in data

    def test_create_with_all_fields(self, client):
        cat_id = _make_category(client)
        resp = client.post("/api/todos", json={
            "title": "Meeting",
            "category_id": cat_id,
            "priority": "high",
            "due_at": "2026-12-10T09:00:00+09:00",
            "done": False,
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["title"] == "Meeting"
        assert data["category_id"] == cat_id
        assert data["priority"] == "high"
        assert data["due_at"] is not None
        assert data["done"] is False

    def test_create_invalid_priority(self, client):
        resp = client.post("/api/todos", json={"title": "Test", "priority": "urgent"})
        assert resp.status_code == 422

    def test_create_nonexistent_category(self, client):
        resp = client.post("/api/todos", json={"title": "Test", "category_id": 9999})
        assert resp.status_code == 404

    def test_create_empty_title(self, client):
        resp = client.post("/api/todos", json={"title": ""})
        assert resp.status_code == 422

    def test_create_whitespace_title(self, client):
        resp = client.post("/api/todos", json={"title": "   "})
        assert resp.status_code == 422

    def test_create_title_too_long(self, client):
        resp = client.post("/api/todos", json={"title": "x" * 201})
        assert resp.status_code == 422

    def test_create_strips_whitespace_title(self, client):
        resp = client.post("/api/todos", json={"title": "  Buy milk  "})
        assert resp.status_code == 201
        assert resp.json()["title"] == "Buy milk"

    def test_create_naive_due_at_normalized_to_tokyo(self, client):
        resp = client.post("/api/todos", json={
            "title": "Test",
            "due_at": "2026-12-10T09:00:00",
        })
        assert resp.status_code == 201
        assert resp.json()["due_at"] == "2026-12-10T09:00:00+09:00"

    def test_create_utc_due_at_converted_to_tokyo(self, client):
        resp = client.post("/api/todos", json={
            "title": "Test",
            "due_at": "2026-12-10T00:00:00Z",
        })
        assert resp.status_code == 201
        assert resp.json()["due_at"] == "2026-12-10T09:00:00+09:00"


class TestListTodos:
    def test_empty_list(self, client):
        resp = client.get("/api/todos")
        assert resp.status_code == 200
        assert resp.json() == []

    def test_list_populated(self, client):
        client.post("/api/todos", json={"title": "A"})
        client.post("/api/todos", json={"title": "B"})
        resp = client.get("/api/todos")
        assert resp.status_code == 200
        assert len(resp.json()) == 2

    def test_filter_by_priority(self, client):
        client.post("/api/todos", json={"title": "High", "priority": "high"})
        client.post("/api/todos", json={"title": "Low", "priority": "low"})
        resp = client.get("/api/todos", params={"priority": "high"})
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 1
        assert data[0]["title"] == "High"

    def test_filter_by_done(self, client):
        client.post("/api/todos", json={"title": "Done", "done": True})
        client.post("/api/todos", json={"title": "Open", "done": False})
        resp = client.get("/api/todos", params={"done": "1"})
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 1
        assert data[0]["title"] == "Done"

    def test_filter_by_done_all(self, client):
        client.post("/api/todos", json={"title": "Done", "done": True})
        client.post("/api/todos", json={"title": "Open", "done": False})
        resp = client.get("/api/todos", params={"done": "all"})
        assert resp.status_code == 200
        assert len(resp.json()) == 2

    def test_filter_by_category(self, client):
        cat1 = _make_category(client, "Work")
        cat2 = _make_category(client, "Personal")
        client.post("/api/todos", json={"title": "W", "category_id": cat1})
        client.post("/api/todos", json={"title": "P", "category_id": cat2})
        resp = client.get("/api/todos", params={"category_id": cat1})
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 1
        assert data[0]["title"] == "W"

    def test_filter_by_nonexistent_category(self, client):
        resp = client.get("/api/todos", params={"category_id": 9999})
        assert resp.status_code == 404

    def test_search_q(self, client):
        client.post("/api/todos", json={"title": "Buy milk"})
        client.post("/api/todos", json={"title": "Write report"})
        resp = client.get("/api/todos", params={"q": "milk"})
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 1
        assert data[0]["title"] == "Buy milk"

    def test_search_q_no_match(self, client):
        client.post("/api/todos", json={"title": "Buy milk"})
        resp = client.get("/api/todos", params={"q": "nonexistent"})
        assert resp.status_code == 200
        assert resp.json() == []

    def test_filter_due_at_range(self, client):
        client.post("/api/todos", json={"title": "Early", "due_at": "2026-12-01T10:00:00+09:00"})
        client.post("/api/todos", json={"title": "Mid", "due_at": "2026-12-10T10:00:00+09:00"})
        client.post("/api/todos", json={"title": "Late", "due_at": "2026-12-20T10:00:00+09:00"})
        resp = client.get("/api/todos", params={
            "due_at_from": "2026-12-05",
            "due_at_to": "2026-12-15",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 1
        assert data[0]["title"] == "Mid"

    def test_filter_due_at_inverted_range(self, client):
        resp = client.get("/api/todos", params={
            "due_at_from": "2026-12-20",
            "due_at_to": "2026-12-01",
        })
        assert resp.status_code == 400

    def test_filter_due_at_invalid_format(self, client):
        resp = client.get("/api/todos", params={"due_at_from": "not-a-date"})
        assert resp.status_code == 400

    def test_combined_filters(self, client):
        cat_id = _make_category(client)
        client.post("/api/todos", json={"title": "A", "priority": "high", "category_id": cat_id, "done": False})
        client.post("/api/todos", json={"title": "B", "priority": "low", "category_id": cat_id, "done": True})
        client.post("/api/todos", json={"title": "C", "priority": "high", "done": False})
        resp = client.get("/api/todos", params={"priority": "high", "done": "0", "category_id": cat_id})
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) == 1
        assert data[0]["title"] == "A"


class TestPatchTodo:
    def test_update_title(self, client):
        created = client.post("/api/todos", json={"title": "Old"}).json()
        resp = client.patch(f"/api/todos/{created['id']}", json={"title": "New"})
        assert resp.status_code == 200
        assert resp.json()["title"] == "New"

    def test_update_priority(self, client):
        created = client.post("/api/todos", json={"title": "Test"}).json()
        resp = client.patch(f"/api/todos/{created['id']}", json={"priority": "high"})
        assert resp.status_code == 200
        assert resp.json()["priority"] == "high"

    def test_update_done(self, client):
        created = client.post("/api/todos", json={"title": "Test", "done": False}).json()
        resp = client.patch(f"/api/todos/{created['id']}", json={"done": True})
        assert resp.status_code == 200
        assert resp.json()["done"] is True

    def test_update_category(self, client):
        cat_id = _make_category(client)
        created = client.post("/api/todos", json={"title": "Test"}).json()
        resp = client.patch(f"/api/todos/{created['id']}", json={"category_id": cat_id})
        assert resp.status_code == 200
        assert resp.json()["category_id"] == cat_id

    def test_update_to_nonexistent_category(self, client):
        created = client.post("/api/todos", json={"title": "Test"}).json()
        resp = client.patch(f"/api/todos/{created['id']}", json={"category_id": 9999})
        assert resp.status_code == 404

    def test_clear_category(self, client):
        cat_id = _make_category(client)
        created = client.post("/api/todos", json={"title": "Test", "category_id": cat_id}).json()
        resp = client.patch(f"/api/todos/{created['id']}", json={"category_id": None})
        assert resp.status_code == 200
        assert resp.json()["category_id"] is None

    def test_update_due_at(self, client):
        created = client.post("/api/todos", json={"title": "Test"}).json()
        resp = client.patch(f"/api/todos/{created['id']}", json={"due_at": "2026-12-15T14:00:00+09:00"})
        assert resp.status_code == 200
        assert resp.json()["due_at"] == "2026-12-15T14:00:00+09:00"

    def test_clear_due_at(self, client):
        created = client.post("/api/todos", json={"title": "Test", "due_at": "2026-12-15T14:00:00+09:00"}).json()
        resp = client.patch(f"/api/todos/{created['id']}", json={"due_at": None})
        assert resp.status_code == 200
        assert resp.json()["due_at"] is None

    def test_not_found(self, client):
        resp = client.patch("/api/todos/9999", json={"title": "New"})
        assert resp.status_code == 404

    def test_invalid_priority(self, client):
        created = client.post("/api/todos", json={"title": "Test"}).json()
        resp = client.patch(f"/api/todos/{created['id']}", json={"priority": "urgent"})
        assert resp.status_code == 422

    def test_empty_body_no_change(self, client):
        created = client.post("/api/todos", json={"title": "Test"}).json()
        resp = client.patch(f"/api/todos/{created['id']}", json={})
        assert resp.status_code == 200
        assert resp.json()["title"] == "Test"

    def test_explicit_null_title_rejected(self, client):
        created = client.post("/api/todos", json={"title": "Test"}).json()
        resp = client.patch(f"/api/todos/{created['id']}", json={"title": None})
        assert resp.status_code == 422

    def test_explicit_null_priority_rejected(self, client):
        created = client.post("/api/todos", json={"title": "Test"}).json()
        resp = client.patch(f"/api/todos/{created['id']}", json={"priority": None})
        assert resp.status_code == 422

    def test_explicit_null_done_rejected(self, client):
        created = client.post("/api/todos", json={"title": "Test"}).json()
        resp = client.patch(f"/api/todos/{created['id']}", json={"done": None})
        assert resp.status_code == 422


class TestDeleteTodo:
    def test_delete_success(self, client):
        created = client.post("/api/todos", json={"title": "Test"}).json()
        resp = client.delete(f"/api/todos/{created['id']}")
        assert resp.status_code == 204
        assert client.get("/api/todos").json() == []

    def test_delete_not_found(self, client):
        resp = client.delete("/api/todos/9999")
        assert resp.status_code == 404


class TestTimestamps:
    def test_utc_format_on_create(self, client):
        data = client.post("/api/todos", json={"title": "Test"}).json()
        for field in ("created_at", "updated_at"):
            assert data[field].endswith("Z")
            datetime.strptime(data[field], "%Y-%m-%dT%H:%M:%SZ")
