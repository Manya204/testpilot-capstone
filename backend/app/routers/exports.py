"""CSV export endpoints."""
from collections.abc import Iterator
from typing import Annotated

from fastapi import APIRouter, Query
from fastapi.responses import StreamingResponse

from app.deps import AnyUser, Conn
from app.schemas import DefectStatus, Priority, RequirementStatus, Result, TestCaseStatus
from app.services import exports as service

router = APIRouter(prefix="/exports", tags=["exports"])

Q = Annotated[str | None, Query(max_length=100)]
OptId = Annotated[int | None, Query(ge=1)]


def _csv(lines: Iterator[str], filename: str) -> StreamingResponse:
    return StreamingResponse(
        lines,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/requirements.csv")
def export_requirements(
    _: AnyUser, conn: Conn, status: RequirementStatus | None = None, priority: Priority | None = None, q: Q = None
) -> StreamingResponse:
    """Requirements CSV."""
    return _csv(service.requirements(conn, status, priority, q), "requirements.csv")


@router.get("/test-cases.csv")
def export_test_cases(
    _: AnyUser,
    conn: Conn,
    status: TestCaseStatus | None = None,
    priority: Priority | None = None,
    requirement_id: OptId = None,
    q: Q = None,
) -> StreamingResponse:
    """Test cases CSV."""
    return _csv(service.test_cases(conn, status, priority, requirement_id, q), "test-cases.csv")


@router.get("/executions.csv")
def export_executions(
    _: AnyUser,
    conn: Conn,
    test_case_id: OptId = None,
    result: Result | None = None,
    executed_by: OptId = None,
    from_ts: Annotated[str | None, Query(alias="from", max_length=40)] = None,
    to_ts: Annotated[str | None, Query(alias="to", max_length=40)] = None,
) -> StreamingResponse:
    """Executions CSV."""
    return _csv(
        service.executions(conn, test_case_id, result, executed_by, from_ts, to_ts), "executions.csv"
    )


@router.get("/defects.csv")
def export_defects(
    _: AnyUser,
    conn: Conn,
    status: DefectStatus | None = None,
    severity: Priority | None = None,
    assigned_to: OptId = None,
    execution_id: OptId = None,
) -> StreamingResponse:
    """Defects CSV."""
    return _csv(service.defects(conn, status, severity, assigned_to, execution_id), "defects.csv")


@router.get("/traceability.csv")
def export_traceability(
    _: AnyUser, conn: Conn, status: RequirementStatus | None = None, priority: Priority | None = None, q: Q = None
) -> StreamingResponse:
    """Traceability matrix CSV."""
    return _csv(service.traceability(conn, status, priority, q), "traceability.csv")
