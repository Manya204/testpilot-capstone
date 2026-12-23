"""SQLite connection helpers, schema initialisation and time utilities."""
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

from app.config import get_settings

SCHEMA_PATH = Path(__file__).resolve().parents[1] / "schema.sql"


def utc_now() -> str:
    """Return the current UTC time as ISO-8601 text (seconds precision, Z suffix)."""
    return format_ts(datetime.now(timezone.utc))


def format_ts(value: datetime) -> str:
    """Format a datetime as UTC ISO-8601 text; naive values are assumed UTC."""
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def connect(db_path: str | None = None) -> sqlite3.Connection:
    """Open a connection with foreign keys enforced and rows addressable by name."""
    path = db_path or get_settings().db_path
    # Sync FastAPI dependencies may run in different worker threads.
    conn = sqlite3.connect(path, timeout=10, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute("PRAGMA journal_mode = WAL")
    return conn


def init_db(db_path: str | None = None) -> bool:
    """Apply schema.sql if the database is new. Returns True when applied."""
    conn = connect(db_path)
    try:
        if conn.execute("PRAGMA user_version").fetchone()[0] != 0:
            return False
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        return True
    finally:
        conn.close()


def get_db() -> Iterator[sqlite3.Connection]:
    """FastAPI dependency: one short-lived connection per request."""
    conn = connect()
    try:
        yield conn
    finally:
        conn.close()


@contextmanager
def transaction(conn: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    """Commit on success, roll back on any error."""
    try:
        yield conn
        conn.commit()
    except BaseException:
        conn.rollback()
        raise


@contextmanager
def immediate_transaction(conn: sqlite3.Connection) -> Iterator[sqlite3.Connection]:
    """Run a block under ``BEGIN IMMEDIATE`` so reads used for guards and the following writes are atomic.

    SQLite takes the write lock up front (other writers wait up to the connection timeout), which
    prevents check-then-write races. Commits on success and rolls back on any error.
    """
    conn.execute("BEGIN IMMEDIATE")
    try:
        yield conn
        conn.commit()
    except BaseException:
        conn.rollback()
        raise
