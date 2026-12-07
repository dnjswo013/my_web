from datetime import date, datetime, time
from typing import Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, HTTPException, Query

from .db import get_db, _now
from .models import EventIn, EventPatch, EventOut

router = APIRouter(prefix="/api/events", tags=["events"])
TOKYO = ZoneInfo("Asia/Tokyo")


def _row(r):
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


def _cat_ok(conn, cid):
    if conn.execute("SELECT 1 FROM categories WHERE id = ?", (cid,)).fetchone() is None:
        raise HTTPException(status_code=404, detail="category not found")


def _query_bound(value: str, is_end: bool) -> str:
    """Normalize a search boundary to a Tokyo ISO datetime string.

    Date-only input expands to the start or end of that day in Tokyo time so
    it can be compared lexicographically with stored event boundaries.
    """
    try:
        d = date.fromisoformat(value)
    except ValueError:
        d = None
    if d is not None:
        t = time(23, 59, 59) if is_end else time.min
        return datetime.combine(d, t).replace(tzinfo=TOKYO).isoformat(timespec="seconds")
    raw = value[:-1] + "+00:00" if value.endswith("Z") else value
    try:
        dt = datetime.fromisoformat(raw)
    except ValueError:
        raise HTTPException(status_code=400, detail="invalid search boundary")
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=TOKYO)
    else:
        dt = dt.astimezone(TOKYO)
    return dt.isoformat(timespec="seconds")


@router.get("", response_model=list[EventOut])
def list_events(
    category_id: int | None = Query(None),
    priority: Literal["high", "medium", "low"] | None = Query(None),
    q: str | None = Query(None),
    start: str | None = Query(None),
    end: str | None = Query(None),
):
    conn = get_db()
    try:
        if category_id is not None:
            _cat_ok(conn, category_id)
        conds, params = [], []
        if category_id is not None:
            conds.append("category_id = ?")
            params.append(category_id)
        if priority is not None:
            conds.append("priority = ?")
            params.append(priority)
        if q is not None:
            # Design 14-03-B (api-ui.md): q searches title OR notes.
            conds.append("(title LIKE ? OR notes LIKE ?)")
            params.extend([f"%{q}%", f"%{q}%"])
        if start is not None or end is not None:
            s = _query_bound(start, False) if start is not None else None
            e = _query_bound(end, True) if end is not None else None
            if s is not None and e is not None and s > e:
                raise HTTPException(status_code=400, detail="start must not be later than end")
            if s is not None:
                conds.append("COALESCE(end_at, start_at || 'T23:59:59+09:00') >= ?")
                params.append(s)
            if e is not None:
                conds.append("(CASE WHEN all_day = 1 THEN start_at || 'T00:00:00+09:00' ELSE start_at END) <= ?")
                params.append(e)
        sql = (
            "SELECT id, title, category_id, priority, notes, all_day, "
            "start_at, end_at, created_at, updated_at FROM events"
        )
        if conds:
            sql += " WHERE " + " AND ".join(conds)
        sql += " ORDER BY start_at, id"
        return [_row(r) for r in conn.execute(sql, params).fetchall()]
    finally:
        conn.close()


@router.post("", response_model=EventOut, status_code=201)
def create_event(body: EventIn):
    conn = get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        try:
            if body.category_id is not None:
                _cat_ok(conn, body.category_id)
            ts = _now()
            cur = conn.execute(
                "INSERT INTO events (title, category_id, priority, notes, all_day, start_at, end_at, created_at, updated_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (
                    body.title,
                    body.category_id,
                    body.priority,
                    body.notes,
                    int(body.all_day),
                    body.start_at,
                    body.end_at,
                    ts,
                    ts,
                ),
            )
            row = conn.execute(
                "SELECT id, title, category_id, priority, notes, all_day, start_at, end_at, created_at, updated_at "
                "FROM events WHERE id = ?",
                (cur.lastrowid,),
            ).fetchone()
            conn.commit()
        except HTTPException:
            conn.rollback()
            raise
        except BaseException:
            conn.rollback()
            raise
        return _row(row)
    finally:
        conn.close()


@router.patch("/{event_id}", response_model=EventOut)
def patch_event(event_id: int, patch: EventPatch):
    conn = get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        try:
            row = conn.execute(
                "SELECT id, title, category_id, priority, notes, all_day, start_at, end_at, created_at, updated_at "
                "FROM events WHERE id = ?",
                (event_id,),
            ).fetchone()
            if row is None:
                conn.rollback()
                raise HTTPException(status_code=404, detail="event not found")
            existing = {
                "title": row["title"],
                "category_id": row["category_id"],
                "priority": row["priority"],
                "notes": row["notes"],
                "all_day": bool(row["all_day"]),
                "start_at": row["start_at"],
                "end_at": row["end_at"],
            }
            try:
                merged = patch.merge_with(existing)
            except ValueError:
                conn.rollback()
                raise HTTPException(status_code=400, detail="invalid event data after merge")
            if merged.category_id is not None:
                _cat_ok(conn, merged.category_id)
            ts = _now()
            conn.execute(
                "UPDATE events SET title = ?, category_id = ?, priority = ?, notes = ?, "
                "all_day = ?, start_at = ?, end_at = ?, updated_at = ? WHERE id = ?",
                (
                    merged.title,
                    merged.category_id,
                    merged.priority,
                    merged.notes,
                    int(merged.all_day),
                    merged.start_at,
                    merged.end_at,
                    ts,
                    event_id,
                ),
            )
            row = conn.execute(
                "SELECT id, title, category_id, priority, notes, all_day, start_at, end_at, created_at, updated_at "
                "FROM events WHERE id = ?",
                (event_id,),
            ).fetchone()
            conn.commit()
        except HTTPException:
            conn.rollback()
            raise
        except BaseException:
            conn.rollback()
            raise
        return _row(row)
    finally:
        conn.close()


@router.delete("/{event_id}", status_code=204)
def delete_event(event_id: int):
    conn = get_db()
    try:
        cur = conn.execute("DELETE FROM events WHERE id = ?", (event_id,))
        conn.commit()
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="event not found")
        return None
    finally:
        conn.close()
