"""User administration endpoints (Admin only)."""
from fastapi import APIRouter, Depends, Response

from app.deps import Conn, PageParams, require_role
from app.schemas import ResetPasswordRequest, UserCreate, UserUpdate
from app.services import users as service

router = APIRouter(prefix="/users", tags=["users"], dependencies=[Depends(require_role("Admin"))])


@router.get("")
def list_users(page: PageParams, conn: Conn) -> dict:
    """List users."""
    return service.list_all(conn, page.limit, page.offset)


@router.post("", status_code=201)
def create_user(body: UserCreate, conn: Conn) -> dict:
    """Create a user."""
    return service.create(conn, body)


@router.get("/{user_id}")
def get_user(user_id: int, conn: Conn) -> dict:
    """Get a user."""
    return service.get(conn, user_id)


@router.patch("/{user_id}")
def update_user(user_id: int, body: UserUpdate, conn: Conn) -> dict:
    """Update email, role or active flag."""
    return service.update(conn, user_id, body)


@router.post("/{user_id}/revoke-sessions", status_code=204, response_class=Response)
def revoke_sessions(user_id: int, conn: Conn) -> None:
    """Revoke all sessions of a user."""
    service.revoke_sessions(conn, user_id)


@router.post("/{user_id}/reset-password", status_code=204, response_class=Response)
def reset_password(user_id: int, body: ResetPasswordRequest, conn: Conn) -> None:
    """Set a new password for a user."""
    service.reset_password(conn, user_id, body.new_password)
