"""Auth session persistence (only token hashes are stored)."""
import sqlite3


def create(conn: sqlite3.Connection, user_id: int, token_hash: str, now: str, expires_at: str) -> None:
    """Store a new session."""
    conn.execute(
        "INSERT INTO auth_sessions (user_id, token_hash, created_at, expires_at, last_used_at)"
        " VALUES (?, ?, ?, ?, ?)",
        [user_id, token_hash, now, expires_at, now],
    )


def find_valid(conn: sqlite3.Connection, token_hash: str, now: str) -> sqlite3.Row | None:
    """Return the session joined with its active user, or None."""
    return conn.execute(
        "SELECT s.id AS session_id, u.id AS user_id, u.username, u.role"
        " FROM auth_sessions s JOIN users u ON u.id = s.user_id"
        " WHERE s.token_hash = ? AND s.revoked_at IS NULL AND s.expires_at > ? AND u.is_active = 1",
        [token_hash, now],
    ).fetchone()


def touch(conn: sqlite3.Connection, session_id: int, now: str) -> None:
    """Record last use."""
    conn.execute("UPDATE auth_sessions SET last_used_at = ? WHERE id = ?", [now, session_id])


def revoke(conn: sqlite3.Connection, session_id: int, now: str) -> None:
    """Revoke one session."""
    conn.execute(
        "UPDATE auth_sessions SET revoked_at = ? WHERE id = ? AND revoked_at IS NULL", [now, session_id]
    )


def revoke_for_user(
    conn: sqlite3.Connection, user_id: int, now: str, except_session_id: int | None = None
) -> None:
    """Revoke all of a user's live sessions, optionally keeping one."""
    conn.execute(
        "UPDATE auth_sessions SET revoked_at = ?"
        " WHERE user_id = ? AND revoked_at IS NULL AND id <> ?",
        [now, user_id, except_session_id if except_session_id is not None else -1],
    )


def purge_expired(conn: sqlite3.Connection, now: str) -> None:
    """Delete expired sessions."""
    conn.execute("DELETE FROM auth_sessions WHERE expires_at <= ?", [now])
