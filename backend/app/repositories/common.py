"""Shared SQL helpers. Only code-controlled fragments are interpolated; values are always bound."""
import sqlite3
from typing import Any


def fetch_page(
    conn: sqlite3.Connection,
    source: str,
    columns: str,
    where: list[str],
    params: list[Any],
    order: str,
    limit: int,
    offset: int,
) -> tuple[list[sqlite3.Row], int]:
    """Return (rows, total) for a filtered query. limit=-1 means no limit."""
    clause = f" WHERE {' AND '.join(where)}" if where else ""
    total = conn.execute(f"SELECT COUNT(*) FROM {source}{clause}", params).fetchone()[0]
    rows = conn.execute(
        f"SELECT {columns} FROM {source}{clause} ORDER BY {order} LIMIT ? OFFSET ?",
        [*params, limit, offset],
    ).fetchall()
    return rows, total


def update_row(
    conn: sqlite3.Connection,
    table: str,
    allowed: frozenset[str],
    row_id: int,
    fields: dict[str, Any],
    now: str,
) -> None:
    """UPDATE allow-listed columns of one row and bump updated_at."""
    cols = [c for c in fields if c in allowed]
    if not cols:
        return
    sets = ", ".join(f"{c} = ?" for c in cols)
    conn.execute(
        f"UPDATE {table} SET {sets}, updated_at = ? WHERE id = ?",
        [*(fields[c] for c in cols), now, row_id],
    )


def like_pattern(text: str) -> str:
    """Escape LIKE wildcards (use with ESCAPE '\\')."""
    escaped = text.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def set_key(conn: sqlite3.Connection, table: str, key_col: str, prefix: str, row_id: int) -> str:
    """Assign the id-derived business key (e.g. REQ-001) inside the caller's transaction."""
    key = f"{prefix}-{row_id:03d}"
    conn.execute(f"UPDATE {table} SET {key_col} = ? WHERE id = ?", [key, row_id])
    return key
