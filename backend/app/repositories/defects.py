"""Defect persistence."""
import sqlite3
from typing import Any

from app.repositories.common import fetch_page, set_key, update_row

_UPDATABLE = frozenset({"title", "description", "severity", "status", "execution_id", "assigned_to"})
_COLUMNS = (
    "d.id, d.def_key, d.title, d.description, d.severity, d.status, d.execution_id, d.reported_by,"
    " d.assigned_to, d.created_at, d.updated_at"
)


def insert(conn: sqlite3.Connection, data: dict[str, Any], user_id: int, now: str) -> int:
    """Insert an Open defect and derive its DEF key."""
    cur = conn.execute(
        "INSERT INTO defects (def_key, title, description, severity, status, execution_id, reported_by,"
        " assigned_to, created_at, updated_at) VALUES ('pending', ?, ?, ?, 'Open', ?, ?, ?, ?, ?)",
        [
            data["title"], data["description"], data["severity"], data.get("execution_id"),
            user_id, data.get("assigned_to"), now, now,
        ],
    )
    row_id = int(cur.lastrowid)
    set_key(conn, "defects", "def_key", "DEF", row_id)
    return row_id


def get(conn: sqlite3.Connection, defect_id: int) -> sqlite3.Row | None:
    """Fetch a defect."""
    return conn.execute(f"SELECT {_COLUMNS} FROM defects d WHERE d.id = ?", [defect_id]).fetchone()


def list_page(
    conn: sqlite3.Connection,
    status: str | None,
    severity: str | None,
    assigned_to: int | None,
    execution_id: int | None,
    limit: int,
    offset: int,
) -> tuple[list[sqlite3.Row], int]:
    """Filtered page of defects."""
    where: list[str] = []
    params: list[Any] = []
    for clause, value in (
        ("d.status = ?", status),
        ("d.severity = ?", severity),
        ("d.assigned_to = ?", assigned_to),
        ("d.execution_id = ?", execution_id),
    ):
        if value is not None:
            where.append(clause)
            params.append(value)
    return fetch_page(conn, "defects d", _COLUMNS, where, params, "d.id", limit, offset)


def update(conn: sqlite3.Connection, defect_id: int, fields: dict[str, Any], now: str) -> None:
    """Update allow-listed columns."""
    update_row(conn, "defects", _UPDATABLE, defect_id, fields, now)


def delete(conn: sqlite3.Connection, defect_id: int) -> None:
    """Delete a defect."""
    conn.execute("DELETE FROM defects WHERE id = ?", [defect_id])
