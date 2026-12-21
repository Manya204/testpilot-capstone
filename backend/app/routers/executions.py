"""Execution endpoints."""
from typing import Annotated

from fastapi import APIRouter, Query, Response

from app.deps import AdminUser, AnyUser, Conn, PageParams
from app.schemas import Result
from app.services import executions as service

router = APIRouter(prefix="/executions", tags=["executions"])


@router.get("")
def list_executions(
    _: AnyUser,
    conn: Conn,
    page: PageParams,
    test_case_id: Annotated[int | None, Query(ge=1)] = None,
    result: Result | None = None,
    executed_by: Annotated[int | None, Query(ge=1)] = None,
    from_ts: Annotated[str | None, Query(alias="from", max_length=40)] = None,
    to_ts: Annotated[str | None, Query(alias="to", max_length=40)] = None,
) -> dict:
    """List executions."""
    return service.list_page(
        conn, test_case_id, result, executed_by, from_ts, to_ts, page.limit, page.offset
    )


@router.get("/{exec_id}")
def get_execution(exec_id: int, _: AnyUser, conn: Conn) -> dict:
    """Execution detail with defects."""
    return service.get(conn, exec_id)


@router.delete("/{exec_id}", status_code=204, response_class=Response)
def delete_execution(exec_id: int, _: AdminUser, conn: Conn) -> None:
    """Delete an execution (409 if defects reference it)."""
    service.delete(conn, exec_id)
