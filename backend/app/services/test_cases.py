"""Test case rules."""
import sqlite3
from typing import Any

from app.db import transaction, utc_now
from app.errors import conflict, invalid, not_found
from app.repositories import requirements as req_repo
from app.repositories import test_cases as repo
from app.schemas import TestCaseCreate, TestCaseUpdate
from app.services.auth import CurrentUser


def _require(conn: sqlite3.Connection, tc_id: int) -> sqlite3.Row:
    row = repo.get(conn, tc_id)
    if row is None:
        raise not_found("Test case")
    return row


def detail(conn: sqlite3.Connection, tc_id: int) -> dict[str, Any]:
    """Test case with requirements and latest execution."""
    out = dict(_require(conn, tc_id))
    out["requirements"] = [dict(r) for r in repo.requirements_for(conn, tc_id)]
    latest = repo.latest_execution(conn, tc_id)
    out["latest_execution"] = dict(latest) if latest else None
    return out


def create(conn: sqlite3.Connection, data: TestCaseCreate, user: CurrentUser) -> dict[str, Any]:
    """Create a test case, optionally linking requirements (unknown ids → 422)."""
    req_ids = list(dict.fromkeys(data.requirement_ids))
    missing = set(req_ids) - repo.existing_requirement_ids(conn, req_ids)
    if missing:
        raise invalid(f"Unknown requirement_ids: {sorted(missing)}")
    now = utc_now()
    values = data.model_dump(exclude={"requirement_ids"})
    with transaction(conn):
        tc_id = repo.insert(conn, values, user.id, now)
        for req_id in req_ids:
            req_repo.link(conn, req_id, tc_id, now)
    return detail(conn, tc_id)


def list_page(
    conn: sqlite3.Connection,
    status: str | None,
    priority: str | None,
    requirement_id: int | None,
    q: str | None,
    limit: int,
    offset: int,
) -> dict[str, Any]:
    """Filtered page."""
    rows, total = repo.list_page(conn, status, priority, requirement_id, q, limit, offset)
    return {"items": [dict(r) for r in rows], "total": total, "limit": limit, "offset": offset}


def update(conn: sqlite3.Connection, tc_id: int, data: TestCaseUpdate) -> dict[str, Any]:
    """Patch a test case."""
    _require(conn, tc_id)
    changes = {k: v for k, v in data.model_dump(exclude_unset=True).items() if v is not None}
    with transaction(conn):
        repo.update(conn, tc_id, changes, utc_now())
    return detail(conn, tc_id)


def delete(conn: sqlite3.Connection, tc_id: int) -> None:
    """Delete unless executions or requirement links exist."""
    _require(conn, tc_id)
    if repo.execution_count(conn, tc_id) or repo.link_count(conn, tc_id):
        raise conflict("Test case has executions or requirement links")
    with transaction(conn):
        repo.delete(conn, tc_id)
