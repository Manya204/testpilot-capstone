"""Requirements, test cases, links, executions (FR-REQ / FR-TC / FR-EXEC)."""
API = "/api/v1"


def test_create_requirement_generates_key_and_defaults(client, factory):
    req = factory.requirement()
    assert req["req_key"] == "REQ-001"
    assert req["status"] == "Draft" and req["linked_test_case_count"] == 0


def test_requirement_validation_rejects_bad_input(client, admin_headers):
    bad = [
        {"title": "", "priority": "High"},
        {"title": "x" * 201, "priority": "High"},
        {"title": "ok", "priority": "Urgent"},
        {"title": "ok", "priority": "High", "unexpected": 1},
    ]
    for payload in bad:
        assert client.post(f"{API}/requirements", json=payload, headers=admin_headers).status_code == 422


def test_requirement_title_boundary_200_accepted(client, admin_headers):
    resp = client.post(f"{API}/requirements", json={"title": "x" * 200, "priority": "Low"}, headers=admin_headers)
    assert resp.status_code == 201


def test_list_filters_search_and_pagination(client, factory, admin_headers):
    factory.requirement(title="Login works", priority="High")
    factory.requirement(title="Reports export", priority="Low", status="Approved")
    by_status = client.get(f"{API}/requirements?status=Approved", headers=admin_headers).json()
    by_q = client.get(f"{API}/requirements?q=login", headers=admin_headers).json()
    wildcard = client.get(f"{API}/requirements?q=%25", headers=admin_headers).json()
    paged = client.get(f"{API}/requirements?limit=1&offset=1", headers=admin_headers).json()
    assert by_status["total"] == 1 and by_status["items"][0]["title"] == "Reports export"
    assert by_q["total"] == 1
    assert wildcard["total"] == 0
    assert paged["total"] == 2 and len(paged["items"]) == 1 and paged["limit"] == 1


def test_pagination_and_enum_filters_are_validated(client, admin_headers):
    assert client.get(f"{API}/requirements?limit=101", headers=admin_headers).status_code == 422
    assert client.get(f"{API}/requirements?limit=0", headers=admin_headers).status_code == 422
    assert client.get(f"{API}/requirements?offset=-1", headers=admin_headers).status_code == 422
    assert client.get(f"{API}/requirements?status=Nope", headers=admin_headers).status_code == 422


def test_patch_requirement_updates_only_given_fields(client, factory, admin_headers):
    req = factory.requirement()
    resp = client.patch(f"{API}/requirements/{req['id']}", json={"status": "Approved"}, headers=admin_headers)
    assert resp.status_code == 200
    assert resp.json()["status"] == "Approved" and resp.json()["title"] == req["title"]


def test_missing_requirement_returns_404(client, admin_headers):
    assert client.get(f"{API}/requirements/999", headers=admin_headers).status_code == 404


def test_link_is_idempotent_and_blocks_delete(client, factory, admin_headers):
    req, tc = factory.requirement(), factory.test_case()
    url = f"{API}/requirements/{req['id']}/test-cases/{tc['id']}"
    assert client.put(url, headers=admin_headers).status_code == 200
    again = client.put(url, headers=admin_headers)
    assert again.status_code == 200 and again.json()["linked_test_case_count"] == 1
    assert client.delete(f"{API}/requirements/{req['id']}", headers=admin_headers).status_code == 409
    assert client.delete(url, headers=admin_headers).status_code == 204
    assert client.delete(url, headers=admin_headers).status_code == 404
    assert client.delete(f"{API}/requirements/{req['id']}", headers=admin_headers).status_code == 204


def test_link_unknown_test_case_returns_404(client, factory, admin_headers):
    req = factory.requirement()
    assert client.put(f"{API}/requirements/{req['id']}/test-cases/999", headers=admin_headers).status_code == 404


def test_test_case_create_with_requirement_ids_links_them(client, factory):
    req = factory.requirement()
    tc = factory.test_case(requirement_ids=[req["id"], req["id"]])
    assert tc["tc_key"] == "TC-001"
    assert [r["id"] for r in tc["requirements"]] == [req["id"]]
    assert tc["latest_execution"] is None


def test_test_case_unknown_requirement_ids_returns_422(client, admin_headers):
    payload = {"title": "t", "steps": "s", "expected_result": "e", "priority": "Low", "requirement_ids": [99]}
    assert client.post(f"{API}/test-cases", json=payload, headers=admin_headers).status_code == 422


def test_test_case_requires_steps_and_expected_result(client, admin_headers):
    payload = {"title": "t", "steps": "  ", "expected_result": "e", "priority": "Low"}
    assert client.post(f"{API}/test-cases", json=payload, headers=admin_headers).status_code == 422


def test_test_case_filter_by_requirement(client, factory, admin_headers):
    req = factory.requirement()
    factory.test_case(requirement_ids=[req["id"]])
    factory.test_case(title="Unlinked")
    resp = client.get(f"{API}/test-cases?requirement_id={req['id']}", headers=admin_headers).json()
    assert resp["total"] == 1


def test_execution_records_session_user_and_updates_latest(client, factory, admin_headers):
    tc = factory.test_case()
    first = factory.execution(tc["id"], "Fail", environment="staging-demo", build_version="0.1.0")
    second = factory.execution(tc["id"], "Pass")
    me = client.get(f"{API}/auth/me", headers=admin_headers).json()
    assert first["executed_by"] == me["id"] and first["environment"] == "staging-demo"
    detail = client.get(f"{API}/test-cases/{tc['id']}", headers=admin_headers).json()
    assert detail["latest_execution"]["id"] == second["id"]
    assert detail["latest_execution"]["result"] == "Pass"


def test_execution_invalid_result_and_unknown_test_case(client, factory, admin_headers):
    tc = factory.test_case()
    bad = client.post(f"{API}/test-cases/{tc['id']}/executions", json={"result": "Maybe"}, headers=admin_headers)
    missing = client.post(f"{API}/test-cases/999/executions", json={"result": "Pass"}, headers=admin_headers)
    assert bad.status_code == 422 and missing.status_code == 404


def test_deprecated_test_case_cannot_be_executed(client, factory, admin_headers):
    tc = factory.test_case(status="Deprecated")
    resp = client.post(f"{API}/test-cases/{tc['id']}/executions", json={"result": "Pass"}, headers=admin_headers)
    assert resp.status_code == 422


def test_executions_are_immutable(client, factory, admin_headers):
    ex = factory.execution(factory.test_case()["id"])
    assert client.patch(f"{API}/executions/{ex['id']}", json={"result": "Fail"}, headers=admin_headers).status_code == 405
    assert client.put(f"{API}/executions/{ex['id']}", json={"result": "Fail"}, headers=admin_headers).status_code == 405


def test_execution_filters_and_date_validation(client, factory, admin_headers):
    tc = factory.test_case()
    factory.execution(tc["id"], "Pass")
    factory.execution(tc["id"], "Fail")
    only_fail = client.get(f"{API}/executions?result=Fail&test_case_id={tc['id']}", headers=admin_headers).json()
    future = client.get(f"{API}/executions?from=2999-01-01", headers=admin_headers).json()
    bad_date = client.get(f"{API}/executions?from=yesterday", headers=admin_headers)
    assert only_fail["total"] == 1 and future["total"] == 0
    assert bad_date.status_code == 422


def test_test_case_delete_blocked_by_executions(client, factory, admin_headers):
    tc = factory.test_case()
    factory.execution(tc["id"])
    assert client.delete(f"{API}/test-cases/{tc['id']}", headers=admin_headers).status_code == 409
    lone = factory.test_case(title="Lone")
    assert client.delete(f"{API}/test-cases/{lone['id']}", headers=admin_headers).status_code == 204


def test_traceability_shows_null_then_latest_execution(client, factory, admin_headers):
    req = factory.requirement()
    tc = factory.test_case(requirement_ids=[req["id"]])
    url = f"{API}/requirements/{req['id']}/traceability"
    before = client.get(url, headers=admin_headers).json()
    assert before["test_cases"][0]["latest_execution"] is None
    factory.execution(tc["id"], "Pass")
    after = client.get(url, headers=admin_headers).json()
    assert after["requirement"]["req_key"] == req["req_key"]
    assert after["test_cases"][0]["latest_execution"]["result"] == "Pass"
