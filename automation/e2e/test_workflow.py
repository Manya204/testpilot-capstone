"""E2E: dashboard, requirement, test case, execution, defect and CSV export workflows."""
from __future__ import annotations

import csv
import io
import re

import pytest
from playwright.sync_api import expect

from helpers import seed_defect, seed_execution, seed_requirement, seed_test_case, unique

pytestmark = pytest.mark.workflow


def _metric(page, label: str):
    return page.locator("div.metric").filter(has=page.locator("dt", has_text=re.compile(f"^{re.escape(label)}$"))).locator("dd")


def test_dashboard_totals_match_api_summary(stack, api, admin_page, admin_headers, shot):
    # Arrange
    requirement = seed_requirement(api, admin_headers)
    test_case = seed_test_case(api, admin_headers, [requirement["id"]])
    seed_execution(api, admin_headers, test_case["id"], "Pass")

    # Act
    admin_page.goto(f"{stack.ui_url}/#/")
    admin_page.reload()
    summary = api.get("/dashboard/summary", headers=admin_headers).json()

    # Assert
    expect(admin_page.get_by_role("heading", name="Dashboard", level=1)).to_be_visible()
    expect(_metric(admin_page, "Requirements")).to_have_text(str(summary["totals"]["requirements"]))
    expect(_metric(admin_page, "Test cases")).to_have_text(str(summary["totals"]["test_cases"]))
    expect(_metric(admin_page, "Executions")).to_have_text(str(summary["totals"]["executions"]))
    expect(_metric(admin_page, "Open defects")).to_have_text(str(summary["totals"]["open_defects"]))
    shot(admin_page, "wf-01-dashboard")


def test_create_requirement_via_ui(admin_page, api, admin_headers, shot):
    # Arrange
    title = unique("E2E UI requirement")
    admin_page.get_by_role("link", name="Requirements").click()
    admin_page.get_by_role("button", name="New requirement").click()
    form = admin_page.get_by_role("form", name="New requirement")

    # Act
    form.get_by_label("Title").fill(title)
    form.get_by_label("Description").fill("Created by the E2E suite.")
    form.get_by_label("Priority").select_option("High")
    form.get_by_role("button", name="Save requirement").click()

    # Assert
    expect(admin_page.get_by_text("Requirement saved.")).to_be_visible()
    expect(admin_page.get_by_role("row").filter(has_text=title)).to_be_visible()
    found = api.get("/requirements", params={"q": title}, headers=admin_headers).json()["items"]
    assert [r["priority"] for r in found] == ["High"]
    shot(admin_page, "wf-02-requirement-created")


def test_create_requirement_with_empty_title_is_rejected(admin_page):
    # Arrange
    posts: list[str] = []
    admin_page.on("request", lambda r: posts.append(r.url) if r.method == "POST" else None)
    admin_page.get_by_role("link", name="Requirements").click()
    admin_page.get_by_role("button", name="New requirement").click()
    form = admin_page.get_by_role("form", name="New requirement")

    # Act
    form.get_by_role("button", name="Save requirement").click()

    # Assert
    expect(form.locator(".field-error").first).to_be_visible()
    assert posts == []


def test_create_test_case_linked_to_requirement_via_ui(admin_page, api, admin_headers, shot):
    # Arrange
    requirement = seed_requirement(api, admin_headers)
    title = unique("E2E UI test case")
    admin_page.get_by_role("link", name="Test Cases").click()
    admin_page.get_by_role("button", name="New test case").click()
    form = admin_page.get_by_role("form", name="New test case")

    # Act
    form.get_by_label("Title").fill(title)
    form.get_by_label("Steps").fill("1. Do a thing")
    form.get_by_label("Expected result").fill("Thing is done")
    form.get_by_label(requirement["title"]).check()
    form.get_by_role("button", name="Save test case").click()

    # Assert
    expect(admin_page.get_by_text("Test case saved.")).to_be_visible()
    expect(admin_page.get_by_role("row").filter(has_text=title)).to_be_visible()
    trace = api.get(f"/requirements/{requirement['id']}/traceability", headers=admin_headers).json()
    assert [t["title"] for t in trace["test_cases"]] == [title]
    shot(admin_page, "wf-03-test-case-created")


def test_record_execution_via_ui_appears_in_history(stack, admin_page, api, admin_headers, shot):
    # Arrange
    test_case = seed_test_case(api, admin_headers)
    admin_page.get_by_role("link", name="Test Cases").click()
    admin_page.get_by_role("search", name="Filter test cases").get_by_label("Search").fill(test_case["title"])
    admin_page.get_by_role("button", name=f"View {test_case['tc_key']}").click()
    details = admin_page.get_by_role("region", name=f"Details for {test_case['tc_key']}")
    form = details.get_by_role("form", name="Record execution")

    # Act
    form.get_by_label("Result").select_option("Fail")
    form.get_by_label("Environment").fill("e2e-ui-env")
    form.get_by_label("Build version").fill("9.9.9-e2e")
    form.get_by_role("button", name="Record result").click()

    # Assert
    expect(details.get_by_text("Fail", exact=False).first).to_be_visible()
    executions = api.get("/executions", params={"test_case_id": test_case["id"]}, headers=admin_headers).json()["items"]
    assert [(e["result"], e["environment"], e["build_version"]) for e in executions] == [("Fail", "e2e-ui-env", "9.9.9-e2e")]
    admin_page.get_by_role("link", name="Executions").click()
    admin_page.get_by_label("Filter by test case ID").fill(str(test_case["id"]))
    expect(admin_page.get_by_role("row").filter(has_text="e2e-ui-env")).to_contain_text("Fail")
    shot(admin_page, "wf-04-execution-recorded")


def test_defect_lifecycle_via_ui(admin_page, api, admin_headers, shot):
    # Arrange
    test_case = seed_test_case(api, admin_headers)
    execution = seed_execution(api, admin_headers, test_case["id"], "Fail")
    title = unique("E2E UI defect")
    admin_page.get_by_role("link", name="Defects").click()
    admin_page.get_by_role("button", name="New defect").click()
    form = admin_page.get_by_role("form", name="New defect")

    # Act: create
    form.get_by_label("Title").fill(title)
    form.get_by_label("Description").fill("Raised by the E2E suite.")
    form.get_by_label("Severity").select_option("High")
    form.get_by_label("Execution ID").fill(str(execution["id"]))
    form.get_by_role("button", name="Save defect").click()
    expect(admin_page.get_by_text("Defect saved.")).to_be_visible()
    defect = api.get("/defects", params={"execution_id": execution["id"]}, headers=admin_headers).json()["items"][0]
    admin_page.get_by_label("Filter by execution ID").fill(str(execution["id"]))
    admin_page.get_by_role("button", name=f"View {defect['def_key']}").click()
    details = admin_page.get_by_role("region", name=f"Details for {defect['def_key']}")

    # Assert: new defect is Open, traceable and offers only valid transitions
    expect(details.locator("strong")).to_have_text("Open")
    expect(details.get_by_text(f"Execution #{execution['id']}")).to_be_visible()
    expect(details.get_by_role("button", name="Move to Closed")).to_have_count(0)
    shot(admin_page, "wf-05-defect-open")

    # Act / Assert: Open -> In Progress -> Resolved
    details.get_by_role("button", name="Move to In Progress").click()
    expect(details.locator("strong")).to_have_text("In Progress")
    details.get_by_role("button", name="Move to Resolved").click()
    expect(details.locator("strong")).to_have_text("Resolved")
    assert api.get(f"/defects/{defect['id']}", headers=admin_headers).json()["status"] == "Resolved"
    shot(admin_page, "wf-06-defect-resolved")


@pytest.fixture(scope="module")
def export_data(stack, admin_headers):
    """Synthetic requirement -> test case -> execution -> defect chain for export checks."""
    import httpx

    with httpx.Client(base_url=f"{stack.api_url}/api/v1", timeout=15) as client:
        requirement = seed_requirement(client, admin_headers)
        formula = seed_requirement(client, admin_headers, title="=1+1 synthetic-formula")
        test_case = seed_test_case(client, admin_headers, [requirement["id"]])
        execution = seed_execution(client, admin_headers, test_case["id"], "Fail")
        defect = seed_defect(client, admin_headers, execution["id"])
    return {"requirement": requirement, "formula": formula, "test_case": test_case,
            "execution": execution, "defect": defect}


def _download_rows(page, label: str, expected_filename: str) -> list[list[str]]:
    page.get_by_role("link", name="Reports").click()
    with page.expect_download() as info:
        page.get_by_role("button", name=f"Export {label} CSV").click()
    download = info.value
    assert download.suggested_filename == expected_filename
    text = open(download.path(), encoding="utf-8-sig").read()
    return list(csv.reader(io.StringIO(text)))


@pytest.mark.parametrize(
    ("label", "filename", "entity", "key"),
    [
        ("Requirements", "requirements.csv", "requirement", "req_key"),
        ("Test cases", "test-cases.csv", "test_case", "tc_key"),
        ("Defects", "defects.csv", "defect", "def_key"),
        ("Traceability matrix", "traceability.csv", "requirement", "req_key"),
    ],
)
def test_csv_export_downloads_seeded_data(admin_page, export_data, label, filename, entity, key):
    # Act
    rows = _download_rows(admin_page, label, filename)

    # Assert
    assert len(rows) >= 2, "expected a header row and at least one data row"
    flat = {cell for row in rows for cell in row}
    assert export_data[entity][key] in flat


def test_executions_csv_export_contains_seeded_execution(admin_page, export_data):
    # Act
    rows = _download_rows(admin_page, "Executions", "executions.csv")

    # Assert
    assert any("Fail" in row and "e2e-env" in row for row in rows)


def test_csv_export_neutralises_spreadsheet_formulas(admin_page, export_data):
    # Act
    rows = _download_rows(admin_page, "Requirements", "requirements.csv")

    # Assert
    cells = [cell for row in rows for cell in row if "synthetic-formula" in cell]
    assert cells, "formula-like requirement title missing from export"
    assert all(not cell.startswith(("=", "+", "-", "@")) for cell in cells), cells
