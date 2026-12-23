"""Authentication endpoints."""
from fastapi import APIRouter, Request, Response

from app.deps import AnyUser, Conn
from app.schemas import ChangePasswordRequest, LoginRequest
from app.services import auth as service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login")
def login(body: LoginRequest, request: Request, conn: Conn) -> dict:
    """Exchange credentials for a bearer token (throttled per username and client IP)."""
    client_ip = request.client.host if request.client else None
    return service.login(conn, body.username, body.password, client_ip)


@router.post("/logout", status_code=204, response_class=Response)
def logout(user: AnyUser, conn: Conn) -> None:
    """Revoke the current session."""
    service.logout(conn, user)


@router.get("/me")
def me(user: AnyUser, conn: Conn) -> dict:
    """Current user profile."""
    return service.me(conn, user)


@router.post("/change-password", status_code=204, response_class=Response)
def change_password(body: ChangePasswordRequest, user: AnyUser, conn: Conn) -> None:
    """Change own password; other sessions are revoked."""
    service.change_password(conn, user, body.current_password, body.new_password)
