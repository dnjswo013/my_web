from datetime import date, datetime
from typing import Literal
from zoneinfo import ZoneInfo

from pydantic import BaseModel, StrictBool, field_validator, model_validator, ValidationInfo

TZ = ZoneInfo("Asia/Tokyo")


def _parse_event_datetime(v: str) -> datetime:
    """Parse an ISO datetime for timed events; reject date-only input."""
    try:
        date.fromisoformat(v)
    except ValueError:
        pass
    else:
        raise ValueError("timed events require a full datetime, not a date")
    try:
        dt = datetime.fromisoformat(v)
    except ValueError:
        raise ValueError("must be a valid ISO datetime")
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=TZ)
    else:
        dt = dt.astimezone(TZ)
    return dt


class CategoryIn(BaseModel):
    name: str

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("name must not be empty")
        return v


class CategoryPatch(BaseModel):
    name: str | None = None

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str | None) -> str | None:
        if v is None:
            raise ValueError("name cannot be explicitly null")
        v = v.strip()
        if not v:
            raise ValueError("name must not be empty")
        return v


class CategoryOut(BaseModel):
    id: int
    name: str
    created_at: str
    updated_at: str


class TodoIn(BaseModel):
    title: str
    category_id: int | None = None
    priority: Literal["high", "medium", "low"] = "medium"
    due_at: datetime | None = None
    done: bool = False

    @field_validator("title")
    @classmethod
    def validate_title(cls, v: str) -> str:
        v = v.strip()
        if not (1 <= len(v) <= 200):
            raise ValueError("title must be 1-200 characters")
        return v

    @field_validator("category_id")
    @classmethod
    def validate_category_id(cls, v: int | None) -> int | None:
        if v is not None and v < 1:
            raise ValueError("category_id must be a positive integer")
        return v

    @field_validator("due_at")
    @classmethod
    def validate_due_at(cls, v: datetime | None) -> datetime | None:
        if v is None:
            return v
        if v.tzinfo is None:
            return v.replace(tzinfo=TZ)
        return v.astimezone(TZ)


class TodoPatch(BaseModel):
    title: str | None = None
    category_id: int | None = None
    priority: Literal["high", "medium", "low"] | None = None
    due_at: datetime | None = None
    done: bool | None = None

    @field_validator("title")
    @classmethod
    def validate_title(cls, v: str | None) -> str | None:
        if v is None:
            raise ValueError("title cannot be explicitly null")
        v = v.strip()
        if not (1 <= len(v) <= 200):
            raise ValueError("title must be 1-200 characters")
        return v

    @field_validator("category_id")
    @classmethod
    def validate_category_id(cls, v: int | None) -> int | None:
        if v is not None and v < 1:
            raise ValueError("category_id must be a positive integer")
        return v

    @field_validator("priority")
    @classmethod
    def validate_priority(cls, v: Literal["high", "medium", "low"] | None) -> Literal["high", "medium", "low"] | None:
        if v is None:
            raise ValueError("priority cannot be explicitly null")
        return v

    @field_validator("due_at")
    @classmethod
    def validate_due_at(cls, v: datetime | None) -> datetime | None:
        if v is None:
            return v
        if v.tzinfo is None:
            return v.replace(tzinfo=TZ)
        return v.astimezone(TZ)

    @field_validator("done")
    @classmethod
    def validate_done(cls, v: bool | None) -> bool | None:
        if v is None:
            raise ValueError("done cannot be explicitly null")
        return v


class TodoOut(BaseModel):
    id: int
    title: str
    category_id: int | None
    priority: str
    due_at: datetime | None
    done: bool
    created_at: str
    updated_at: str


class EventIn(BaseModel):
    title: str
    category_id: int | None = None
    priority: Literal["high", "medium", "low"] = "medium"
    notes: str = ""
    all_day: StrictBool
    start_at: str
    end_at: str | None = None

    @field_validator("title")
    @classmethod
    def validate_title(cls, v: str) -> str:
        v = v.strip()
        if not (1 <= len(v) <= 200):
            raise ValueError("title must be 1-200 characters")
        return v

    @field_validator("category_id")
    @classmethod
    def validate_category_id(cls, v: int | None) -> int | None:
        if v is not None and v < 1:
            raise ValueError("category_id must be a positive integer")
        return v

    @field_validator("start_at")
    @classmethod
    def validate_start_at(cls, v: str, info: ValidationInfo) -> str:
        if info.data.get("all_day"):
            if len(v) != 10:
                raise ValueError("all-day start_at must be YYYY-MM-DD")
            try:
                return date.fromisoformat(v).isoformat()
            except ValueError:
                raise ValueError("all-day start_at must be YYYY-MM-DD")
        return _parse_event_datetime(v).isoformat(timespec="seconds")

    @field_validator("end_at")
    @classmethod
    def validate_end_at(cls, v: str | None, info: ValidationInfo) -> str | None:
        if info.data.get("all_day"):
            if v is not None:
                raise ValueError("end_at must be null for all-day events")
            return None
        if v is None:
            raise ValueError("end_at is required for timed events")
        return _parse_event_datetime(v).isoformat(timespec="seconds")

    @model_validator(mode="after")
    def validate_time_range(self) -> "EventIn":
        if not self.all_day:
            if self.end_at is None:
                raise ValueError("end_at is required for timed events")
            start = datetime.fromisoformat(self.start_at)
            end = datetime.fromisoformat(self.end_at)
            if start > end:
                raise ValueError("start_at must not be later than end_at")
        return self


class EventPatch(BaseModel):
    title: str | None = None
    category_id: int | None = None
    priority: Literal["high", "medium", "low"] | None = None
    notes: str | None = None
    all_day: StrictBool | None = None
    start_at: str | None = None
    end_at: str | None = None

    @field_validator("title")
    @classmethod
    def validate_title(cls, v: str | None) -> str | None:
        if v is None:
            return v
        v = v.strip()
        if not (1 <= len(v) <= 200):
            raise ValueError("title must be 1-200 characters")
        return v

    @field_validator("category_id")
    @classmethod
    def validate_category_id(cls, v: int | None) -> int | None:
        if v is not None and v < 1:
            raise ValueError("category_id must be a positive integer")
        return v

    @field_validator("start_at")
    @classmethod
    def validate_start_at(cls, v: str | None) -> str | None:
        if v is None:
            return v
        try:
            return date.fromisoformat(v).isoformat()
        except ValueError:
            pass
        return _parse_event_datetime(v).isoformat(timespec="seconds")

    @field_validator("end_at")
    @classmethod
    def validate_end_at(cls, v: str | None) -> str | None:
        if v is None:
            return v
        return _parse_event_datetime(v).isoformat(timespec="seconds")

    def merge_with(self, existing: dict) -> EventIn:
        """Merge this patch into existing event data and re-validate as EventIn.

        Unspecified fields (not in model_fields_set) keep the existing value;
        explicit nulls override the existing value. An explicit notes null
        normalizes to an empty string (notes clearing).
        """
        all_day = existing["all_day"]
        if isinstance(all_day, bool):
            pass
        elif all_day in (0, 1):
            all_day = bool(all_day)
        else:
            raise ValueError("existing all_day must be a boolean or 0/1")
        data = {
            "title": existing["title"],
            "category_id": existing["category_id"],
            "priority": existing["priority"],
            "notes": existing["notes"],
            "all_day": all_day,
            "start_at": existing["start_at"],
            "end_at": existing["end_at"],
        }
        patch = self.model_dump(exclude_unset=True)
        if "notes" in patch and patch["notes"] is None:
            patch["notes"] = ""
        data.update(patch)
        return EventIn(**data)


class EventOut(BaseModel):
    id: int
    title: str
    category_id: int | None
    priority: str
    notes: str
    all_day: bool
    start_at: str
    end_at: str | None
    created_at: str
    updated_at: str
