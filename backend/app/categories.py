import sqlite3

from fastapi import APIRouter, HTTPException

from .db import get_db, _now
from .models import CategoryIn, CategoryPatch, CategoryOut

router = APIRouter(prefix="/api/categories", tags=["categories"])


def _row_to_category(row) -> dict:
    return {
        "id": row["id"],
        "name": row["name"],
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }


@router.get("", response_model=list[CategoryOut])
def list_categories():
    conn = get_db()
    try:
        rows = conn.execute(
            "SELECT id, name, created_at, updated_at FROM categories ORDER BY id"
        ).fetchall()
        return [_row_to_category(r) for r in rows]
    finally:
        conn.close()


@router.post("", response_model=CategoryOut, status_code=201)
def create_category(body: CategoryIn):
    conn = get_db()
    try:
        ts = _now()
        try:
            cur = conn.execute(
                "INSERT INTO categories (name, created_at, updated_at) VALUES (?, ?, ?)",
                (body.name, ts, ts),
            )
            row = conn.execute(
                "SELECT id, name, created_at, updated_at FROM categories WHERE id = ?",
                (cur.lastrowid,),
            ).fetchone()
            conn.commit()
        except sqlite3.IntegrityError:
            conn.rollback()
            raise HTTPException(status_code=409, detail="category name already exists")
        except BaseException:
            conn.rollback()
            raise
        return _row_to_category(row)
    finally:
        conn.close()


@router.patch("/{category_id}", response_model=CategoryOut)
def patch_category(category_id: int, patch: CategoryPatch):
    conn = get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        try:
            row = conn.execute(
                "SELECT id, name, created_at, updated_at FROM categories WHERE id = ?",
                (category_id,),
            ).fetchone()
            if row is None:
                conn.rollback()
                raise HTTPException(status_code=404, detail="category not found")
            name = patch.name if patch.name is not None else row["name"]
            ts = _now()
            conn.execute(
                "UPDATE categories SET name = ?, updated_at = ? WHERE id = ?",
                (name, ts, category_id),
            )
            row = conn.execute(
                "SELECT id, name, created_at, updated_at FROM categories WHERE id = ?",
                (category_id,),
            ).fetchone()
            conn.commit()
        except HTTPException:
            raise
        except sqlite3.IntegrityError:
            conn.rollback()
            raise HTTPException(status_code=409, detail="category name already exists")
        except BaseException:
            conn.rollback()
            raise
        return _row_to_category(row)
    finally:
        conn.close()


@router.delete("/{category_id}", status_code=204)
def delete_category(category_id: int):
    conn = get_db()
    try:
        cur = conn.execute("DELETE FROM categories WHERE id = ?", (category_id,))
        conn.commit()
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="category not found")
        return None
    finally:
        conn.close()
