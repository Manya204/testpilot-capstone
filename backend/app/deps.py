"""Shared FastAPI dependencies: authentication, RBAC, pagination, DB connection."""
import sqlite3
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Query
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.db import get_db
from app.errors import AppError
from app.services import auth as auth_service
from app.services.auth import CurrentUser

_bearer = HTTPBearer(auto_error=False)

Conn = Annotated[sqlite3.Connection, Depends(get_db)]


def get_current_user(
    conn: Conn, creds: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)]
) -> CurrentUser:
    """Resolve the bearer token or raise 401."""
    if creds is None or not creds.credentials:
        raise AppError(401, "unauthorized", "Missing bearer token")
    return auth_service.authenticate(conn, creds.credentials)


def require_role(*roles: str):
    """Build a dependency that allows only the given roles (403 otherwise)."""

    def _check(user: Annotated[CurrentUser, Depends(get_current_user)]) -> CurrentUser:
        if user.role not in roles:
            raise AppError(403, "forbidden", "Insufficient permissions")
        return user

    return _check


@dataclass(frozen=True)
class Page:
    """Pagination parameters."""

    limit: int
    offset: int


def pagination(
    limit: Annotated[int, Query(ge=1, le=100)] = 25, offset: Annotated[int, Query(ge=0)] = 0
) -> Page:
    """Parse ?limit= and ?offset=."""
    return Page(limit, offset)


AnyUser = Annotated[CurrentUser, Depends(get_current_user)]
AdminUser = Annotated[CurrentUser, Depends(require_role("Admin"))]
PageParams = Annotated[Page, Depends(pagination)]
