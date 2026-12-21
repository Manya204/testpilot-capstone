"""Defect rules and lifecycle transitions."""
import sqlite3
from typing import Any

from app.db import transaction, utc_now
from app.errors import invalid, not_found
from app.repositories import defects as repo
from app.repositories import executions as exec_repo
from app.repositories import test_cases as tc_repo
from app.repositories import users as users_repo
from app.schemas import DefectCreate, DefectTransition, DefectUpdate
from app.services.auth import CurrentUser

ALLOWED_TRANSITIONS: dict[str, frozenset[str]] = {
    "Open": frozenset({"In Progress", "Resolved"}),
    "In Progress": frozenset({"Resolved"}),
    "Resolved": frozenset({"Closed", "Reopened"}),
    "Closed": frozenset({"Reopened"}),
    "Reopened": frozenset({"In Progress"}),
}


def _require(conn: sqlite3.Connection, defect_id: int) -> sqlite3.Row:
    row = repo.get(conn, defect_id)
    if row is None:
        raise not_found("Defect")
    return row


def _check_refs(conn: sqlite3.Connection, changes: dict[str, Any]) -> None:
    if changes.get("execution_id") is not None and exec_repo.get(conn, changes["execution_id"]) is None:
        raise invalid("Unknown execution_id")
    if changes.get("assigned_to") is not None:
        user = users_repo.get(conn, changes["assigned_to"])
        if user is None or not user["is_active"]:
            raise invalid("assigned_to must be an active user")


def detail(conn: sqlite3.Connection, defect_id: int) -> dict[str, Any]:
    """Defect with trace: execution → test case → requirements."""
    out = dict(_require(conn, defect_id))
    trace: dict[str, Any] | None = None
    if out["execution_id"] is not None:
        ex = exec_repo.get(conn, out["execution_id"])
        tc = tc_repo.get(conn, ex["test_case_id"])
        trace = {
            "execution": {"id": ex["id"], "result": ex["result"], "executed_at": ex["executed_at"]},
            "test_case": {"id": tc["id"], "tc_key": tc["tc_key"], "title": tc["title"]},
            "requirements": [dict(r) for r in tc_repo.requirements_for(conn, tc["id"])],
        }
    out["trace"] = trace
    return out


def create(conn: sqlite3.Connection, data: DefectCreate, user: CurrentUser) -> dict[str, Any]:
    """Create an Open defect."""
    values = data.model_dump()
    _check_refs(conn, values)
    with transaction(conn):
        defect_id = repo.insert(conn, values, user.id, utc_now())
    return detail(conn, defect_id)


def list_page(
    conn: sqlite3.Connection,
    status: str | None,
    severity: str | None,
    assigned_to: int | None,
    execution_id: int | None,
    limit: int,
    offset: int,
) -> dict[str, Any]:
    """Filtered page."""
    rows, total = repo.list_page(conn, status, severity, assigned_to, execution_id, limit, offset)
    return {"items": [dict(r) for r in rows], "total": total, "limit": limit, "offset": offset}


def update(conn: sqlite3.Connection, defect_id: int, data: DefectUpdate) -> dict[str, Any]:
    """Patch fields; execution_id and assigned_to may be cleared with null."""
    _require(conn, defect_id)
    raw = data.model_dump(exclude_unset=True)
    changes = {k: v for k, v in raw.items() if v is not None or k in ("execution_id", "assigned_to")}
    _check_refs(conn, changes)
    with transaction(conn):
        repo.update(conn, defect_id, changes, utc_now())
    return detail(conn, defect_id)


def transition(conn: sqlite3.Connection, defect_id: int, data: DefectTransition) -> dict[str, Any]:
    """Apply a lifecycle transition; disallowed moves → 422."""
    row = _require(conn, defect_id)
    if data.status not in ALLOWED_TRANSITIONS.get(row["status"], frozenset()):
        raise invalid(f"Transition {row['status']} → {data.status} is not allowed")
    with transaction(conn):
        repo.update(conn, defect_id, {"status": data.status}, utc_now())
    return detail(conn, defect_id)


def delete(conn: sqlite3.Connection, defect_id: int) -> None:
    """Delete a defect."""
    _require(conn, defect_id)
    with transaction(conn):
        repo.delete(conn, defect_id)
