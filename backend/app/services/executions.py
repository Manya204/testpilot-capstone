"""Execution rules."""
import sqlite3
from datetime import datetime
from typing import Any

from app.db import format_ts, transaction, utc_now
from app.errors import conflict, invalid, not_found
from app.repositories import executions as repo
from app.repositories import test_cases as tc_repo
from app.schemas import ExecutionCreate
from app.services.auth import CurrentUser


def parse_ts(value: str | None, name: str) -> str | None:
    """Normalise an ISO-8601 filter value to UTC text, or raise 422."""
    if value is None:
        return None
    try:
        return format_ts(datetime.fromisoformat(value.replace("Z", "+00:00")))
    except ValueError:
        raise invalid(f"'{name}' must be an ISO-8601 date or datetime") from None


def create(conn: sqlite3.Connection, tc_id: int, data: ExecutionCreate, user: CurrentUser) -> dict[str, Any]:
    """Record an immutable execution; Deprecated test cases are rejected."""
    tc = tc_repo.get(conn, tc_id)
    if tc is None:
        raise not_found("Test case")
    if tc["status"] == "Deprecated":
        raise invalid("Deprecated test cases cannot be executed")
    with transaction(conn):
        exec_id = repo.insert(conn, tc_id, user.id, data.model_dump(), utc_now())
    return dict(repo.get(conn, exec_id))


def get(conn: sqlite3.Connection, exec_id: int) -> dict[str, Any]:
    """Execution with linked defects."""
    row = repo.get(conn, exec_id)
    if row is None:
        raise not_found("Execution")
    out = dict(row)
    out["defects"] = [dict(r) for r in repo.defects_for(conn, exec_id)]
    return out


def list_page(
    conn: sqlite3.Connection,
    test_case_id: int | None,
    result: str | None,
    executed_by: int | None,
    from_ts: str | None,
    to_ts: str | None,
    limit: int,
    offset: int,
) -> dict[str, Any]:
    """Filtered page, newest first."""
    rows, total = repo.list_page(
        conn, test_case_id, result, executed_by, parse_ts(from_ts, "from"), parse_ts(to_ts, "to"), limit, offset
    )
    return {"items": [dict(r) for r in rows], "total": total, "limit": limit, "offset": offset}


def delete(conn: sqlite3.Connection, exec_id: int) -> None:
    """Delete unless defects reference it."""
    if repo.get(conn, exec_id) is None:
        raise not_found("Execution")
    if repo.defects_for(conn, exec_id):
        raise conflict("Execution is referenced by defects")
    with transaction(conn):
        repo.delete(conn, exec_id)
