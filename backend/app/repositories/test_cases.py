"""Test case persistence."""
import sqlite3
from typing import Any

from app.repositories.common import fetch_page, like_pattern, set_key, update_row

_UPDATABLE = frozenset({"title", "preconditions", "steps", "expected_result", "priority", "status"})
_COLUMNS = (
    "t.id, t.tc_key, t.title, t.preconditions, t.steps, t.expected_result, t.priority, t.status,"
    " t.created_by, t.created_at, t.updated_at"
)


def insert(conn: sqlite3.Connection, data: dict[str, Any], user_id: int, now: str) -> int:
    """Insert a test case and derive its TC key."""
    cur = conn.execute(
        "INSERT INTO test_cases (tc_key, title, preconditions, steps, expected_result, priority, status,"
        " created_by, created_at, updated_at) VALUES ('pending', ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [
            data["title"], data["preconditions"], data["steps"], data["expected_result"],
            data["priority"], data["status"], user_id, now, now,
        ],
    )
    row_id = int(cur.lastrowid)
    set_key(conn, "test_cases", "tc_key", "TC", row_id)
    return row_id


def get(conn: sqlite3.Connection, tc_id: int) -> sqlite3.Row | None:
    """Fetch a test case."""
    return conn.execute(f"SELECT {_COLUMNS} FROM test_cases t WHERE t.id = ?", [tc_id]).fetchone()


def list_page(
    conn: sqlite3.Connection,
    status: str | None,
    priority: str | None,
    requirement_id: int | None,
    q: str | None,
    limit: int,
    offset: int,
) -> tuple[list[sqlite3.Row], int]:
    """Filtered page of test cases."""
    where: list[str] = []
    params: list[Any] = []
    if status:
        where.append("t.status = ?")
        params.append(status)
    if priority:
        where.append("t.priority = ?")
        params.append(priority)
    if requirement_id is not None:
        where.append(
            "EXISTS (SELECT 1 FROM requirement_test_cases l WHERE l.test_case_id = t.id AND l.requirement_id = ?)"
        )
        params.append(requirement_id)
    if q:
        where.append("(t.title LIKE ? ESCAPE '\\' OR t.tc_key LIKE ? ESCAPE '\\')")
        params.extend([like_pattern(q)] * 2)
    return fetch_page(conn, "test_cases t", _COLUMNS, where, params, "t.id", limit, offset)


def update(conn: sqlite3.Connection, tc_id: int, fields: dict[str, Any], now: str) -> None:
    """Update allow-listed columns."""
    update_row(conn, "test_cases", _UPDATABLE, tc_id, fields, now)


def delete(conn: sqlite3.Connection, tc_id: int) -> None:
    """Delete a test case."""
    conn.execute("DELETE FROM test_cases WHERE id = ?", [tc_id])


def requirements_for(conn: sqlite3.Connection, tc_id: int) -> list[sqlite3.Row]:
    """Requirements linked to a test case."""
    return conn.execute(
        "SELECT r.id, r.req_key, r.title FROM requirements r"
        " JOIN requirement_test_cases l ON l.requirement_id = r.id WHERE l.test_case_id = ? ORDER BY r.id",
        [tc_id],
    ).fetchall()


def latest_execution(conn: sqlite3.Connection, tc_id: int) -> sqlite3.Row | None:
    """Most recent execution of a test case."""
    return conn.execute(
        "SELECT id, result, executed_at FROM test_executions WHERE test_case_id = ?"
        " ORDER BY executed_at DESC, id DESC LIMIT 1",
        [tc_id],
    ).fetchone()


def execution_count(conn: sqlite3.Connection, tc_id: int) -> int:
    """Executions recorded for a test case."""
    return conn.execute("SELECT COUNT(*) FROM test_executions WHERE test_case_id = ?", [tc_id]).fetchone()[0]


def link_count(conn: sqlite3.Connection, tc_id: int) -> int:
    """Requirement links of a test case."""
    return conn.execute(
        "SELECT COUNT(*) FROM requirement_test_cases WHERE test_case_id = ?", [tc_id]
    ).fetchone()[0]


def existing_requirement_ids(conn: sqlite3.Connection, ids: list[int]) -> set[int]:
    """Subset of ids that exist as requirements."""
    if not ids:
        return set()
    marks = ",".join("?" for _ in ids)
    rows = conn.execute(f"SELECT id FROM requirements WHERE id IN ({marks})", ids).fetchall()
    return {r["id"] for r in rows}
