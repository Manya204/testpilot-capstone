"""User administration rules."""
import sqlite3
from typing import Any

from app import security
from app.db import immediate_transaction, transaction, utc_now
from app.errors import conflict, invalid, not_found
from app.repositories import sessions as sessions_repo
from app.repositories import users as users_repo
from app.schemas import UserCreate, UserUpdate


def _require(conn: sqlite3.Connection, user_id: int) -> sqlite3.Row:
    row = users_repo.get(conn, user_id)
    if row is None:
        raise not_found("User")
    return row


def create(conn: sqlite3.Connection, data: UserCreate) -> dict[str, Any]:
    """Create a user; 409 on duplicate username/email."""
    if users_repo.get_by_username(conn, data.username) or users_repo.get_by_email(conn, data.email):
        raise conflict("Username or email already exists")
    now = utc_now()
    try:
        with transaction(conn):
            user_id = users_repo.insert(
                conn, data.username, data.email, security.hash_password(data.password), data.role, now
            )
    except sqlite3.IntegrityError:
        raise conflict("Username or email already exists") from None
    return users_repo.public_user(users_repo.get(conn, user_id))


def get(conn: sqlite3.Connection, user_id: int) -> dict[str, Any]:
    """Return one user."""
    return users_repo.public_user(_require(conn, user_id))


def list_all(conn: sqlite3.Connection, limit: int, offset: int) -> dict[str, Any]:
    """Return a page of users."""
    rows, total = users_repo.list_users(conn, limit, offset)
    return {"items": [users_repo.public_user(r) for r in rows], "total": total, "limit": limit, "offset": offset}


def update(conn: sqlite3.Connection, user_id: int, data: UserUpdate) -> dict[str, Any]:
    """Update email/role/active flag, protecting the last active Admin.

    The guard reads and the write run inside one ``BEGIN IMMEDIATE`` transaction so two concurrent
    demotions cannot both pass the "at least one active Admin" check.
    """
    changes = {k: v for k, v in data.model_dump(exclude_unset=True).items() if v is not None}
    if "is_active" in changes:
        changes["is_active"] = int(changes["is_active"])

    now = utc_now()
    try:
        with immediate_transaction(conn):
            row = _require(conn, user_id)
            was_active_admin = row["role"] == "Admin" and bool(row["is_active"])
            new_role = changes.get("role", row["role"])
            new_active = bool(changes.get("is_active", row["is_active"]))
            if was_active_admin and not (new_role == "Admin" and new_active):
                if users_repo.count_active_admins(conn) <= 1:
                    raise invalid("Change would leave zero active Admins")

            if "email" in changes and changes["email"].lower() != row["email"].lower():
                if users_repo.get_by_email(conn, changes["email"]):
                    raise conflict("Username or email already exists")

            revoke = "is_active" in changes and not new_active or new_role != row["role"]
            users_repo.update(conn, user_id, changes, now)
            if revoke:
                sessions_repo.revoke_for_user(conn, user_id, now)
    except sqlite3.IntegrityError:
        raise conflict("Username or email already exists") from None
    return users_repo.public_user(users_repo.get(conn, user_id))


def revoke_sessions(conn: sqlite3.Connection, user_id: int) -> None:
    """Revoke every session of a user."""
    _require(conn, user_id)
    with transaction(conn):
        sessions_repo.revoke_for_user(conn, user_id, utc_now())


def reset_password(conn: sqlite3.Connection, user_id: int, new_password: str) -> None:
    """Admin-set password; revokes the user's sessions."""
    _require(conn, user_id)
    now = utc_now()
    with transaction(conn):
        users_repo.update(conn, user_id, {"password_hash": security.hash_password(new_password)}, now)
        sessions_repo.revoke_for_user(conn, user_id, now)
