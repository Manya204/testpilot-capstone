"""Defect lifecycle, traceability and reference rules (FR-DEF)."""
import pytest

API = "/api/v1"


def _transition(client, headers, defect_id, status):
    return client.post(f"{API}/defects/{defect_id}/transition", json={"status": status}, headers=headers)


def test_create_defect_starts_open_with_key(factory):
    defect = factory.defect()
    assert defect["def_key"] == "DEF-001" and defect["status"] == "Open"
    assert defect["trace"] is None


def test_defect_trace_links_execution_test_case_and_requirement(factory):
    req = factory.requirement()
    tc = factory.test_case(requirement_ids=[req["id"]])
    ex = factory.execution(tc["id"], "Fail")
    defect = factory.defect(execution_id=ex["id"])
    assert defect["trace"]["execution"]["id"] == ex["id"]
    assert defect["trace"]["test_case"]["tc_key"] == tc["tc_key"]
    assert defect["trace"]["requirements"][0]["req_key"] == req["req_key"]


def test_unknown_execution_or_assignee_returns_422(client, admin_headers):
    base = {"title": "d", "severity": "Low"}
    assert client.post(f"{API}/defects", json={**base, "execution_id": 99}, headers=admin_headers).status_code == 422
    assert client.post(f"{API}/defects", json={**base, "assigned_to": 99}, headers=admin_headers).status_code == 422


@pytest.mark.parametrize(
    "path",
    [
        ["In Progress", "Resolved", "Closed", "Reopened", "In Progress"],
        ["Resolved", "Reopened"],
    ],
)
def test_allowed_transition_sequences(client, factory, admin_headers, path):
    defect = factory.defect()
    for status in path:
        resp = _transition(client, admin_headers, defect["id"], status)
        assert resp.status_code == 200 and resp.json()["status"] == status


@pytest.mark.parametrize("target", ["Closed", "Reopened", "Open"])
def test_disallowed_transitions_from_open_return_422(client, factory, admin_headers, target):
    defect = factory.defect()
    assert _transition(client, admin_headers, defect["id"], target).status_code == 422


def test_unknown_status_value_returns_422(client, factory, admin_headers):
    defect = factory.defect()
    assert _transition(client, admin_headers, defect["id"], "Done").status_code == 422


def test_patch_assigns_and_clears_assignee(client, factory, admin_headers):
    defect = factory.defect()
    me = client.get(f"{API}/auth/me", headers=admin_headers).json()
    assigned = client.patch(f"{API}/defects/{defect['id']}", json={"assigned_to": me["id"]}, headers=admin_headers)
    cleared = client.patch(f"{API}/defects/{defect['id']}", json={"assigned_to": None}, headers=admin_headers)
    assert assigned.json()["assigned_to"] == me["id"]
    assert cleared.json()["assigned_to"] is None


def test_patch_does_not_allow_status_change(client, factory, admin_headers):
    defect = factory.defect()
    resp = client.patch(f"{API}/defects/{defect['id']}", json={"status": "Closed"}, headers=admin_headers)
    assert resp.status_code == 422


def test_execution_delete_blocked_while_defect_references_it(client, factory, admin_headers):
    ex = factory.execution(factory.test_case()["id"], "Fail")
    defect = factory.defect(execution_id=ex["id"])
    assert client.delete(f"{API}/executions/{ex['id']}", headers=admin_headers).status_code == 409
    detail = client.get(f"{API}/executions/{ex['id']}", headers=admin_headers).json()
    assert detail["defects"][0]["id"] == defect["id"]
    assert client.delete(f"{API}/defects/{defect['id']}", headers=admin_headers).status_code == 204
    assert client.delete(f"{API}/executions/{ex['id']}", headers=admin_headers).status_code == 204


def test_defect_filters(client, factory, admin_headers):
    factory.defect(severity="Low")
    factory.defect(severity="Critical")
    resp = client.get(f"{API}/defects?severity=Critical", headers=admin_headers).json()
    assert resp["total"] == 1 and resp["items"][0]["severity"] == "Critical"
