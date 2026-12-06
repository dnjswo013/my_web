import sqlite3
from datetime import date, datetime, time
from typing import Literal
from zoneinfo import ZoneInfo
from fastapi import APIRouter, HTTPException, Query
from .db import get_db, _now
from .models import TodoIn, TodoPatch, TodoOut

router = APIRouter(prefix="/api/todos", tags=["todos"])
TOKYO = ZoneInfo("Asia/Tokyo")

def _row(r):
    return {"id": r["id"], "title": r["title"], "category_id": r["category_id"], "priority": r["priority"], "due_at": r["due_at"], "done": bool(r["done"]), "created_at": r["created_at"], "updated_at": r["updated_at"]}

def _cat_ok(conn, cid):
    if conn.execute("SELECT 1 FROM categories WHERE id = ?", (cid,)).fetchone() is None:
        raise HTTPException(status_code=404, detail="category not found")

def _due_bound(value, is_end):
    try:
        d = date.fromisoformat(value)
    except ValueError:
        d = None
    if d is not None:
        t = time.max if is_end else time.min
        return datetime.combine(d, t).replace(tzinfo=TOKYO).isoformat(timespec="seconds")
    raw = value[:-1] + "+00:00" if value.endswith("Z") else value
    try:
        dt = datetime.fromisoformat(raw)
    except ValueError:
        raise HTTPException(status_code=400, detail="invalid due_at range")
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=TOKYO)
    else:
        dt = dt.astimezone(TOKYO)
    return dt.isoformat(timespec="seconds")

@router.get("", response_model=list[TodoOut])
def list_todos(category_id: int | None = Query(None), priority: Literal["high", "medium", "low"] | None = Query(None), done: Literal["0", "1", "all"] = Query("all"), q: str | None = Query(None), due_at_from: str | None = Query(None), due_at_to: str | None = Query(None)):
    conn = get_db()
    try:
        if category_id is not None:
            _cat_ok(conn, category_id)
        due_from = _due_bound(due_at_from, False) if due_at_from is not None else None
        due_to = _due_bound(due_at_to, True) if due_at_to is not None else None
        if due_from is not None and due_to is not None and due_from > due_to:
            raise HTTPException(status_code=400, detail="due_at_from must not be after due_at_to")
        conds, params = [], []
        if category_id is not None:
            conds.append("category_id = ?"); params.append(category_id)
        if priority is not None:
            conds.append("priority = ?"); params.append(priority)
        if done in ("0", "1"):
            conds.append("done = ?"); params.append(int(done))
        if q is not None:
            conds.append("title LIKE ?"); params.append(f"%{q}%")
        if due_from is not None:
            conds.append("due_at >= ?"); params.append(due_from)
        if due_to is not None:
            conds.append("due_at <= ?"); params.append(due_to)
        sql = "SELECT id, title, category_id, priority, due_at, done, created_at, updated_at FROM todos"
        if conds:
            sql += " WHERE " + " AND ".join(conds)
        sql += " ORDER BY id"
        return [_row(r) for r in conn.execute(sql, params).fetchall()]
    finally:
        conn.close()

@router.post("", response_model=TodoOut, status_code=201)
def create_todo(body: TodoIn):
    conn = get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        try:
            if body.category_id is not None:
                _cat_ok(conn, body.category_id)
            ts = _now()
            due = body.due_at.isoformat(timespec="seconds") if body.due_at is not None else None
            cur = conn.execute("INSERT INTO todos (title, category_id, priority, due_at, done, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)", (body.title, body.category_id, body.priority, due, int(body.done), ts, ts))
            row = conn.execute("SELECT id, title, category_id, priority, due_at, done, created_at, updated_at FROM todos WHERE id = ?", (cur.lastrowid,)).fetchone()
            conn.commit()
        except HTTPException:
            conn.rollback(); raise
        except BaseException:
            conn.rollback(); raise
        return _row(row)
    finally:
        conn.close()

@router.patch("/{todo_id}", response_model=TodoOut)
def patch_todo(todo_id: int, patch: TodoPatch):
    conn = get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        try:
            row = conn.execute("SELECT id, title, category_id, priority, due_at, done, created_at, updated_at FROM todos WHERE id = ?", (todo_id,)).fetchone()
            if row is None:
                conn.rollback(); raise HTTPException(status_code=404, detail="todo not found")
            fs = patch.model_fields_set
            title, cid, prio, due, done = row["title"], row["category_id"], row["priority"], row["due_at"], row["done"]
            if "title" in fs: title = patch.title
            if "category_id" in fs:
                cid = patch.category_id
                if cid is not None: _cat_ok(conn, cid)
            if "priority" in fs: prio = patch.priority
            if "due_at" in fs: due = patch.due_at.isoformat(timespec="seconds") if patch.due_at is not None else None
            if "done" in fs: done = int(patch.done)
            ts = _now()
            conn.execute("UPDATE todos SET title = ?, category_id = ?, priority = ?, due_at = ?, done = ?, updated_at = ? WHERE id = ?", (title, cid, prio, due, done, ts, todo_id))
            row = conn.execute("SELECT id, title, category_id, priority, due_at, done, created_at, updated_at FROM todos WHERE id = ?", (todo_id,)).fetchone()
            conn.commit()
        except HTTPException:
            conn.rollback(); raise
        except BaseException:
            conn.rollback(); raise
        return _row(row)
    finally:
        conn.close()

@router.delete("/{todo_id}", status_code=204)
def delete_todo(todo_id: int):
    conn = get_db()
    try:
        cur = conn.execute("DELETE FROM todos WHERE id = ?", (todo_id,))
        conn.commit()
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="todo not found")
        return None
    finally:
        conn.close()
