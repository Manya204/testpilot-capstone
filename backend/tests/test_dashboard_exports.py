"""Dashboard metrics (FR-DASH) and CSV exports."""
from app.services.dashboard import percentage
from app.services.exports import neutralise

API = "/api/v1"


def test_empty_database_returns_zeros_and_null_percentages(client, admin_headers):
    body = client.get(f"{API}/dashboard/summary", headers=admin_headers).json()
    assert body["totals"] == {"requirements": 0, "test_cases": 0, "executions": 0, "open_defects": 0}
    assert body["requirement_coverage_pct"] is None and body["pass_rate_pct"] is None
    assert body["latest_results"]["NotRun"] == 0


def test_summary_uses_latest_execution_per_test_case(client, factory, admin_headers):
    req_covered = factory.requirement(title="Covered")
    factory.requirement(title="Uncovered")
    tc1 = factory.test_case(requirement_ids=[req_covered["id"]])
    tc2 = factory.test_case(title="Second")
    factory.test_case(title="Never run")
    factory.execution(tc1["id"], "Fail")
    factory.execution(tc1["id"], "Pass")
    factory.execution(tc2["id"], "Fail")
    factory.defect(severity="High")
    closed = factory.defect(severity="Low")
    for status in ("Resolved", "Closed"):
        client.post(f"{API}/defects/{closed['id']}/transition", json={"status": status}, headers=admin_headers)

    body = client.get(f"{API}/dashboard/summary", headers=admin_headers).json()
    assert body["totals"] == {"requirements": 2, "test_cases": 3, "executions": 3, "open_defects": 1}
    assert body["requirement_coverage_pct"] == 50.0
    assert body["pass_rate_pct"] == 50.0
    assert body["latest_results"] == {"Pass": 1, "Fail": 1, "Blocked": 0, "Skipped": 0, "NotRun": 1}
    assert body["defects_by_severity"]["High"] == 1 and body["defects_by_status"]["Closed"] == 1


def test_retired_requirements_excluded_from_coverage(client, factory, admin_headers):
    factory.requirement(status="Retired")
    assert client.get(f"{API}/dashboard/summary", headers=admin_headers).json()["requirement_coverage_pct"] is None


def test_percentage_helper_boundaries():
    assert percentage(0, 0) is None
    assert percentage(1, 3) == 33.33
    assert percentage(5, 5) == 100.0


def test_neutralise_prefixes_formula_cells():
    for dangerous in ("=1+1", "+1", "-1", "@SUM(A1)", "\tcmd"):
        assert neutralise(dangerous).startswith("'")
    assert neutralise("safe") == "safe" and neutralise(None) == "" and neutralise(5) == "5"


def test_requirements_csv_headers_and_injection_protection(client, factory, admin_headers):
    factory.requirement(title="=HYPERLINK(\"http://example.test\")")
    resp = client.get(f"{API}/exports/requirements.csv", headers=admin_headers)
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/csv")
    assert resp.headers["content-disposition"] == 'attachment; filename="requirements.csv"'
    lines = resp.text.splitlines()
    assert lines[0].startswith("req_key,title")
    assert "'=HYPERLINK" in resp.text


def test_traceability_csv_columns_and_open_defects(client, factory, admin_headers):
    req = factory.requirement()
    factory.requirement(title="Unlinked requirement")
    tc = factory.test_case(requirement_ids=[req["id"]])
    ex = factory.execution(tc["id"], "Fail")
    factory.defect(execution_id=ex["id"])
    resp = client.get(f"{API}/exports/traceability.csv", headers=admin_headers)
    lines = resp.text.splitlines()
    assert lines[0] == "req_key,req_title,tc_key,tc_title,latest_result,latest_executed_at,open_defect_keys"
    assert len(lines) == 3
    assert lines[1].startswith("REQ-001,") and "Fail" in lines[1] and lines[1].endswith("DEF-001")
    assert lines[2].startswith("REQ-002,")


def test_other_exports_return_csv(client, factory, admin_headers):
    tc = factory.test_case()
    factory.execution(tc["id"])
    factory.defect()
    for name in ("test-cases", "executions", "defects"):
        resp = client.get(f"{API}/exports/{name}.csv", headers=admin_headers)
        assert resp.status_code == 200 and len(resp.text.splitlines()) == 2


def test_exports_require_authentication(client):
    assert client.get(f"{API}/exports/defects.csv").status_code == 401
