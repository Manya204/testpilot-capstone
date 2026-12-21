"""Defect endpoints."""
from typing import Annotated

from fastapi import APIRouter, Query, Response

from app.deps import AdminUser, AnyUser, Conn, PageParams
from app.schemas import DefectCreate, DefectStatus, DefectTransition, DefectUpdate, Priority
from app.services import defects as service

router = APIRouter(prefix="/defects", tags=["defects"])


@router.get("")
def list_defects(
    _: AnyUser,
    conn: Conn,
    page: PageParams,
    status: DefectStatus | None = None,
    severity: Priority | None = None,
    assigned_to: Annotated[int | None, Query(ge=1)] = None,
    execution_id: Annotated[int | None, Query(ge=1)] = None,
) -> dict:
    """List defects."""
    return service.list_page(conn, status, severity, assigned_to, execution_id, page.limit, page.offset)


@router.post("", status_code=201)
def create_defect(body: DefectCreate, user: AnyUser, conn: Conn) -> dict:
    """Create a defect."""
    return service.create(conn, body, user)


@router.get("/{defect_id}")
def get_defect(defect_id: int, _: AnyUser, conn: Conn) -> dict:
    """Defect detail with trace."""
    return service.detail(conn, defect_id)


@router.patch("/{defect_id}")
def update_defect(defect_id: int, body: DefectUpdate, _: AnyUser, conn: Conn) -> dict:
    """Update a defect."""
    return service.update(conn, defect_id, body)


@router.post("/{defect_id}/transition")
def transition_defect(defect_id: int, body: DefectTransition, _: AnyUser, conn: Conn) -> dict:
    """Move a defect through its lifecycle."""
    return service.transition(conn, defect_id, body)


@router.delete("/{defect_id}", status_code=204, response_class=Response)
def delete_defect(defect_id: int, _: AdminUser, conn: Conn) -> None:
    """Delete a defect."""
    service.delete(conn, defect_id)
