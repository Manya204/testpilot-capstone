"""Requirement rules and traceability."""
import sqlite3
from typing import Any

from app.db import transaction, utc_now
from app.errors import conflict, not_found
from app.repositories import requirements as repo
from app.repositories import test_cases as tc_repo
from app.schemas import RequirementCreate, RequirementUpdate
from app.services.auth import CurrentUser


def _require(conn: sqlite3.Connection, req_id: int) -> sqlite3.Row:
    row = repo.get(conn, req_id)
    if row is None:
        raise not_found("Requirement")
    return row


def detail(conn: sqlite3.Connection, req_id: int) -> dict[str, Any]:
    """Requirement with linked test cases."""
    out = dict(_require(conn, req_id))
    out["test_cases"] = [dict(r) for r in repo.linked_test_cases(conn, req_id)]
    return out


def create(conn: sqlite3.Connection, data: RequirementCreate, user: CurrentUser) -> dict[str, Any]:
    """Create a requirement."""
    with transaction(conn):
        req_id = repo.insert(conn, data.model_dump(), user.id, utc_now())
    return detail(conn, req_id)


def list_page(
    conn: sqlite3.Connection, status: str | None, priority: str | None, q: str | None, limit: int, offset: int
) -> dict[str, Any]:
    """Filtered page."""
    rows, total = repo.list_page(conn, status, priority, q, limit, offset)
    return {"items": [dict(r) for r in rows], "total": total, "limit": limit, "offset": offset}


def update(conn: sqlite3.Connection, req_id: int, data: RequirementUpdate) -> dict[str, Any]:
    """Patch a requirement."""
    _require(conn, req_id)
    changes = {k: v for k, v in data.model_dump(exclude_unset=True).items() if v is not None}
    with transaction(conn):
        repo.update(conn, req_id, changes, utc_now())
    return detail(conn, req_id)


def delete(conn: sqlite3.Connection, req_id: int) -> None:
    """Delete a requirement unless it has linked test cases."""
    row = _require(conn, req_id)
    if row["linked_test_case_count"] > 0:
        raise conflict("Requirement has linked test cases; unlink them first")
    with transaction(conn):
        repo.delete(conn, req_id)


def link(conn: sqlite3.Connection, req_id: int, tc_id: int) -> dict[str, Any]:
    """Idempotently link a test case."""
    _require(conn, req_id)
    if tc_repo.get(conn, tc_id) is None:
        raise not_found("Test case")
    if not repo.link_exists(conn, req_id, tc_id):
        with transaction(conn):
            repo.link(conn, req_id, tc_id, utc_now())
    return detail(conn, req_id)


def unlink(conn: sqlite3.Connection, req_id: int, tc_id: int) -> None:
    """Remove a link; 404 if absent."""
    _require(conn, req_id)
    if not repo.link_exists(conn, req_id, tc_id):
        raise not_found("Link")
    with transaction(conn):
        repo.unlink(conn, req_id, tc_id)


def traceability(conn: sqlite3.Connection, req_id: int) -> dict[str, Any]:
    """Linked test cases with latest execution (null when never run)."""
    req = _require(conn, req_id)
    cases = []
    for r in repo.traceability(conn, req_id):
        latest = (
            {"id": r["exec_id"], "result": r["result"], "executed_at": r["executed_at"]}
            if r["exec_id"] is not None
            else None
        )
        cases.append({"id": r["id"], "tc_key": r["tc_key"], "title": r["title"], "latest_execution": latest})
    return {
        "requirement": {"id": req["id"], "req_key": req["req_key"], "title": req["title"]},
        "test_cases": cases,
    }
