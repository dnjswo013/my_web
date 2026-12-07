import sys
from datetime import date
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.app import db as db_module
from backend.app import dashboard as dashboard_module
from backend.app.categories import router as categories_router
from backend.app.dashboard import router as dashboard_router
from backend.app.events import router as events_router
from backend.app.todos import router as todos_router


@pytest.fixture
def client(tmp_path, monkeypatch):
    """Create a test client with a temporary SQLite DB per test."""
    db_file = tmp_path / "test.db"
    monkeypatch.setattr(db_module, "DB_PATH", str(db_file))

    app = FastAPI()
    app.include_router(categories_router)
    app.include_router(events_router)
    app.include_router(todos_router)
    app.include_router(dashboard_router)

    with TestClient(app) as c:
        yield c


def _make_category(client, name="Work") -> int:
    resp = client.post("/api/categories", json={"name": name})
    assert resp.status_code == 201
    return resp.json()["id"]


def _make_event(client, title, start_at, end_at=None, all_day=False, priority="medium") -> int:
    payload = {"title": title, "start_at": start_at, "all_day": all_day, "priority": priority}
    if not all_day:
        payload["end_at"] = end_at
    resp = client.post("/api/events", json=payload)
    assert resp.status_code == 201
    return resp.json()["id"]


def _make_todo(client, title, priority="medium", due_at=None, done=False) -> int:
    payload = {"title": title, "priority": priority, "done": done}
    if due_at:
        payload["due_at"] = due_at
    resp = client.post("/api/todos", json=payload)
    assert resp.status_code == 201
    return resp.json()["id"]


class TestEmptyDashboard:
    def test_empty_db_returns_200_with_empty_arrays(self, client):
        resp = client.get("/api/dashboard")
        assert resp.status_code == 200
        data = resp.json()
        assert data["today_events"] == []
        assert data["pending_todos"] == []
        assert data["priority_counts"] == {"high": 0, "medium": 0, "low": 0}

    def test_date_field_is_iso_format(self, client):
        resp = client.get("/api/dashboard")
        assert resp.status_code == 200
        d = resp.json()["date"]
        # Validate YYYY-MM-DD format
        date.fromisoformat(d)


class TestDateInjection:
    def test_fixed_date_via_monkeypatch(self, client, monkeypatch):
        """Verify _today() can be monkeypatched for deterministic tests."""
        monkeypatch.setattr(dashboard_module, "_today", lambda: date(2026, 12, 10))

        # Create an event on 2026-12-10
        _make_event(client, "Fixed day event", "2026-12-10", all_day=True)

        resp = client.get("/api/dashboard")
        assert resp.status_code == 200
        data = resp.json()
        assert data["date"] == "2026-12-10"
        assert len(data["today_events"]) == 1
        assert data["today_events"][0]["title"] == "Fixed day event"

    def test_fixed_date_excludes_other_days(self, client, monkeypatch):
        """Events on other days are excluded when date is fixed."""
        monkeypatch.setattr(dashboard_module, "_today", lambda: date(2026, 12, 10))

        _make_event(client, "Other day", "2026-12-11", all_day=True)

        resp = client.get("/api/dashboard")
        assert resp.status_code == 200
        data = resp.json()
        assert data["date"] == "2026-12-10"
        assert data["today_events"] == []


class TestTodayEvents:
    def test_all_day_event_on_today(self, client, monkeypatch):
        monkeypatch.setattr(dashboard_module, "_today", lambda: date(2026, 12, 10))
        _make_event(client, "All day", "2026-12-10", all_day=True)

        resp = client.get("/api/dashboard")
        data = resp.json()
        assert len(data["today_events"]) == 1
        assert data["today_events"][0]["title"] == "All day"

    def test_timed_event_on_today(self, client, monkeypatch):
        monkeypatch.setattr(dashboard_module, "_today", lambda: date(2026, 12, 10))
        _make_event(client, "Timed", "2026-12-10T09:00:00+09:00", end_at="2026-12-10T10:00:00+09:00")

        resp = client.get("/api/dashboard")
        data = resp.json()
        assert len(data["today_events"]) == 1
        assert data["today_events"][0]["title"] == "Timed"

    def test_multiday_event_starting_before_today(self, client, monkeypatch):
        """Multi-day event that started before today and continues into today."""
        monkeypatch.setattr(dashboard_module, "_today", lambda: date(2026, 12, 10))
        _make_event(client, "Spanning", "2026-12-09T09:00:00+09:00", end_at="2026-12-11T17:00:00+09:00")

        resp = client.get("/api/dashboard")
        data = resp.json()
        assert len(data["today_events"]) == 1
        assert data["today_events"][0]["title"] == "Spanning"

    def test_multiday_event_covering_whole_today(self, client, monkeypatch):
        """Multi-day event that fully contains today."""
        monkeypatch.setattr(dashboard_module, "_today", lambda: date(2026, 12, 10))
        _make_event(client, "Covering", "2026-12-08T09:00:00+09:00", end_at="2026-12-12T17:00:00+09:00")

        resp = client.get("/api/dashboard")
        data = resp.json()
        assert len(data["today_events"]) == 1
        assert data["today_events"][0]["title"] == "Covering"

    def test_event_ending_before_today_excluded(self, client, monkeypatch):
        monkeypatch.setattr(dashboard_module, "_today", lambda: date(2026, 12, 10))
        _make_event(client, "Past", "2026-12-08T09:00:00+09:00", end_at="2026-12-09T17:00:00+09:00")

        resp = client.get("/api/dashboard")
        data = resp.json()
        assert data["today_events"] == []

    def test_event_starting_after_today_excluded(self, client, monkeypatch):
        monkeypatch.setattr(dashboard_module, "_today", lambda: date(2026, 12, 10))
        _make_event(client, "Future", "2026-12-11T09:00:00+09:00", end_at="2026-12-11T17:00:00+09:00")

        resp = client.get("/api/dashboard")
        data = resp.json()
        assert data["today_events"] == []

    def test_events_sorted_by_normalized_start(self, client, monkeypatch):
        """Events sorted by normalized start time (all-day at 00:00, timed at actual time)."""
        monkeypatch.setattr(dashboard_module, "_today", lambda: date(2026, 12, 10))
        _make_event(client, "Timed 14:00", "2026-12-10T14:00:00+09:00", end_at="2026-12-10T15:00:00+09:00")
        _make_event(client, "All day", "2026-12-10", all_day=True)
        _make_event(client, "Timed 09:00", "2026-12-10T09:00:00+09:00", end_at="2026-12-10T10:00:00+09:00")

        resp = client.get("/api/dashboard")
        data = resp.json()
        titles = [e["title"] for e in data["today_events"]]
        assert titles == ["All day", "Timed 09:00", "Timed 14:00"]


class TestPendingTodos:
    def test_only_incomplete_todos(self, client, monkeypatch):
        monkeypatch.setattr(dashboard_module, "_today", lambda: date(2026, 12, 10))
        _make_todo(client, "Open", priority="high")
        _make_todo(client, "Done", priority="high", done=True)

        resp = client.get("/api/dashboard")
        data = resp.json()
        assert len(data["pending_todos"]) == 1
        assert data["pending_todos"][0]["title"] == "Open"

    def test_sorted_by_priority_then_due_at(self, client, monkeypatch):
        monkeypatch.setattr(dashboard_module, "_today", lambda: date(2026, 12, 10))
        _make_todo(client, "Low no due", priority="low")
        _make_todo(client, "High early", priority="high", due_at="2026-12-10T09:00:00+09:00")
        _make_todo(client, "High late", priority="high", due_at="2026-12-10T18:00:00+09:00")
        _make_todo(client, "Medium", priority="medium", due_at="2026-12-10T12:00:00+09:00")

        resp = client.get("/api/dashboard")
        data = resp.json()
        titles = [t["title"] for t in data["pending_todos"]]
        assert titles == ["High early", "High late", "Medium", "Low no due"]

    def test_null_due_at_sorted_last_within_priority(self, client, monkeypatch):
        monkeypatch.setattr(dashboard_module, "_today", lambda: date(2026, 12, 10))
        _make_todo(client, "No due", priority="high")
        _make_todo(client, "Has due", priority="high", due_at="2026-12-10T09:00:00+09:00")

        resp = client.get("/api/dashboard")
        data = resp.json()
        titles = [t["title"] for t in data["pending_todos"]]
        assert titles == ["Has due", "No due"]


class TestPriorityCounts:
    def test_counts_match_pending_todos(self, client, monkeypatch):
        monkeypatch.setattr(dashboard_module, "_today", lambda: date(2026, 12, 10))
        _make_todo(client, "H1", priority="high")
        _make_todo(client, "H2", priority="high")
        _make_todo(client, "M1", priority="medium")
        _make_todo(client, "L1", priority="low")
        _make_todo(client, "Done H", priority="high", done=True)

        resp = client.get("/api/dashboard")
        data = resp.json()
        assert data["priority_counts"] == {"high": 2, "medium": 1, "low": 1}

    def test_counts_zero_when_no_todos(self, client, monkeypatch):
        monkeypatch.setattr(dashboard_module, "_today", lambda: date(2026, 12, 10))
        resp = client.get("/api/dashboard")
        data = resp.json()
        assert data["priority_counts"] == {"high": 0, "medium": 0, "low": 0}

    def test_counts_exclude_done_todos(self, client, monkeypatch):
        monkeypatch.setattr(dashboard_module, "_today", lambda: date(2026, 12, 10))
        _make_todo(client, "Done", priority="high", done=True)
        _make_todo(client, "Open", priority="low")

        resp = client.get("/api/dashboard")
        data = resp.json()
        assert data["priority_counts"] == {"high": 0, "medium": 0, "low": 1}


class TestResponseContract:
    def test_response_has_all_required_keys(self, client, monkeypatch):
        monkeypatch.setattr(dashboard_module, "_today", lambda: date(2026, 12, 10))
        resp = client.get("/api/dashboard")
        assert resp.status_code == 200
        data = resp.json()
        assert set(data.keys()) == {"date", "today_events", "pending_todos", "priority_counts"}

    def test_event_out_fields(self, client, monkeypatch):
        monkeypatch.setattr(dashboard_module, "_today", lambda: date(2026, 12, 10))
        cat_id = _make_category(client)
        _make_event(client, "Full", "2026-12-10T09:00:00+09:00", end_at="2026-12-10T10:00:00+09:00")

        resp = client.get("/api/dashboard")
        data = resp.json()
        ev = data["today_events"][0]
        assert set(ev.keys()) == {
            "id", "title", "category_id", "priority", "notes",
            "all_day", "start_at", "end_at", "created_at", "updated_at",
        }

    def test_todo_out_fields(self, client, monkeypatch):
        monkeypatch.setattr(dashboard_module, "_today", lambda: date(2026, 12, 10))
        _make_todo(client, "Full", priority="high", due_at="2026-12-10T09:00:00+09:00")

        resp = client.get("/api/dashboard")
        data = resp.json()
        todo = data["pending_todos"][0]
        assert set(todo.keys()) == {
            "id", "title", "category_id", "priority", "due_at",
            "done", "created_at", "updated_at",
        }
