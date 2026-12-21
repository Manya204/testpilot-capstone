"""Dashboard endpoint."""
from fastapi import APIRouter

from app.deps import AnyUser, Conn
from app.services import dashboard as service

router = APIRouter(prefix="/dashboard", tags=["dashboard"])


@router.get("/summary")
def summary(_: AnyUser, conn: Conn) -> dict:
    """Quality metrics summary."""
    return service.summary(conn)
