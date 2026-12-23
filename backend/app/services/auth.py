"""Authentication and session lifecycle."""
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Any

from app import security
from app.config import get_settings
from app.db import format_ts, transaction, utc_now
from app.errors import AppError
from app.repositories import sessions as sessions_repo
from app.repositories import users as users_repo
from app.services import throttle

@dataclass(frozen=True)
class CurrentUser:
    """Authenticated principal resolved from a bearer token."""

    id: int
    username: str
    role: str
    session_id: int


def _unauthorized(message: str = "Invalid or expired credentials") -> AppError:
    return AppError(401, "unauthorized", message)


def login(
    conn: sqlite3.Connection, username: str, password: str, client_ip: str | None = None
) -> dict[str, Any]:
    """Verify credentials and open a session; failures feed the login throttle."""
    throttle.check_allowed(username, client_ip)
    user = users_repo.get_by_username(conn, username)
    if user is None:
        security.dummy_verify(password)
        ok = False
    else:
        ok = security.verify_password(user["password_hash"], password) and bool(user["is_active"])
    if not ok or user is None:
        throttle.record_failure(username, client_ip)
        raise AppError(401, "invalid_credentials", "Invalid username or password")
    throttle.record_success(username)

    now = utc_now()
    expires = format_ts(datetime.now(timezone.utc) + timedelta(minutes=get_settings().session_ttl_minutes))
    token = security.new_token()
    with transaction(conn):
        sessions_repo.purge_expired(conn, now)
        if security.needs_rehash(user["password_hash"]):
            users_repo.update(conn, user["id"], {"password_hash": security.hash_password(password)}, now)
        sessions_repo.create(conn, user["id"], security.hash_token(token), now, expires)
    return {
        "access_token": token,
        "token_type": "Bearer",
        "expires_at": expires,
        "user": {"id": user["id"], "username": user["username"], "role": user["role"]},
    }


def authenticate(conn: sqlite3.Connection, token: str) -> CurrentUser:
    """Resolve a bearer token to a CurrentUser or raise 401."""
    now = utc_now()
    row = sessions_repo.find_valid(conn, security.hash_token(token), now)
    if row is None:
        raise _unauthorized()
    with transaction(conn):
        sessions_repo.touch(conn, row["session_id"], now)
    return CurrentUser(row["user_id"], row["username"], row["role"], row["session_id"])


def logout(conn: sqlite3.Connection, current: CurrentUser) -> None:
    """Revoke the current session."""
    with transaction(conn):
        sessions_repo.revoke(conn, current.session_id, utc_now())


def me(conn: sqlite3.Connection, current: CurrentUser) -> dict[str, Any]:
    """Return the authenticated user's public profile."""
    row = users_repo.get(conn, current.id)
    return users_repo.public_user(row)


def change_password(
    conn: sqlite3.Connection, current: CurrentUser, current_password: str, new_password: str
) -> None:
    """Change own password and revoke all other sessions."""
    row = users_repo.get(conn, current.id)
    if not security.verify_password(row["password_hash"], current_password):
        raise AppError(401, "invalid_credentials", "Current password is incorrect")
    now = utc_now()
    with transaction(conn):
        users_repo.update(conn, current.id, {"password_hash": security.hash_password(new_password)}, now)
        sessions_repo.revoke_for_user(conn, current.id, now, except_session_id=current.session_id)
