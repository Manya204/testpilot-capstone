"""Requirement and requirement↔test-case link persistence."""
import sqlite3
from typing import Any

from app.repositories.common import fetch_page, like_pattern, set_key, update_row

_UPDATABLE = frozenset({"title", "description", "priority", "status"})
_COLUMNS = (
    "r.id, r.req_key, r.title, r.description, r.priority, r.status, r.created_by, r.created_at, r.updated_at,"
    " (SELECT COUNT(*) FROM requirement_test_cases l WHERE l.requirement_id = r.id) AS linked_test_case_count"
)
_LATEST_EXEC = (
    "SELECT id FROM test_executions WHERE test_case_id = t.id ORDER BY executed_at DESC, id DESC LIMIT 1"
)


def _filters(status: str | None, priority: str | None, q: str | None) -> tuple[list[str], list[Any]]:
    where: list[str] = []
    params: list[Any] = []
    if status:
        where.append("r.status = ?")
        params.append(status)
    if priority:
        where.append("r.priority = ?")
        params.append(priority)
    if q:
        where.append("(r.title LIKE ? ESCAPE '\\' OR r.description LIKE ? ESCAPE '\\' OR r.req_key LIKE ? ESCAPE '\\')")
        params.extend([like_pattern(q)] * 3)
    return where, params


def insert(conn: sqlite3.Connection, data: dict[str, Any], user_id: int, now: str) -> int:
    """Insert a requirement, then derive its REQ key in the same transaction."""
    cur = conn.execute(
        "INSERT INTO requirements (req_key, title, description, priority, status, created_by, created_at, updated_at)"
        " VALUES ('pending', ?, ?, ?, ?, ?, ?, ?)",
        [data["title"], data["description"], data["priority"], data["status"], user_id, now, now],
    )
    row_id = int(cur.lastrowid)
    set_key(conn, "requirements", "req_key", "REQ", row_id)
    return row_id


def get(conn: sqlite3.Connection, req_id: int) -> sqlite3.Row | None:
    """Fetch a requirement with its linked-test-case count."""
    return conn.execute(f"SELECT {_COLUMNS} FROM requirements r WHERE r.id = ?", [req_id]).fetchone()


def list_page(
    conn: sqlite3.Connection,
    status: str | None,
    priority: str | None,
    q: str | None,
    limit: int,
    offset: int,
) -> tuple[list[sqlite3.Row], int]:
    """Filtered page of requirements."""
    where, params = _filters(status, priority, q)
    return fetch_page(conn, "requirements r", _COLUMNS, where, params, "r.id", limit, offset)


def update(conn: sqlite3.Connection, req_id: int, fields: dict[str, Any], now: str) -> None:
    """Update allow-listed columns."""
    update_row(conn, "requirements", _UPDATABLE, req_id, fields, now)


def delete(conn: sqlite3.Connection, req_id: int) -> None:
    """Delete a requirement."""
    conn.execute("DELETE FROM requirements WHERE id = ?", [req_id])


def linked_test_cases(conn: sqlite3.Connection, req_id: int) -> list[sqlite3.Row]:
    """Test cases linked to a requirement."""
    return conn.execute(
        "SELECT t.id, t.tc_key, t.title, t.status FROM test_cases t"
        " JOIN requirement_test_cases l ON l.test_case_id = t.id WHERE l.requirement_id = ? ORDER BY t.id",
        [req_id],
    ).fetchall()


def link_exists(conn: sqlite3.Connection, req_id: int, tc_id: int) -> bool:
    """Whether the link already exists."""
    return (
        conn.execute(
            "SELECT 1 FROM requirement_test_cases WHERE requirement_id = ? AND test_case_id = ?",
            [req_id, tc_id],
        ).fetchone()
        is not None
    )


def link(conn: sqlite3.Connection, req_id: int, tc_id: int, now: str) -> None:
    """Create a link row."""
    conn.execute(
        "INSERT INTO requirement_test_cases (requirement_id, test_case_id, created_at) VALUES (?, ?, ?)",
        [req_id, tc_id, now],
    )


def unlink(conn: sqlite3.Connection, req_id: int, tc_id: int) -> None:
    """Remove a link row."""
    conn.execute(
        "DELETE FROM requirement_test_cases WHERE requirement_id = ? AND test_case_id = ?", [req_id, tc_id]
    )


def traceability(conn: sqlite3.Connection, req_id: int) -> list[sqlite3.Row]:
    """Linked test cases with their latest execution."""
    return conn.execute(
        "SELECT t.id, t.tc_key, t.title, e.id AS exec_id, e.result, e.executed_at"
        " FROM requirement_test_cases l JOIN test_cases t ON t.id = l.test_case_id"
        f" LEFT JOIN test_executions e ON e.id = ({_LATEST_EXEC})"
        " WHERE l.requirement_id = ? ORDER BY t.id",
        [req_id],
    ).fetchall()


def traceability_rows(
    conn: sqlite3.Connection, status: str | None, priority: str | None, q: str | None
) -> list[sqlite3.Row]:
    """Flat requirement×test-case rows for the traceability CSV."""
    where, params = _filters(status, priority, q)
    clause = f" WHERE {' AND '.join(where)}" if where else ""
    return conn.execute(
        "SELECT r.req_key, r.title AS req_title, t.tc_key, t.title AS tc_title,"
        " le.result AS latest_result, le.executed_at AS latest_executed_at,"
        " (SELECT group_concat(def_key, ';') FROM (SELECT DISTINCT d.def_key FROM defects d"
        "   JOIN test_executions x ON x.id = d.execution_id"
        "   WHERE x.test_case_id = t.id AND d.status NOT IN ('Resolved', 'Closed') ORDER BY d.def_key)"
        " ) AS open_defect_keys"
        " FROM requirements r"
        " LEFT JOIN requirement_test_cases l ON l.requirement_id = r.id"
        " LEFT JOIN test_cases t ON t.id = l.test_case_id"
        f" LEFT JOIN test_executions le ON le.id = ({_LATEST_EXEC})"
        f"{clause} ORDER BY r.id, t.id",
        params,
    ).fetchall()
