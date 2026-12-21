"""Test case endpoints and per-test-case execution recording."""
from typing import Annotated

from fastapi import APIRouter, Query, Response

from app.deps import AdminUser, AnyUser, Conn, PageParams
from app.schemas import ExecutionCreate, Priority, TestCaseCreate, TestCaseStatus, TestCaseUpdate
from app.services import executions as execution_service
from app.services import test_cases as service

router = APIRouter(prefix="/test-cases", tags=["test-cases"])


@router.get("")
def list_test_cases(
    _: AnyUser,
    conn: Conn,
    page: PageParams,
    status: TestCaseStatus | None = None,
    priority: Priority | None = None,
    requirement_id: Annotated[int | None, Query(ge=1)] = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
) -> dict:
    """List test cases."""
    return service.list_page(conn, status, priority, requirement_id, q, page.limit, page.offset)


@router.post("", status_code=201)
def create_test_case(body: TestCaseCreate, user: AnyUser, conn: Conn) -> dict:
    """Create a test case."""
    return service.create(conn, body, user)


@router.get("/{tc_id}")
def get_test_case(tc_id: int, _: AnyUser, conn: Conn) -> dict:
    """Test case detail."""
    return service.detail(conn, tc_id)


@router.patch("/{tc_id}")
def update_test_case(tc_id: int, body: TestCaseUpdate, _: AnyUser, conn: Conn) -> dict:
    """Update a test case."""
    return service.update(conn, tc_id, body)


@router.delete("/{tc_id}", status_code=204, response_class=Response)
def delete_test_case(tc_id: int, _: AdminUser, conn: Conn) -> None:
    """Delete a test case (409 if executions or links exist)."""
    service.delete(conn, tc_id)


@router.post("/{tc_id}/executions", status_code=201)
def record_execution(tc_id: int, body: ExecutionCreate, user: AnyUser, conn: Conn) -> dict:
    """Record an execution; executor is the session user."""
    return execution_service.create(conn, tc_id, body, user)
