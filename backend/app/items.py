import os
import sqlite3

from fastapi import FastAPI, HTTPException, Request
from fastapi.exception_handlers import (
    http_exception_handler,
    request_validation_exception_handler,
)
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, PlainTextResponse
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException as StarletteHTTPException

from .categories import router as categories_router
from .todos import router as todos_router
from .events import router as events_router
from .dashboard import router as dashboard_router
from .db import MIGRATION_NAME

app = FastAPI()

DB_PATH = os.environ.get("ITEM_DB", "items.db")


app.include_router(categories_router)
app.include_router(todos_router)
app.include_router(events_router)
app.include_router(dashboard_router)

NEW_API_PREFIXES = ("/api/categories", "/api/todos", "/api/events", "/api/dashboard")

_HTTP_ERROR_CODES = {
    400: "validation_error",
    404: "not_found",
    405: "method_not_allowed",
    409: "conflict",
}


def _is_new_api(path: str) -> bool:
    return any(path == p or path.startswith(p + "/") for p in NEW_API_PREFIXES)


@app.exception_handler(RequestValidationError)
async def _validation_error_handler(request: Request, exc: RequestValidationError):
    if _is_new_api(request.url.path):
        return JSONResponse(
            status_code=400,
            content={"error": {"code": "validation_error", "message": "validation error"}},
        )
    return await request_validation_exception_handler(request, exc)


@app.exception_handler(StarletteHTTPException)
async def _http_error_handler(request: Request, exc: StarletteHTTPException):
    if _is_new_api(request.url.path):
        if exc.status_code >= 500:
            code = "internal_error"
            message = "internal server error"
        else:
            code = _HTTP_ERROR_CODES.get(exc.status_code, "error")
            message = str(exc.detail) if exc.detail is not None else "error"
        return JSONResponse(
            status_code=exc.status_code,
            content={"error": {"code": code, "message": message}},
            headers=exc.headers,
        )
    return await http_exception_handler(request, exc)


@app.exception_handler(Exception)
async def _unhandled_error_handler(request: Request, exc: Exception):
    if _is_new_api(request.url.path):
        return JSONResponse(
            status_code=500,
            content={"error": {"code": "internal_error", "message": "internal server error"}},
        )
    return PlainTextResponse("Internal Server Error", status_code=500)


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
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS _migration_log (
            migration_name TEXT PRIMARY KEY,
            completed_at TEXT NOT NULL
        )
        """
    )
    conn.commit()
    return conn


def _migration_done(conn: sqlite3.Connection) -> bool:
    """True once the one-shot items->todos migration has completed."""
    return conn.execute(
        "SELECT 1 FROM _migration_log WHERE migration_name = ?",
        (MIGRATION_NAME,),
    ).fetchone() is not None


_READONLY_DETAIL = "items API is read-only after migration; use /api/todos instead"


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
        conn.execute("BEGIN IMMEDIATE")
        try:
            if _migration_done(conn):
                raise HTTPException(status_code=405, detail=_READONLY_DETAIL)
            cur = conn.execute(
                "INSERT INTO items (title, done) VALUES (?, ?)",
                (item.title, int(item.done)),
            )
            conn.commit()
            row = conn.execute(
                "SELECT id, title, done FROM items WHERE id = ?", (cur.lastrowid,)
            ).fetchone()
            return row_to_item(row)
        except HTTPException:
            conn.rollback()
            raise
        except BaseException:
            conn.rollback()
            raise
    finally:
        conn.close()


@app.patch("/api/items/{item_id}")
def patch_item(item_id: int, patch: ItemPatch):
    conn = get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        try:
            if _migration_done(conn):
                raise HTTPException(status_code=405, detail=_READONLY_DETAIL)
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
        except HTTPException:
            conn.rollback()
            raise
        except BaseException:
            conn.rollback()
            raise
    finally:
        conn.close()


@app.delete("/api/items/{item_id}", status_code=204)
def delete_item(item_id: int):
    conn = get_db()
    try:
        conn.execute("BEGIN IMMEDIATE")
        try:
            if _migration_done(conn):
                raise HTTPException(status_code=405, detail=_READONLY_DETAIL)
            cur = conn.execute("DELETE FROM items WHERE id = ?", (item_id,))
            conn.commit()
            if cur.rowcount == 0:
                raise HTTPException(status_code=404, detail="item not found")
            return None
        except HTTPException:
            conn.rollback()
            raise
        except BaseException:
            conn.rollback()
            raise
    finally:
        conn.close()
