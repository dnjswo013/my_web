from datetime import date, datetime, time
from zoneinfo import ZoneInfo

from fastapi import APIRouter
from pydantic import BaseModel

from .db import get_db
from .models import EventOut, TodoOut

router = APIRouter(prefix="/api/dashboard", tags=["dashboard"])
TOKYO = ZoneInfo("Asia/Tokyo")


class PriorityCounts(BaseModel):
    high: int
    medium: int
    low: int


class DashboardOut(BaseModel):
    date: str
    today_events: list[EventOut]
    pending_todos: list[TodoOut]
    priority_counts: PriorityCounts


def _today() -> date:
    return datetime.now(TOKYO).date()


def _event_row(r):
    return {
        "id": r["id"],
        "title": r["title"],
        "category_id": r["category_id"],
        "priority": r["priority"],
        "notes": r["notes"],
        "all_day": bool(r["all_day"]),
        "start_at": r["start_at"],
        "end_at": r["end_at"],
        "created_at": r["created_at"],
        "updated_at": r["updated_at"],
    }


def _todo_row(r):
    return {
        "id": r["id"],
        "title": r["title"],
        "category_id": r["category_id"],
        "priority": r["priority"],
        "due_at": r["due_at"],
        "done": bool(r["done"]),
        "created_at": r["created_at"],
        "updated_at": r["updated_at"],
    }


@router.get("", response_model=DashboardOut)
def get_dashboard():
    today = _today()
    day_start = datetime.combine(today, time.min).replace(tzinfo=TOKYO).isoformat(timespec="seconds")
    day_end = datetime.combine(today, time(23, 59, 59)).replace(tzinfo=TOKYO).isoformat(timespec="seconds")

    conn = get_db()
    try:
        conn.execute("BEGIN")
        try:
            events_sql = (
                "SELECT id, title, category_id, priority, notes, all_day, "
                "start_at, end_at, created_at, updated_at FROM events "
                "WHERE COALESCE(end_at, start_at || 'T23:59:59+09:00') >= ? "
                "AND (CASE WHEN all_day = 1 THEN start_at || 'T00:00:00+09:00' ELSE start_at END) <= ? "
                "ORDER BY (CASE WHEN all_day = 1 THEN start_at || 'T00:00:00+09:00' ELSE start_at END), id"
            )
            events = [_event_row(r) for r in conn.execute(events_sql, (day_start, day_end)).fetchall()]

            todos_sql = (
                "SELECT id, title, category_id, priority, due_at, done, "
                "created_at, updated_at FROM todos WHERE done = 0 "
                "ORDER BY CASE priority WHEN 'high' THEN 0 WHEN 'medium' THEN 1 WHEN 'low' THEN 2 END, "
                "(due_at IS NULL), due_at, id"
            )
            todos = [_todo_row(r) for r in conn.execute(todos_sql).fetchall()]

            counts = {"high": 0, "medium": 0, "low": 0}
            for t in todos:
                counts[t["priority"]] += 1

            return {
                "date": today.isoformat(),
                "today_events": events,
                "pending_todos": todos,
                "priority_counts": counts,
            }
        except BaseException:
            conn.execute("ROLLBACK")
            raise
    finally:
        conn.close()
