import os
import sqlite3

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

app = FastAPI()

DB_PATH = os.environ.get("ITEM_DB", "items.db")


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            done INTEGER NOT NULL DEFAULT 0
        )
        """
    )
    conn.commit()
    return conn


class ItemIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    done: bool = False


class ItemPatch(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    done: bool | None = None


def row_to_item(row: sqlite3.Row) -> dict:
    return {"id": row["id"], "title": row["title"], "done": bool(row["done"])}


@app.get("/api/items")
def list_items():
    conn = get_db()
    try:
        rows = conn.execute("SELECT id, title, done FROM items ORDER BY id").fetchall()
        return [row_to_item(r) for r in rows]
    finally:
        conn.close()


@app.post("/api/items", status_code=201)
def create_item(item: ItemIn):
    conn = get_db()
    try:
        cur = conn.execute(
            "INSERT INTO items (title, done) VALUES (?, ?)",
            (item.title, int(item.done)),
        )
        conn.commit()
        row = conn.execute(
            "SELECT id, title, done FROM items WHERE id = ?", (cur.lastrowid,)
        ).fetchone()
        return row_to_item(row)
    finally:
        conn.close()


@app.patch("/api/items/{item_id}")
def patch_item(item_id: int, patch: ItemPatch):
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT id, title, done FROM items WHERE id = ?", (item_id,)
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="item not found")
        title = patch.title if patch.title is not None else row["title"]
        done = int(patch.done) if patch.done is not None else row["done"]
        conn.execute(
            "UPDATE items SET title = ?, done = ? WHERE id = ?",
            (title, done, item_id),
        )
        conn.commit()
        row = conn.execute(
            "SELECT id, title, done FROM items WHERE id = ?", (item_id,)
        ).fetchone()
        return row_to_item(row)
    finally:
        conn.close()


@app.delete("/api/items/{item_id}", status_code=204)
def delete_item(item_id: int):
    conn = get_db()
    try:
        cur = conn.execute("DELETE FROM items WHERE id = ?", (item_id,))
        conn.commit()
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="item not found")
        return None
    finally:
        conn.close()
