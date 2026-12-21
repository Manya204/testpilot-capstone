"""Aggregate queries for the dashboard."""
import sqlite3

_LATEST_BY_CASE = (
    "FROM test_executions e WHERE e.id = (SELECT id FROM test_executions x"
    " WHERE x.test_case_id = e.test_case_id ORDER BY x.executed_at DESC, x.id DESC LIMIT 1)"
)


def _count(conn: sqlite3.Connection, sql: str) -> int:
    return conn.execute(sql).fetchone()[0]


def totals(conn: sqlite3.Connection) -> dict[str, int]:
    """Entity totals; open defects are those not Resolved or Closed."""
    return {
        "requirements": _count(conn, "SELECT COUNT(*) FROM requirements"),
        "test_cases": _count(conn, "SELECT COUNT(*) FROM test_cases"),
        "executions": _count(conn, "SELECT COUNT(*) FROM test_executions"),
        "open_defects": _count(conn, "SELECT COUNT(*) FROM defects WHERE status NOT IN ('Resolved', 'Closed')"),
    }


def coverage_counts(conn: sqlite3.Connection) -> tuple[int, int]:
    """(covered, total) over non-retired requirements."""
    row = conn.execute(
        "SELECT COALESCE(SUM(EXISTS(SELECT 1 FROM requirement_test_cases l WHERE l.requirement_id = r.id)), 0),"
        " COUNT(*) FROM requirements r WHERE r.status <> 'Retired'"
    ).fetchone()
    return int(row[0]), int(row[1])


def latest_result_counts(conn: sqlite3.Connection) -> dict[str, int]:
    """Count of test cases by the result of their latest execution."""
    rows = conn.execute(f"SELECT e.result, COUNT(*) AS n {_LATEST_BY_CASE} GROUP BY e.result").fetchall()
    return {r["result"]: r["n"] for r in rows}


def group_counts(conn: sqlite3.Connection, column: str) -> dict[str, int]:
    """Defect counts grouped by an allow-listed column."""
    if column not in {"severity", "status"}:
        raise ValueError("unsupported column")
    rows = conn.execute(f"SELECT {column} AS k, COUNT(*) AS n FROM defects GROUP BY {column}").fetchall()
    return {r["k"]: r["n"] for r in rows}
