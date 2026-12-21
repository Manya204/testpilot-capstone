"""Requirement endpoints."""
from typing import Annotated

from fastapi import APIRouter, Query, Response

from app.deps import AdminUser, AnyUser, Conn, PageParams
from app.schemas import Priority, RequirementCreate, RequirementStatus, RequirementUpdate
from app.services import requirements as service

router = APIRouter(prefix="/requirements", tags=["requirements"])


@router.get("")
def list_requirements(
    _: AnyUser,
    conn: Conn,
    page: PageParams,
    status: RequirementStatus | None = None,
    priority: Priority | None = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
) -> dict:
    """List requirements."""
    return service.list_page(conn, status, priority, q, page.limit, page.offset)


@router.post("", status_code=201)
def create_requirement(body: RequirementCreate, user: AnyUser, conn: Conn) -> dict:
    """Create a requirement."""
    return service.create(conn, body, user)


@router.get("/{req_id}")
def get_requirement(req_id: int, _: AnyUser, conn: Conn) -> dict:
    """Requirement detail with linked test cases."""
    return service.detail(conn, req_id)


@router.patch("/{req_id}")
def update_requirement(req_id: int, body: RequirementUpdate, _: AnyUser, conn: Conn) -> dict:
    """Update a requirement."""
    return service.update(conn, req_id, body)


@router.delete("/{req_id}", status_code=204, response_class=Response)
def delete_requirement(req_id: int, _: AdminUser, conn: Conn) -> None:
    """Delete a requirement (409 if linked)."""
    service.delete(conn, req_id)


@router.put("/{req_id}/test-cases/{tc_id}")
def link_test_case(req_id: int, tc_id: int, _: AnyUser, conn: Conn) -> dict:
    """Link a test case (idempotent)."""
    return service.link(conn, req_id, tc_id)


@router.delete("/{req_id}/test-cases/{tc_id}", status_code=204, response_class=Response)
def unlink_test_case(req_id: int, tc_id: int, _: AnyUser, conn: Conn) -> None:
    """Unlink a test case."""
    service.unlink(conn, req_id, tc_id)


@router.get("/{req_id}/traceability")
def requirement_traceability(req_id: int, _: AnyUser, conn: Conn) -> dict:
    """Linked test cases with latest execution."""
    return service.traceability(conn, req_id)
