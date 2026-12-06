import sys
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.app import db as db_module
from backend.app.categories import router as categories_router
from backend.app.events import router as events_router


@pytest.fixture
def client(tmp_path, monkeypatch):
    """Create a test client with a temporary SQLite DB per test."""
    db_file = tmp_path / "test.db"
    monkeypatch.setattr(db_module, "DB_PATH", str(db_file))

    app = FastAPI()
    app.include_router(categories_router)
    app.include_router(events_router)

    with TestClient(app) as c:
        yield c


def _make_category(client, name="Work") -> int:
    resp = client.post("/api/categories", json={"name": name})
    assert resp.status_code == 201
    return resp.json()["id"]


def _make_event(client, title, start_at, end_at=None, all_day=False) -> int:
    """Create a timed or all-day event and return its id."""
    payload = {"title": title, "start_at": start_at, "all_day": all_day}
    if not all_day:
        payload["end_at"] = end_at
    resp = client.post("/api/events", json=payload)
    assert resp.status_code == 201
    return resp.json()["id"]


class TestCreateEvent:
    def test_create_all_day_event(self, client):
        cat_id = _make_category(client)
        resp = client.post("/api/events", json={
            "title": "Team meeting",
            "start_at": "2026-12-10",
            "all_day": True,
            "category_id": cat_id,
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["title"] == "Team meeting"
        assert data["all_day"] is True
        assert data["end_at"] is None
        assert data["start_at"] == "2026-12-10"
        assert data["category_id"] == cat_id

    def test_create_timed_event(self, client):
        cat_id = _make_category(client)
        resp = client.post("/api/events", json={
            "title": "Sprint review",
            "start_at": "2026-12-10T14:00:00+09:00",
            "end_at": "2026-12-10T15:30:00+09:00",
            "all_day": False,
            "category_id": cat_id,
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["title"] == "Sprint review"
        assert data["all_day"] is False
        assert data["start_at"] == "2026-12-10T14:00:00+09:00"
        assert data["end_at"] == "2026-12-10T15:30:00+09:00"


class TestListEvents:
    def test_list_events(self, client):
        r1 = client.post("/api/events", json={
            "title": "Event A",
            "start_at": "2026-12-10",
            "all_day": True,
        })
        assert r1.status_code == 201
        r2 = client.post("/api/events", json={
            "title": "Event B",
            "start_at": "2026-12-11T09:00:00+09:00",
            "end_at": "2026-12-11T10:00:00+09:00",
            "all_day": False,
        })
        assert r2.status_code == 201
        resp = client.get("/api/events")
        assert resp.status_code == 200
        titles = {e["title"] for e in resp.json()}
        assert "Event A" in titles
        assert "Event B" in titles


class TestPatchEvent:
    def test_patch_title(self, client):
        created = client.post("/api/events", json={
            "title": "Original",
            "start_at": "2026-12-10",
            "all_day": True,
        })
        assert created.status_code == 201
        event_id = created.json()["id"]

        resp = client.patch(f"/api/events/{event_id}", json={"title": "Updated"})
        assert resp.status_code == 200
        assert resp.json()["title"] == "Updated"
        assert resp.json()["all_day"] is True
        assert resp.json()["start_at"] == "2026-12-10"


class TestDeleteEvent:
    def test_delete_event(self, client):
        created = client.post("/api/events", json={
            "title": "To delete",
            "start_at": "2026-12-10",
            "all_day": True,
        })
        assert created.status_code == 201
        event_id = created.json()["id"]

        resp = client.delete(f"/api/events/{event_id}")
        assert resp.status_code == 204
        assert all(e["id"] != event_id for e in client.get("/api/events").json())


class TestNotFound:
    def test_patch_404(self, client):
        resp = client.patch("/api/events/9999", json={"title": "Ghost"})
        assert resp.status_code == 404

    def test_delete_404(self, client):
        resp = client.delete("/api/events/9999")
        assert resp.status_code == 404

    def test_create_with_missing_category_404(self, client):
        resp = client.post("/api/events", json={
            "title": "Orphan",
            "start_at": "2026-12-10",
            "all_day": True,
            "category_id": 9999,
        })
        assert resp.status_code == 404


class TestSearchContract:
    def test_multiday_event_period_overlap(self, client):
        """Multi-day event overlapping the search window is included."""
        created = client.post("/api/events", json={
            "title": "Conference",
            "start_at": "2026-12-10T09:00:00+09:00",
            "end_at": "2026-12-12T17:00:00+09:00",
            "all_day": False,
        })
        assert created.status_code == 201
        event_id = created.json()["id"]

        resp = client.get("/api/events", params={"start": "2026-12-11", "end": "2026-12-13"})
        assert resp.status_code == 200
        ids = {e["id"] for e in resp.json()}
        assert event_id in ids

    def test_event_outside_period_excluded(self, client):
        """Event entirely before the search window is excluded."""
        created = client.post("/api/events", json={
            "title": "Old event",
            "start_at": "2026-12-01T09:00:00+09:00",
            "end_at": "2026-12-02T17:00:00+09:00",
            "all_day": False,
        })
        assert created.status_code == 201
        event_id = created.json()["id"]

        resp = client.get("/api/events", params={"start": "2026-12-10", "end": "2026-12-12"})
        assert resp.status_code == 200
        ids = {e["id"] for e in resp.json()}
        assert event_id not in ids

    def test_all_day_event_same_day_search(self, client):
        """All-day event is found when searching its own day."""
        created = client.post("/api/events", json={
            "title": "Holiday",
            "start_at": "2026-12-10",
            "all_day": True,
        })
        assert created.status_code == 201
        event_id = created.json()["id"]

        resp = client.get("/api/events", params={"start": "2026-12-10", "end": "2026-12-10"})
        assert resp.status_code == 200
        ids = {e["id"] for e in resp.json()}
        assert event_id in ids

    def test_search_boundary_inclusion(self, client):
        """Events starting at the search start and ending at the search end are included."""
        a = client.post("/api/events", json={
            "title": "At start boundary",
            "start_at": "2026-12-10T00:00:00+09:00",
            "end_at": "2026-12-10T12:00:00+09:00",
            "all_day": False,
        })
        assert a.status_code == 201
        a_id = a.json()["id"]

        b = client.post("/api/events", json={
            "title": "At end boundary",
            "start_at": "2026-12-12T06:00:00+09:00",
            "end_at": "2026-12-12T23:59:59+09:00",
            "all_day": False,
        })
        assert b.status_code == 201
        b_id = b.json()["id"]

        resp = client.get("/api/events", params={"start": "2026-12-10", "end": "2026-12-12"})
        assert resp.status_code == 200
        ids = {e["id"] for e in resp.json()}
        assert a_id in ids
        assert b_id in ids


class TestSearchBoundary:
    def test_event_ending_at_search_start_included(self, client):
        """An event that ends exactly at the search start time is included."""
        event_id = _make_event(
            client,
            "Ends at start",
            start_at="2026-12-09T09:00:00+09:00",
            end_at="2026-12-10T00:00:00+09:00",
        )
        resp = client.get("/api/events", params={"start": "2026-12-10", "end": "2026-12-12"})
        assert resp.status_code == 200
        ids = {e["id"] for e in resp.json()}
        assert event_id in ids

    def test_event_starting_at_search_end_included(self, client):
        """An event that starts exactly at the search end time is included."""
        event_id = _make_event(
            client,
            "Starts at end",
            start_at="2026-12-12T23:59:59+09:00",
            end_at="2026-12-13T01:00:00+09:00",
        )
        resp = client.get("/api/events", params={"start": "2026-12-10", "end": "2026-12-12"})
        assert resp.status_code == 200
        ids = {e["id"] for e in resp.json()}
        assert event_id in ids

    def test_multiday_event_covering_whole_period_included(self, client):
        """A multi-day event that spans the entire search period is included."""
        event_id = _make_event(
            client,
            "Whole period",
            start_at="2026-12-09T09:00:00+09:00",
            end_at="2026-12-13T17:00:00+09:00",
        )
        resp = client.get("/api/events", params={"start": "2026-12-10", "end": "2026-12-12"})
        assert resp.status_code == 200
        ids = {e["id"] for e in resp.json()}
        assert event_id in ids

    def test_event_after_period_excluded(self, client):
        """An event that starts after the search period is excluded."""
        event_id = _make_event(
            client,
            "After period",
            start_at="2026-12-13T09:00:00+09:00",
            end_at="2026-12-13T17:00:00+09:00",
        )
        resp = client.get("/api/events", params={"start": "2026-12-10", "end": "2026-12-12"})
        assert resp.status_code == 200
        ids = {e["id"] for e in resp.json()}
        assert event_id not in ids


class TestSearchOneWayAndErrors:
    def test_start_only_search_includes_future_events(self, client):
        """One-way search with only start includes events from that date onward."""
        before_id = _make_event(
            client, "Before",
            start_at="2026-12-01T09:00:00+09:00",
            end_at="2026-12-01T17:00:00+09:00",
        )
        after_id = _make_event(
            client, "After",
            start_at="2026-12-15T09:00:00+09:00",
            end_at="2026-12-15T17:00:00+09:00",
        )
        resp = client.get("/api/events", params={"start": "2026-12-10"})
        assert resp.status_code == 200
        ids = {e["id"] for e in resp.json()}
        assert before_id not in ids
        assert after_id in ids

    def test_end_only_search_includes_past_events(self, client):
        """One-way search with only end includes events up to that date."""
        before_id = _make_event(
            client, "Before",
            start_at="2026-12-01T09:00:00+09:00",
            end_at="2026-12-01T17:00:00+09:00",
        )
        after_id = _make_event(
            client, "After",
            start_at="2026-12-15T09:00:00+09:00",
            end_at="2026-12-15T17:00:00+09:00",
        )
        resp = client.get("/api/events", params={"end": "2026-12-10"})
        assert resp.status_code == 200
        ids = {e["id"] for e in resp.json()}
        assert before_id in ids
        assert after_id not in ids

    def test_invalid_date_returns_400(self, client):
        """Invalid date format in search boundary returns 400."""
        resp = client.get("/api/events", params={"start": "not-a-date"})
        assert resp.status_code == 400

    def test_reversed_period_returns_400(self, client):
        """Search with start later than end returns 400."""
        resp = client.get("/api/events", params={"start": "2026-12-20", "end": "2026-12-10"})
        assert resp.status_code == 400


def _seed_filter_events(client):
    """Create two categories and four events covering filter combinations.

    Returns (work_id, home_id, ids) where ids maps a role to the event id.
    """
    work_id = _make_category(client, "Work")
    home_id = _make_category(client, "Home")
    specs = {
        "match": ("Deploy release", work_id, "high"),
        "other_cat": ("Deploy home", home_id, "high"),
        "other_priority": ("Deploy low", work_id, "low"),
        "other_title": ("Weekly sync", work_id, "high"),
    }
    ids = {}
    for role, (title, cat_id, priority) in specs.items():
        resp = client.post("/api/events", json={
            "title": title,
            "start_at": "2026-12-10T09:00:00+09:00",
            "end_at": "2026-12-10T10:00:00+09:00",
            "all_day": False,
            "category_id": cat_id,
            "priority": priority,
        })
        assert resp.status_code == 201
        ids[role] = resp.json()["id"]
    return work_id, home_id, ids


class TestCompositeFilters:
    def test_composite_filter_returns_only_matching(self, client):
        """All three filters together return only the fully matching event."""
        work_id, _home_id, ids = _seed_filter_events(client)
        resp = client.get("/api/events", params={
            "category_id": work_id,
            "priority": "high",
            "q": "Deploy",
        })
        assert resp.status_code == 200
        assert {e["id"] for e in resp.json()} == {ids["match"]}

    def test_category_filter_excludes_other_category(self, client):
        """category_id filter excludes events from other categories."""
        work_id, _home_id, ids = _seed_filter_events(client)
        resp = client.get("/api/events", params={"category_id": work_id})
        assert resp.status_code == 200
        returned = {e["id"] for e in resp.json()}
        assert ids["other_cat"] not in returned
        assert returned == {ids["match"], ids["other_priority"], ids["other_title"]}

    def test_priority_filter_excludes_other_priority(self, client):
        """priority filter excludes events with a different priority."""
        _work_id, _home_id, ids = _seed_filter_events(client)
        resp = client.get("/api/events", params={"priority": "high"})
        assert resp.status_code == 200
        returned = {e["id"] for e in resp.json()}
        assert ids["other_priority"] not in returned
        assert returned == {ids["match"], ids["other_cat"], ids["other_title"]}

    def test_q_filter_excludes_non_matching_title(self, client):
        """q filter excludes events whose title does not contain the term."""
        _work_id, _home_id, ids = _seed_filter_events(client)
        resp = client.get("/api/events", params={"q": "Deploy"})
        assert resp.status_code == 200
        returned = {e["id"] for e in resp.json()}
        assert ids["other_title"] not in returned
        assert returned == {ids["match"], ids["other_cat"], ids["other_priority"]}

    def test_search_missing_category_returns_404(self, client):
        """Searching with a nonexistent category_id returns 404."""
        resp = client.get("/api/events", params={"category_id": 9999})
        assert resp.status_code == 404
