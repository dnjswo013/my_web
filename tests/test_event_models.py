"""Unit tests for Event models (EventIn, EventPatch, EventOut)."""

import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.app.models import EventIn, EventOut, EventPatch  # noqa: E402


# ---------------------------------------------------------------------------
# EventIn
# ---------------------------------------------------------------------------


class TestEventIn:
    """Tests for EventIn model."""

    # -- Valid events -------------------------------------------------------

    def test_valid_all_day_event(self):
        e = EventIn(title="Test", all_day=True, start_at="2026-12-05")
        assert e.start_at == "2026-12-05"
        assert e.end_at is None
        assert e.all_day is True

    def test_valid_timed_event(self):
        e = EventIn(
            title="Test",
            all_day=False,
            start_at="2026-12-05T10:00:00",
            end_at="2026-12-05T11:00:00",
        )
        assert e.start_at == "2026-12-05T10:00:00+09:00"
        assert e.end_at == "2026-12-05T11:00:00+09:00"
        assert e.all_day is False

    # -- Title validation ---------------------------------------------------

    @pytest.mark.parametrize(
        ("title", "expected"),
        [
            ("", None),
            ("   ", None),
            ("a" * 201, None),
            ("a" * 200, "a" * 200),
            ("  Test  ", "Test"),
        ],
    )
    def test_title_validation(self, title, expected):
        if expected is None:
            with pytest.raises(ValidationError):
                EventIn(title=title, all_day=True, start_at="2026-12-05")
        else:
            e = EventIn(title=title, all_day=True, start_at="2026-12-05")
            assert e.title == expected

    # -- Priority validation ------------------------------------------------

    @pytest.mark.parametrize(
        ("priority", "expected"),
        [
            ("high", "high"),
            ("medium", "medium"),
            ("low", "low"),
            ("invalid", None),
        ],
    )
    def test_priority_validation(self, priority, expected):
        if expected is None:
            with pytest.raises(ValidationError):
                EventIn(
                    title="Test",
                    all_day=True,
                    start_at="2026-12-05",
                    priority=priority,
                )
        else:
            e = EventIn(
                title="Test",
                all_day=True,
                start_at="2026-12-05",
                priority=priority,
            )
            assert e.priority == expected

    def test_priority_default(self):
        e = EventIn(title="Test", all_day=True, start_at="2026-12-05")
        assert e.priority == "medium"

    # -- Category_id validation ---------------------------------------------

    @pytest.mark.parametrize(
        ("category_id", "should_raise"),
        [
            (None, False),
            (1, False),
            (0, True),
            (-1, True),
        ],
    )
    def test_category_id_validation(self, category_id, should_raise):
        if should_raise:
            with pytest.raises(ValidationError):
                EventIn(
                    title="Test",
                    all_day=True,
                    start_at="2026-12-05",
                    category_id=category_id,
                )
        else:
            e = EventIn(
                title="Test",
                all_day=True,
                start_at="2026-12-05",
                category_id=category_id,
            )
            assert e.category_id == category_id

    # -- StrictBool validation ----------------------------------------------

    @pytest.mark.parametrize(
        ("all_day", "should_raise"),
        [
            (True, False),
            (False, False),
            ("true", True),
            ("false", True),
            (1, True),
            (0, True),
        ],
    )
    def test_strict_bool_validation(self, all_day, should_raise):
        if should_raise:
            with pytest.raises(ValidationError) as exc_info:
                EventIn(title="Test", all_day=all_day, start_at="2026-12-05")
            assert any(err["loc"] == ("all_day",) for err in exc_info.value.errors())
        elif all_day:
            e = EventIn(title="Test", all_day=all_day, start_at="2026-12-05")
            assert e.all_day is True
        else:
            e = EventIn(
                title="Test",
                all_day=all_day,
                start_at="2026-12-05T10:00:00",
                end_at="2026-12-05T11:00:00",
            )
            assert e.all_day is False

    # -- Invalid dates ------------------------------------------------------

    @pytest.mark.parametrize(
        "start_at",
        [
            "not-a-date",
            "2026-13-01",
            "2026-02-30",
            "2026-12-05T25:00:00",
        ],
    )
    def test_invalid_dates(self, start_at):
        with pytest.raises(ValidationError):
            EventIn(title="Test", all_day=True, start_at=start_at)

    # -- end_at required for timed events -----------------------------------

    @pytest.mark.parametrize(
        "kwargs",
        [
            {},
            {"end_at": None},
        ],
    )
    def test_end_at_required_for_timed(self, kwargs):
        with pytest.raises(ValidationError):
            EventIn(
                title="Test",
                all_day=False,
                start_at="2026-12-05T10:00:00",
                **kwargs,
            )

    # -- Date-only rejected for timed events --------------------------------

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("start_at", "2026-12-05"),
            ("end_at", "2026-12-05"),
        ],
    )
    def test_date_only_rejected_for_timed(self, field, value):
        kwargs = {
            "title": "Test",
            "all_day": False,
            "start_at": "2026-12-05T10:00:00",
            "end_at": "2026-12-05T11:00:00",
        }
        kwargs[field] = value
        with pytest.raises(ValidationError):
            EventIn(**kwargs)

    # -- Invalid datetimes for timed events ---------------------------------

    @pytest.mark.parametrize(
        ("field", "value"),
        [
            ("start_at", "not-a-datetime"),
            ("start_at", "2026-12-05T25:00:00"),
            ("start_at", "2026-13-01T10:00:00"),
            ("start_at", "2026-02-30T10:00:00"),
            ("end_at", "not-a-datetime"),
            ("end_at", "2026-12-05T25:00:00"),
            ("end_at", "2026-13-01T10:00:00"),
            ("end_at", "2026-02-30T10:00:00"),
        ],
    )
    def test_invalid_timed_datetimes(self, field, value):
        kwargs = {
            "title": "Test",
            "all_day": False,
            "start_at": "2026-12-05T10:00:00",
            "end_at": "2026-12-05T11:00:00",
        }
        kwargs[field] = value
        with pytest.raises(ValidationError) as exc_info:
            EventIn(**kwargs)
        assert any(err["loc"] == (field,) for err in exc_info.value.errors())

    # -- Start after end rejected -------------------------------------------

    def test_start_after_end_rejected(self):
        with pytest.raises(ValidationError):
            EventIn(
                title="Test",
                all_day=False,
                start_at="2026-12-05T11:00:00",
                end_at="2026-12-05T10:00:00",
            )

    # -- Timezone conversion -------------------------------------------------

    @pytest.mark.parametrize(
        ("input_dt", "expected", "end_at"),
        [
            ("2026-12-05T10:00:00", "2026-12-05T10:00:00+09:00", "2026-12-05T11:00:00"),
            ("2026-12-05T01:00:00+00:00", "2026-12-05T10:00:00+09:00", "2026-12-05T11:00:00"),
            ("2026-12-05T10:00:00+09:00", "2026-12-05T10:00:00+09:00", "2026-12-05T11:00:00"),
            ("2026-12-05T08:00:00+05:00", "2026-12-05T12:00:00+09:00", "2026-12-05T13:00:00"),
        ],
    )
    def test_timezone_conversion(self, input_dt, expected, end_at):
        e = EventIn(
            title="Test",
            all_day=False,
            start_at=input_dt,
            end_at=end_at,
        )
        assert e.start_at == expected

    # -- end_at rejected for all-day events ---------------------------------

    def test_end_at_rejected_for_all_day(self):
        with pytest.raises(ValidationError):
            EventIn(
                title="Test",
                all_day=True,
                start_at="2026-12-05",
                end_at="2026-12-06",
            )


# ---------------------------------------------------------------------------
# EventPatch
# ---------------------------------------------------------------------------


def _existing_event(**overrides):
    base = {
        "title": "Test",
        "category_id": None,
        "priority": "medium",
        "notes": "",
        "all_day": True,
        "start_at": "2026-12-05",
        "end_at": None,
    }
    base.update(overrides)
    return base


class TestEventPatch:
    """Tests for EventPatch model."""

    # -- Unspecified vs explicit null ---------------------------------------

    @pytest.mark.parametrize(
        ("kwargs", "field", "in_fields_set"),
        [
            ({}, "end_at", False),
            ({"end_at": None}, "end_at", True),
            ({"category_id": None}, "category_id", True),
        ],
    )
    def test_unspecified_vs_explicit_null(self, kwargs, field, in_fields_set):
        p = EventPatch(**kwargs)
        assert (field in p.model_fields_set) is in_fields_set

    # -- merge_with SQLite 0/1 Boolean --------------------------------------

    @pytest.mark.parametrize(
        ("sqlite_val", "expected"),
        [
            (1, True),
            (0, False),
        ],
    )
    def test_merge_with_sqlite_bool(self, sqlite_val, expected):
        if sqlite_val:
            existing = _existing_event(all_day=sqlite_val)
        else:
            existing = _existing_event(
                all_day=sqlite_val,
                start_at="2026-12-05T10:00:00+09:00",
                end_at="2026-12-05T11:00:00+09:00",
            )
        p = EventPatch()
        e = p.merge_with(existing)
        assert e.all_day is expected

    # -- Invalid SQLite Boolean ---------------------------------------------

    @pytest.mark.parametrize(
        "sqlite_val",
        [
            2,
            "true",
            None,
        ],
    )
    def test_merge_with_invalid_sqlite_bool(self, sqlite_val):
        existing = _existing_event(all_day=sqlite_val)
        p = EventPatch()
        with pytest.raises(ValueError):
            p.merge_with(existing)

    # -- PATCH merge re-validation ------------------------------------------

    def test_patch_merge_revalidation_all_day_end_at(self):
        """Merging end_at into an all-day event must fail."""
        existing = _existing_event()
        p = EventPatch(end_at="2026-12-06T10:00:00")
        with pytest.raises(ValidationError):
            p.merge_with(existing)

    def test_patch_merge_revalidation_timed_to_all_day(self):
        """Merging all_day=True into a timed event with end_at set must fail."""
        existing = _existing_event(
            all_day=False,
            start_at="2026-12-05T10:00:00+09:00",
            end_at="2026-12-05T11:00:00+09:00",
        )
        p = EventPatch(all_day=True)
        with pytest.raises(ValidationError):
            p.merge_with(existing)

    def test_patch_merge_valid(self):
        """A valid merge should succeed and preserve unchanged fields."""
        existing = _existing_event(
            all_day=False,
            start_at="2026-12-05T10:00:00+09:00",
            end_at="2026-12-05T11:00:00+09:00",
        )
        p = EventPatch(title="Updated")
        e = p.merge_with(existing)
        assert e.title == "Updated"
        assert e.start_at == "2026-12-05T10:00:00+09:00"
        assert e.end_at == "2026-12-05T11:00:00+09:00"
        assert e.all_day is False


# ---------------------------------------------------------------------------
# EventOut
# ---------------------------------------------------------------------------


class TestEventOut:
    """Tests for EventOut model."""

    def test_event_out_fields(self):
        e = EventOut(
            id=1,
            title="Test",
            category_id=None,
            priority="medium",
            notes="",
            all_day=True,
            start_at="2026-12-05",
            end_at=None,
            created_at="2026-12-05T00:00:00+09:00",
            updated_at="2026-12-05T00:00:00+09:00",
        )
        assert e.id == 1
        assert e.title == "Test"
        assert e.category_id is None
        assert e.priority == "medium"
        assert e.notes == ""
        assert e.all_day is True
        assert e.start_at == "2026-12-05"
        assert e.end_at is None
        assert e.created_at == "2026-12-05T00:00:00+09:00"
        assert e.updated_at == "2026-12-05T00:00:00+09:00"
