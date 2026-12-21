"""User persistence."""
import sqlite3
from typing import Any

from app.repositories.common import fetch_page, update_row

_UPDATABLE = frozenset({"email", "role", "is_active", "password_hash"})
PUBLIC_COLUMNS = "id, username, email, role, is_active, created_at"


def public_user(row: sqlite3.Row) -> dict[str, Any]:
    """Serialize a user without credential material."""
    return {
        "id": row["id"],
        "username": row["username"],
        "email": row["email"],
        "role": row["role"],
        "is_active": bool(row["is_active"]),
        "created_at": row["created_at"],
    }


def get(conn: sqlite3.Connection, user_id: int) -> sqlite3.Row | None:
    """Fetch a user by id."""
    return conn.execute("SELECT * FROM users WHERE id = ?", [user_id]).fetchone()


def get_by_username(conn: sqlite3.Connection, username: str) -> sqlite3.Row | None:
    """Fetch a user by (case-insensitive) username."""
    return conn.execute("SELECT * FROM users WHERE username = ?", [username]).fetchone()


def get_by_email(conn: sqlite3.Connection, email: str) -> sqlite3.Row | None:
    """Fetch a user by (case-insensitive) email."""
    return conn.execute("SELECT * FROM users WHERE email = ?", [email]).fetchone()


def insert(
    conn: sqlite3.Connection, username: str, email: str, password_hash: str, role: str, now: str
) -> int:
    """Insert a user and return its id."""
    cur = conn.execute(
        "INSERT INTO users (username, email, password_hash, role, is_active, created_at, updated_at)"
        " VALUES (?, ?, ?, ?, 1, ?, ?)",
        [username, email, password_hash, role, now, now],
    )
    return int(cur.lastrowid)


def update(conn: sqlite3.Connection, user_id: int, fields: dict[str, Any], now: str) -> None:
    """Update allow-listed user columns."""
    update_row(conn, "users", _UPDATABLE, user_id, fields, now)


def list_users(conn: sqlite3.Connection, limit: int, offset: int) -> tuple[list[sqlite3.Row], int]:
    """Page through users."""
    return fetch_page(conn, "users", PUBLIC_COLUMNS, [], [], "id", limit, offset)


def count_active_admins(conn: sqlite3.Connection) -> int:
    """Number of active Admin users."""
    return conn.execute(
        "SELECT COUNT(*) FROM users WHERE role = 'Admin' AND is_active = 1"
    ).fetchone()[0]
