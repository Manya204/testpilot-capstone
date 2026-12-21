"""Execution persistence."""
import sqlite3
from typing import Any

from app.repositories.common import fetch_page

_COLUMNS = "e.id, e.test_case_id, e.executed_by, e.result, e.environment, e.build_version, e.notes, e.executed_at"


def insert(conn: sqlite3.Connection, tc_id: int, user_id: int, data: dict[str, Any], now: str) -> int:
    """Record an execution."""
    cur = conn.execute(
        "INSERT INTO test_executions (test_case_id, executed_by, result, environment, build_version, notes,"
        " executed_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
        [tc_id, user_id, data["result"], data["environment"], data["build_version"], data["notes"], now],
    )
    return int(cur.lastrowid)


def get(conn: sqlite3.Connection, exec_id: int) -> sqlite3.Row | None:
    """Fetch an execution."""
    return conn.execute(f"SELECT {_COLUMNS} FROM test_executions e WHERE e.id = ?", [exec_id]).fetchone()


def list_page(
    conn: sqlite3.Connection,
    test_case_id: int | None,
    result: str | None,
    executed_by: int | None,
    from_ts: str | None,
    to_ts: str | None,
    limit: int,
    offset: int,
) -> tuple[list[sqlite3.Row], int]:
    """Filtered page of executions, newest first."""
    where: list[str] = []
    params: list[Any] = []
    for clause, value in (
        ("e.test_case_id = ?", test_case_id),
        ("e.result = ?", result),
        ("e.executed_by = ?", executed_by),
        ("e.executed_at >= ?", from_ts),
        ("e.executed_at <= ?", to_ts),
    ):
        if value is not None:
            where.append(clause)
            params.append(value)
    return fetch_page(
        conn, "test_executions e", _COLUMNS, where, params, "e.executed_at DESC, e.id DESC", limit, offset
    )


def delete(conn: sqlite3.Connection, exec_id: int) -> None:
    """Delete an execution."""
    conn.execute("DELETE FROM test_executions WHERE id = ?", [exec_id])


def defects_for(conn: sqlite3.Connection, exec_id: int) -> list[sqlite3.Row]:
    """Defects raised from an execution."""
    return conn.execute(
        "SELECT id, def_key, title, status FROM defects WHERE execution_id = ? ORDER BY id", [exec_id]
    ).fetchall()
