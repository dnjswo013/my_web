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


def _get_event(client, event_id):
    """Fetch event by ID from GET /api/events list."""
    resp = client.get("/api/events")
    assert resp.status_code == 200
    for e in resp.json():
        if e["id"] == event_id:
            return e
    raise AssertionError(f"event {event_id} not found in list")


class TestUtcToTokyoConversion:
    def test_utc_datetime_converted_to_tokyo(self, client):
        """UTC datetime is converted to Tokyo timezone on creation."""
        resp = client.post("/api/events", json={
            "title": "UTC meeting",
            "start_at": "2026-12-10T14:00:00+00:00",
            "end_at": "2026-12-10T15:00:00+00:00",
            "all_day": False,
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["start_at"] == "2026-12-10T23:00:00+09:00"
        assert data["end_at"] == "2026-12-11T00:00:00+09:00"

    def test_utc_datetime_date_change(self, client):
        """UTC datetime that crosses midnight in Tokyo changes the date."""
        resp = client.post("/api/events", json={
            "title": "Late UTC",
            "start_at": "2026-12-10T20:00:00+00:00",
            "end_at": "2026-12-10T21:00:00+00:00",
            "all_day": False,
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["start_at"] == "2026-12-11T05:00:00+09:00"
        assert data["end_at"] == "2026-12-11T06:00:00+09:00"

    def test_naive_datetime_treated_as_tokyo(self, client):
        """Datetime without timezone is treated as Tokyo time."""
        resp = client.post("/api/events", json={
            "title": "Naive event",
            "start_at": "2026-12-10T14:00:00",
            "end_at": "2026-12-10T15:00:00",
            "all_day": False,
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["start_at"] == "2026-12-10T14:00:00+09:00"
        assert data["end_at"] == "2026-12-10T15:00:00+09:00"


class TestUtcSearchNormalization:
    def test_utc_search_start_normalization(self, client):
        """UTC search start (Z suffix) is normalized to Tokyo before comparison."""
        created = client.post("/api/events", json={
            "title": "Boundary event",
            "start_at": "2026-12-10T23:00:00+09:00",
            "end_at": "2026-12-10T23:30:00+09:00",
            "all_day": False,
        })
        assert created.status_code == 201
        event_id = created.json()["id"]

        before = client.post("/api/events", json={
            "title": "Before boundary",
            "start_at": "2026-12-10T22:00:00+09:00",
            "end_at": "2026-12-10T22:59:59+09:00",
            "all_day": False,
        })
        assert before.status_code == 201
        before_id = before.json()["id"]

        resp = client.get("/api/events", params={
            "start": "2026-12-10T14:00:00Z",
            "end": "2026-12-10T15:00:00Z",
        })
        assert resp.status_code == 200
        ids = {e["id"] for e in resp.json()}
        assert event_id in ids
        assert before_id not in ids

    def test_utc_search_end_normalization(self, client):
        """UTC search end (Z suffix) is normalized to Tokyo before comparison."""
        created = client.post("/api/events", json={
            "title": "Ends at midnight",
            "start_at": "2026-12-10T23:00:00+09:00",
            "end_at": "2026-12-11T00:00:00+09:00",
            "all_day": False,
        })
        assert created.status_code == 201
        event_id = created.json()["id"]

        resp = client.get("/api/events", params={
            "start": "2026-12-10T13:00:00Z",
            "end": "2026-12-10T15:00:00Z",
        })
        assert resp.status_code == 200
        ids = {e["id"] for e in resp.json()}
        assert event_id in ids

    def test_utc_search_period_crossing_date(self, client):
        """UTC search period that crosses Tokyo midnight finds the event."""
        created = client.post("/api/events", json={
            "title": "Crossing event",
            "start_at": "2026-12-11T00:30:00+09:00",
            "end_at": "2026-12-11T01:00:00+09:00",
            "all_day": False,
        })
        assert created.status_code == 201
        event_id = created.json()["id"]

        resp = client.get("/api/events", params={
            "start": "2026-12-10T14:00:00Z",
            "end": "2026-12-10T16:00:00Z",
        })
        assert resp.status_code == 200
        ids = {e["id"] for e in resp.json()}
        assert event_id in ids


class TestAllDayFormat:
    def test_all_day_event_format_preserved(self, client):
        """All-day event start_at remains YYYY-MM-DD format."""
        resp = client.post("/api/events", json={
            "title": "Holiday",
            "start_at": "2026-12-10",
            "all_day": True,
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["start_at"] == "2026-12-10"
        assert data["end_at"] is None
        assert data["all_day"] is True

    def test_all_day_event_found_in_utc_search(self, client):
        """All-day event is found when searching with UTC boundaries covering its day."""
        created = client.post("/api/events", json={
            "title": "All-day holiday",
            "start_at": "2026-12-10",
            "all_day": True,
        })
        assert created.status_code == 201
        event_id = created.json()["id"]

        resp = client.get("/api/events", params={
            "start": "2026-12-09T15:00:00Z",
            "end": "2026-12-09T16:00:00Z",
        })
        assert resp.status_code == 200
        ids = {e["id"] for e in resp.json()}
        assert event_id in ids


class TestPatchAllDayToTimed:
    def test_all_day_to_timed(self, client):
        """Converting an all-day event to a timed event requires full datetime."""
        created = client.post("/api/events", json={
            "title": "Holiday",
            "start_at": "2026-12-10",
            "all_day": True,
        })
        assert created.status_code == 201
        event_id = created.json()["id"]

        resp = client.patch(f"/api/events/{event_id}", json={
            "all_day": False,
            "start_at": "2026-12-10T09:00:00+09:00",
            "end_at": "2026-12-10T10:00:00+09:00",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["all_day"] is False
        assert data["start_at"] == "2026-12-10T09:00:00+09:00"
        assert data["end_at"] == "2026-12-10T10:00:00+09:00"


class TestPatchTimedToAllDay:
    def test_timed_to_all_day(self, client):
        """Converting a timed event to all-day requires date-only start_at and null end_at."""
        created = client.post("/api/events", json={
            "title": "Meeting",
            "start_at": "2026-12-10T09:00:00+09:00",
            "end_at": "2026-12-10T10:00:00+09:00",
            "all_day": False,
        })
        assert created.status_code == 201
        event_id = created.json()["id"]

        resp = client.patch(f"/api/events/{event_id}", json={
            "all_day": True,
            "start_at": "2026-12-10",
            "end_at": None,
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["all_day"] is True
        assert data["start_at"] == "2026-12-10"
        assert data["end_at"] is None


class TestPatchEndBeforeStart:
    def test_end_before_start_rejected(self, client):
        """PATCH with end_at earlier than start_at is rejected with 400."""
        created = client.post("/api/events", json={
            "title": "Meeting",
            "start_at": "2026-12-10T10:00:00+09:00",
            "end_at": "2026-12-10T11:00:00+09:00",
            "all_day": False,
        })
        assert created.status_code == 201
        event_id = created.json()["id"]

        resp = client.patch(f"/api/events/{event_id}", json={
            "end_at": "2026-12-10T09:00:00+09:00",
        })
        assert resp.status_code == 400
        assert "invalid event data after merge" in resp.json()["detail"]


class TestPatchTimedEndAtNull:
    def test_timed_end_at_null_rejected(self, client):
        """Setting end_at to null on a timed event is rejected with 400."""
        created = client.post("/api/events", json={
            "title": "Meeting",
            "start_at": "2026-12-10T10:00:00+09:00",
            "end_at": "2026-12-10T11:00:00+09:00",
            "all_day": False,
        })
        assert created.status_code == 201
        event_id = created.json()["id"]

        resp = client.patch(f"/api/events/{event_id}", json={
            "end_at": None,
        })
        assert resp.status_code == 400
        assert "invalid event data after merge" in resp.json()["detail"]


class TestPatchRequiredFieldNull:
    @pytest.mark.parametrize("field", ["title", "priority", "all_day", "start_at"])
    def test_required_field_explicit_null_rejected(self, client, field):
        """Explicit null for required fields is rejected with 400 via merge_with."""
        created = client.post("/api/events", json={
            "title": "Meeting",
            "start_at": "2026-12-10T10:00:00+09:00",
            "end_at": "2026-12-10T11:00:00+09:00",
            "all_day": False,
        })
        assert created.status_code == 201
        event_id = created.json()["id"]

        resp = client.patch(f"/api/events/{event_id}", json={field: None})
        assert resp.status_code == 400
        assert "invalid event data after merge" in resp.json()["detail"]


class TestPatchCategoryAndNotesNull:
    def test_category_id_null_clears(self, client):
        """Setting category_id to null clears the category."""
        cat = client.post("/api/categories", json={"name": "Work"})
        assert cat.status_code == 201
        cat_id = cat.json()["id"]

        created = client.post("/api/events", json={
            "title": "Meeting",
            "category_id": cat_id,
            "start_at": "2026-12-10T10:00:00+09:00",
            "end_at": "2026-12-10T11:00:00+09:00",
            "all_day": False,
        })
        assert created.status_code == 201
        event_id = created.json()["id"]

        resp = client.patch(f"/api/events/{event_id}", json={
            "category_id": None,
        })
        assert resp.status_code == 200
        assert resp.json()["category_id"] is None

    def test_notes_null_clears(self, client):
        """Setting notes to null clears the notes."""
        created = client.post("/api/events", json={
            "title": "Meeting",
            "notes": "important notes",
            "start_at": "2026-12-10T10:00:00+09:00",
            "end_at": "2026-12-10T11:00:00+09:00",
            "all_day": False,
        })
        assert created.status_code == 201
        event_id = created.json()["id"]

        resp = client.patch(f"/api/events/{event_id}", json={
            "notes": None,
        })
        assert resp.status_code == 200
        assert resp.json()["notes"] == ""

        fetched = _get_event(client, event_id)
        assert fetched["notes"] == ""


class TestPatchNonexistentCategory:
    def test_nonexistent_category_404(self, client):
        """PATCH to a non-existent category returns 404."""
        created = client.post("/api/events", json={
            "title": "Meeting",
            "start_at": "2026-12-10T10:00:00+09:00",
            "end_at": "2026-12-10T11:00:00+09:00",
            "all_day": False,
        })
        assert created.status_code == 201
        event_id = created.json()["id"]

        resp = client.patch(f"/api/events/{event_id}", json={
            "category_id": 99999,
        })
        assert resp.status_code == 404
        assert "category not found" in resp.json()["detail"]


class TestPatchValidationPreservesData:
    def test_failed_patch_preserves_original(self, client):
        """After a failed PATCH, GET list returns the original unchanged object."""
        created = client.post("/api/events", json={
            "title": "Original",
            "notes": "original notes",
            "start_at": "2026-12-10T10:00:00+09:00",
            "end_at": "2026-12-10T11:00:00+09:00",
            "all_day": False,
        })
        assert created.status_code == 201
        event_id = created.json()["id"]
        before = _get_event(client, event_id)

        resp = client.patch(f"/api/events/{event_id}", json={
            "end_at": "2026-12-10T09:00:00+09:00",
        })
        assert resp.status_code == 400

        after = _get_event(client, event_id)
        assert after == before


class TestPatchUnspecifiedFieldsPreserved:
    def test_unspecified_fields_preserved(self, client):
        """PATCH that only changes title preserves all other fields."""
        cat = client.post("/api/categories", json={"name": "Personal"})
        assert cat.status_code == 201
        cat_id = cat.json()["id"]

        created = client.post("/api/events", json={
            "title": "Old title",
            "category_id": cat_id,
            "priority": "high",
            "notes": "keep me",
            "start_at": "2026-12-10T10:00:00+09:00",
            "end_at": "2026-12-10T11:00:00+09:00",
            "all_day": False,
        })
        assert created.status_code == 201
        event_id = created.json()["id"]

        resp = client.patch(f"/api/events/{event_id}", json={
            "title": "New title",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["title"] == "New title"
        assert data["category_id"] == cat_id
        assert data["priority"] == "high"
        assert data["notes"] == "keep me"
        assert data["start_at"] == "2026-12-10T10:00:00+09:00"
        assert data["end_at"] == "2026-12-10T11:00:00+09:00"
        assert data["all_day"] is False
