"""CSV export with spreadsheet formula neutralisation."""
import csv
import io
import sqlite3
from collections.abc import Iterator, Sequence
from typing import Any

from app.repositories import defects as defects_repo
from app.repositories import executions as executions_repo
from app.repositories import requirements as req_repo
from app.repositories import test_cases as tc_repo
from app.services.executions import parse_ts

_DANGEROUS = ("=", "+", "-", "@", "\t", "\r")
ALL = -1  # SQLite: LIMIT -1 means unlimited


def neutralise(value: Any) -> str:
    """Prefix cells that a spreadsheet could interpret as formulas."""
    if value is None:
        return ""
    text = str(value)
    return "'" + text if text.startswith(_DANGEROUS) else text


def to_csv_lines(columns: Sequence[str], rows: Sequence[sqlite3.Row]) -> Iterator[str]:
    """Yield CSV text line by line."""
    writer_buf = io.StringIO()
    writer = csv.writer(writer_buf, lineterminator="\r\n")

    def render(cells: Sequence[Any]) -> str:
        writer_buf.seek(0)
        writer_buf.truncate()
        writer.writerow(cells)
        return writer_buf.getvalue()

    yield render(list(columns))
    for row in rows:
        yield render([neutralise(row[c]) for c in columns])


def requirements(conn: sqlite3.Connection, status: str | None, priority: str | None, q: str | None):
    """Requirements export."""
    cols = ("req_key", "title", "description", "priority", "status", "linked_test_case_count", "created_at")
    rows, _ = req_repo.list_page(conn, status, priority, q, ALL, 0)
    return to_csv_lines(cols, rows)


def test_cases(
    conn: sqlite3.Connection, status: str | None, priority: str | None, requirement_id: int | None, q: str | None
):
    """Test cases export."""
    cols = ("tc_key", "title", "preconditions", "steps", "expected_result", "priority", "status", "created_at")
    rows, _ = tc_repo.list_page(conn, status, priority, requirement_id, q, ALL, 0)
    return to_csv_lines(cols, rows)


def executions(
    conn: sqlite3.Connection,
    test_case_id: int | None,
    result: str | None,
    executed_by: int | None,
    from_ts: str | None,
    to_ts: str | None,
):
    """Executions export."""
    cols = ("id", "test_case_id", "executed_by", "result", "environment", "build_version", "notes", "executed_at")
    rows, _ = executions_repo.list_page(
        conn, test_case_id, result, executed_by, parse_ts(from_ts, "from"), parse_ts(to_ts, "to"), ALL, 0
    )
    return to_csv_lines(cols, rows)


def defects(
    conn: sqlite3.Connection,
    status: str | None,
    severity: str | None,
    assigned_to: int | None,
    execution_id: int | None,
):
    """Defects export."""
    cols = ("def_key", "title", "description", "severity", "status", "execution_id", "assigned_to", "created_at")
    rows, _ = defects_repo.list_page(conn, status, severity, assigned_to, execution_id, ALL, 0)
    return to_csv_lines(cols, rows)


def traceability(conn: sqlite3.Connection, status: str | None, priority: str | None, q: str | None):
    """Traceability export (requirement filters)."""
    cols = (
        "req_key", "req_title", "tc_key", "tc_title", "latest_result", "latest_executed_at", "open_defect_keys",
    )
    return to_csv_lines(cols, req_repo.traceability_rows(conn, status, priority, q))
