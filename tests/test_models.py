import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from backend.app.models import (  # noqa: E402
    CategoryIn,
    CategoryOut,
    CategoryPatch,
    TodoIn,
    TodoOut,
    TodoPatch,
)


class TestCategoryIn:
    def test_valid_name(self):
        m = CategoryIn(name="Work")
        assert m.name == "Work"

    def test_strips_whitespace(self):
        m = CategoryIn(name="  Work  ")
        assert m.name == "Work"

    def test_rejects_empty_string(self):
        with pytest.raises(ValidationError):
            CategoryIn(name="")

    def test_rejects_whitespace_only(self):
        with pytest.raises(ValidationError):
            CategoryIn(name="   ")


class TestCategoryPatch:
    def test_unspecified_field_keeps_default(self):
        m = CategoryPatch()
        assert m.name is None
        assert "name" not in m.model_fields_set

    def test_explicit_null_rejected(self):
        with pytest.raises(ValidationError):
            CategoryPatch(name=None)

    def test_valid_name(self):
        m = CategoryPatch(name="Personal")
        assert m.name == "Personal"

    def test_strips_whitespace(self):
        m = CategoryPatch(name="  Personal  ")
        assert m.name == "Personal"

    def test_rejects_empty_string(self):
        with pytest.raises(ValidationError):
            CategoryPatch(name="")

    def test_rejects_whitespace_only(self):
        with pytest.raises(ValidationError):
            CategoryPatch(name="   ")


class TestCategoryOut:
    def test_valid_response(self):
        m = CategoryOut(
            id=1,
            name="Work",
            created_at="2026-12-05T10:00:00+09:00",
            updated_at="2026-12-05T10:00:00+09:00",
        )
        assert m.id == 1
        assert m.name == "Work"
        assert m.created_at == "2026-12-05T10:00:00+09:00"
        assert m.updated_at == "2026-12-05T10:00:00+09:00"

    def test_missing_required_field(self):
        with pytest.raises(ValidationError):
            CategoryOut(id=1, name="Work", created_at="2026-12-05T10:00:00+09:00")


class TestTodoIn:
    def test_valid_creation(self):
        m = TodoIn(title="Task")
        assert m.title == "Task"
        assert m.category_id is None
        assert m.priority == "medium"
        assert m.due_at is None
        assert m.done is False

    def test_strips_title_whitespace(self):
        m = TodoIn(title="  Task  ")
        assert m.title == "Task"

    def test_rejects_empty_title(self):
        with pytest.raises(ValidationError):
            TodoIn(title="")

    def test_rejects_whitespace_only_title(self):
        with pytest.raises(ValidationError):
            TodoIn(title="   ")

    def test_rejects_title_over_200(self):
        with pytest.raises(ValidationError):
            TodoIn(title="a" * 201)

    def test_valid_priority(self):
        for p in ("high", "medium", "low"):
            m = TodoIn(title="Task", priority=p)
            assert m.priority == p

    def test_rejects_invalid_priority(self):
        with pytest.raises(ValidationError):
            TodoIn(title="Task", priority="urgent")

    def test_category_id_positive(self):
        m = TodoIn(title="Task", category_id=1)
        assert m.category_id == 1

    def test_category_id_null(self):
        m = TodoIn(title="Task", category_id=None)
        assert m.category_id is None

    def test_rejects_negative_category_id(self):
        with pytest.raises(ValidationError):
            TodoIn(title="Task", category_id=-1)

    def test_rejects_zero_category_id(self):
        with pytest.raises(ValidationError):
            TodoIn(title="Task", category_id=0)

    def test_done_default_false(self):
        m = TodoIn(title="Task")
        assert m.done is False

    def test_done_true(self):
        m = TodoIn(title="Task", done=True)
        assert m.done is True

    def test_rejects_invalid_boolean_done(self):
        with pytest.raises(ValidationError):
            TodoIn(title="Task", done=2)

    def test_due_at_naive_assumed_tokyo(self):
        m = TodoIn(title="Task", due_at="2026-12-05T10:00:00")
        assert m.due_at is not None
        assert m.due_at.tzinfo is not None
        assert m.due_at.isoformat() == "2026-12-05T10:00:00+09:00"

    def test_due_at_aware_converted_to_tokyo(self):
        m = TodoIn(title="Task", due_at="2026-12-05T10:00:00+00:00")
        assert m.due_at is not None
        assert m.due_at.isoformat() == "2026-12-05T19:00:00+09:00"

    def test_due_at_storage_format(self):
        m = TodoIn(title="Task", due_at="2026-12-05T10:30:45+09:00")
        assert m.due_at is not None
        assert m.due_at.isoformat() == "2026-12-05T10:30:45+09:00"

    def test_rejects_invalid_due_at(self):
        with pytest.raises(ValidationError):
            TodoIn(title="Task", due_at="not-a-date")


class TestTodoPatch:
    def test_unspecified_fields(self):
        m = TodoPatch()
        assert "title" not in m.model_fields_set
        assert "category_id" not in m.model_fields_set
        assert "priority" not in m.model_fields_set
        assert "due_at" not in m.model_fields_set
        assert "done" not in m.model_fields_set

    def test_explicit_null_category_id_allowed(self):
        m = TodoPatch(category_id=None)
        assert m.category_id is None
        assert "category_id" in m.model_fields_set

    def test_explicit_null_due_at_allowed(self):
        m = TodoPatch(due_at=None)
        assert m.due_at is None
        assert "due_at" in m.model_fields_set

    def test_rejects_explicit_null_title(self):
        with pytest.raises(ValidationError):
            TodoPatch(title=None)

    def test_rejects_explicit_null_priority(self):
        with pytest.raises(ValidationError):
            TodoPatch(priority=None)

    def test_rejects_explicit_null_done(self):
        with pytest.raises(ValidationError):
            TodoPatch(done=None)

    def test_valid_title(self):
        m = TodoPatch(title="New Title")
        assert m.title == "New Title"

    def test_strips_title_whitespace(self):
        m = TodoPatch(title="  New Title  ")
        assert m.title == "New Title"

    def test_rejects_empty_title(self):
        with pytest.raises(ValidationError):
            TodoPatch(title="")

    def test_rejects_title_over_200(self):
        with pytest.raises(ValidationError):
            TodoPatch(title="a" * 201)

    def test_valid_priority(self):
        m = TodoPatch(priority="high")
        assert m.priority == "high"

    def test_rejects_invalid_priority(self):
        with pytest.raises(ValidationError):
            TodoPatch(priority="urgent")

    def test_category_id_positive(self):
        m = TodoPatch(category_id=1)
        assert m.category_id == 1

    def test_rejects_negative_category_id(self):
        with pytest.raises(ValidationError):
            TodoPatch(category_id=-1)

    def test_rejects_zero_category_id(self):
        with pytest.raises(ValidationError):
            TodoPatch(category_id=0)

    def test_done_true(self):
        m = TodoPatch(done=True)
        assert m.done is True

    def test_done_false(self):
        m = TodoPatch(done=False)
        assert m.done is False

    def test_rejects_invalid_boolean_done(self):
        with pytest.raises(ValidationError):
            TodoPatch(done=2)


class TestTodoOut:
    def test_valid_response(self):
        m = TodoOut(
            id=1,
            title="Task",
            category_id=1,
            priority="high",
            due_at="2026-12-05T10:00:00+09:00",
            done=False,
            created_at="2026-12-05T10:00:00+09:00",
            updated_at="2026-12-05T10:00:00+09:00",
        )
        assert m.id == 1
        assert m.title == "Task"
        assert m.category_id == 1
        assert m.priority == "high"
        assert m.due_at is not None
        assert m.done is False
        assert m.created_at == "2026-12-05T10:00:00+09:00"
        assert m.updated_at == "2026-12-05T10:00:00+09:00"

    def test_missing_required_field(self):
        with pytest.raises(ValidationError):
            TodoOut(
                id=1,
                title="Task",
                category_id=1,
                priority="high",
                due_at=None,
                done=False,
                created_at="2026-12-05T10:00:00+09:00",
            )
