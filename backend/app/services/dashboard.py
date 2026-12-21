"""Dashboard metric calculations."""
import sqlite3
from typing import Any

from app.repositories import dashboard as repo

SEVERITIES = ("Low", "Medium", "High", "Critical")
DEFECT_STATUSES = ("Open", "In Progress", "Resolved", "Closed", "Reopened")
RESULTS = ("Pass", "Fail", "Blocked", "Skipped")


def percentage(part: int, whole: int) -> float | None:
    """Percentage rounded to 2 decimals, or None when the denominator is zero."""
    if whole == 0:
        return None
    return round(part / whole * 100, 2)


def summary(conn: sqlite3.Connection) -> dict[str, Any]:
    """Compose FR-DASH metrics; empty database yields zeros and null percentages."""
    totals = repo.totals(conn)
    covered, req_total = repo.coverage_counts(conn)
    latest = repo.latest_result_counts(conn)
    executed = sum(latest.values())
    severity = repo.group_counts(conn, "severity")
    status = repo.group_counts(conn, "status")
    latest_results = {r: latest.get(r, 0) for r in RESULTS}
    latest_results["NotRun"] = totals["test_cases"] - executed
    return {
        "totals": totals,
        "requirement_coverage_pct": percentage(covered, req_total),
        "pass_rate_pct": percentage(latest.get("Pass", 0), executed),
        "latest_results": latest_results,
        "defects_by_severity": {s: severity.get(s, 0) for s in SEVERITIES},
        "defects_by_status": {s: status.get(s, 0) for s in DEFECT_STATUSES},
    }
