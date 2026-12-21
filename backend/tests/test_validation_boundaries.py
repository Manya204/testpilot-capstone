"""Boundary, negative and not-found tests for request validation (synthetic data only).

Traceability: input validation rules in app/schemas and app/deps (pagination).
"""
import pytest

API = "/api/v1"


def _tc_payload(**over):
    return {
        "title": "Synthetic case",
        "steps": "Step one",
        "expected_result": "Expected",
        "priority": "Low",
        **over,
    }


# ---- Title length boundaries -------------------------------------------------------------


@pytest.mark.parametrize(
    ("path", "payload_factory"),
    [
        ("/requirements", lambda t: {"title": t, "priority": "Low"}),
        ("/test-cases", lambda t: _tc_payload(title=t)),
        ("/defects", lambda t: {"title": t, "severity": "Low"}),
    ],
)
class TestTitleBoundaries:
    def test_title_of_200_characters_is_accepted(self, client, admin_headers, path, payload_factory):
        resp = client.post(f"{API}{path}", json=payload_factory("a" * 200), headers=admin_headers)
        assert resp.status_code == 201

    def test_title_of_201_characters_is_rejected(self, client, admin_headers, path, payload_factory):
        resp = client.post(f"{API}{path}", json=payload_factory("a" * 201), headers=admin_headers)
        assert resp.status_code == 422

    def test_whitespace_only_title_is_rejected(self, client, admin_headers, path, payload_factory):
        resp = client.post(f"{API}{path}", json=payload_factory("   "), headers=admin_headers)
        assert resp.status_code == 422

    def test_title_of_one_character_is_accepted(self, client, admin_headers, path, payload_factory):
        resp = client.post(f"{API}{path}", json=payload_factory("x"), headers=admin_headers)
        assert resp.status_code == 201


# ---- Long text boundaries ----------------------------------------------------------------


def test_test_case_steps_of_5000_accepted_and_5001_rejected(client, admin_headers):
    ok = client.post(f"{API}/test-cases", json=_tc_payload(steps="s" * 5000), headers=admin_headers)
    too_long = client.post(f"{API}/test-cases", json=_tc_payload(steps="s" * 5001), headers=admin_headers)
    assert ok.status_code == 201
    assert too_long.status_code == 422


@pytest.mark.parametrize("field", ["steps", "expected_result"])
def test_test_case_required_text_rejects_whitespace_only(client, admin_headers, field):
    resp = client.post(f"{API}/test-cases", json=_tc_payload(**{field: "   "}), headers=admin_headers)
    assert resp.status_code == 422


def test_requirement_description_of_5000_accepted_and_5001_rejected(client, admin_headers):
    ok = client.post(
        f"{API}/requirements", json={"title": "R", "priority": "Low", "description": "d" * 5000}, headers=admin_headers
    )
    too_long = client.post(
        f"{API}/requirements", json={"title": "R", "priority": "Low", "description": "d" * 5001}, headers=admin_headers
    )
    assert ok.status_code == 201
    assert too_long.status_code == 422


def test_test_case_requirement_ids_of_zero_or_negative_are_rejected(client, admin_headers):
    for bad_id in (0, -1):
        resp = client.post(
            f"{API}/test-cases", json=_tc_payload(requirement_ids=[bad_id]), headers=admin_headers
        )
        assert resp.status_code == 422


def test_test_case_requirement_ids_more_than_100_are_rejected(client, admin_headers):
    resp = client.post(
        f"{API}/test-cases", json=_tc_payload(requirement_ids=list(range(1, 102))), headers=admin_headers
    )
    assert resp.status_code == 422


def test_test_case_duplicate_requirement_ids_are_linked_once(client, factory):
    req = factory.requirement()
    tc = factory.test_case(requirement_ids=[req["id"], req["id"]])
    assert [r["id"] for r in tc["requirements"]] == [req["id"]]


# ---- Execution field boundaries ----------------------------------------------------------


@pytest.mark.parametrize("field", ["environment", "build_version"])
def test_execution_short_text_100_accepted_and_101_rejected(client, factory, admin_headers, field):
    tc = factory.test_case()
    url = f"{API}/test-cases/{tc['id']}/executions"
    ok = client.post(url, json={"result": "Pass", field: "e" * 100}, headers=admin_headers)
    too_long = client.post(url, json={"result": "Pass", field: "e" * 101}, headers=admin_headers)
    assert ok.status_code == 201
    assert too_long.status_code == 422


def test_execution_notes_5000_accepted_and_5001_rejected(client, factory, admin_headers):
    tc = factory.test_case()
    url = f"{API}/test-cases/{tc['id']}/executions"
    ok = client.post(url, json={"result": "Skipped", "notes": "n" * 5000}, headers=admin_headers)
    too_long = client.post(url, json={"result": "Skipped", "notes": "n" * 5001}, headers=admin_headers)
    assert ok.status_code == 201
    assert too_long.status_code == 422


@pytest.mark.parametrize("result", ["Pass", "Fail", "Blocked", "Skipped"])
def test_execution_accepts_every_valid_result(client, factory, admin_headers, result):
    tc = factory.test_case()
    resp = client.post(f"{API}/test-cases/{tc['id']}/executions", json={"result": result}, headers=admin_headers)
    assert resp.status_code == 201
    assert resp.json()["result"] == result


@pytest.mark.parametrize("result", ["pass", "PASS", "", "Passed", None])
def test_execution_rejects_case_variants_and_unknown_results(client, factory, admin_headers, result):
    tc = factory.test_case()
    resp = client.post(f"{API}/test-cases/{tc['id']}/executions", json={"result": result}, headers=admin_headers)
    assert resp.status_code == 422


def test_execution_missing_result_returns_422(client, factory, admin_headers):
    tc = factory.test_case()
    resp = client.post(f"{API}/test-cases/{tc['id']}/executions", json={}, headers=admin_headers)
    assert resp.status_code == 422


# ---- Enum / unknown-field negatives ------------------------------------------------------


@pytest.mark.parametrize("priority", ["low", "Urgent", "", None, 1])
def test_invalid_priority_is_rejected(client, admin_headers, priority):
    resp = client.post(f"{API}/requirements", json={"title": "R", "priority": priority}, headers=admin_headers)
    assert resp.status_code == 422


@pytest.mark.parametrize("path", ["/requirements", "/test-cases", "/defects"])
def test_create_rejects_unknown_fields(client, admin_headers, path):
    payloads = {
        "/requirements": {"title": "R", "priority": "Low", "is_admin": True},
        "/test-cases": _tc_payload(created_by=1),
        "/defects": {"title": "D", "severity": "Low", "status": "Closed"},
    }
    resp = client.post(f"{API}{path}", json=payloads[path], headers=admin_headers)
    assert resp.status_code == 422


def test_patch_requirement_rejects_invalid_status_and_unknown_field(client, factory, admin_headers):
    req = factory.requirement()
    bad_status = client.patch(f"{API}/requirements/{req['id']}", json={"status": "Done"}, headers=admin_headers)
    unknown = client.patch(f"{API}/requirements/{req['id']}", json={"req_key": "REQ-999"}, headers=admin_headers)
    assert bad_status.status_code == 422
    assert unknown.status_code == 422


def test_patch_test_case_rejects_invalid_status(client, factory, admin_headers):
    tc = factory.test_case()
    resp = client.patch(f"{API}/test-cases/{tc['id']}", json={"status": "Archived"}, headers=admin_headers)
    assert resp.status_code == 422


def test_patch_test_case_title_boundary(client, factory, admin_headers):
    tc = factory.test_case()
    ok = client.patch(f"{API}/test-cases/{tc['id']}", json={"title": "t" * 200}, headers=admin_headers)
    too_long = client.patch(f"{API}/test-cases/{tc['id']}", json={"title": "t" * 201}, headers=admin_headers)
    assert ok.status_code == 200
    assert too_long.status_code == 422


# ---- Pagination boundaries ---------------------------------------------------------------


@pytest.mark.parametrize("path", ["/requirements", "/test-cases", "/executions", "/defects", "/users"])
class TestPaginationBoundaries:
    def test_limit_100_is_accepted(self, client, admin_headers, path):
        resp = client.get(f"{API}{path}?limit=100", headers=admin_headers)
        assert resp.status_code == 200
        assert resp.json()["limit"] == 100

    def test_limit_1_is_accepted(self, client, admin_headers, path):
        assert client.get(f"{API}{path}?limit=1", headers=admin_headers).status_code == 200

    @pytest.mark.parametrize("limit", [0, 101, -1, "abc"])
    def test_invalid_limit_is_rejected(self, client, admin_headers, path, limit):
        assert client.get(f"{API}{path}?limit={limit}", headers=admin_headers).status_code == 422

    def test_negative_offset_is_rejected(self, client, admin_headers, path):
        assert client.get(f"{API}{path}?offset=-1", headers=admin_headers).status_code == 422

    def test_offset_beyond_total_returns_empty_page(self, client, admin_headers, path):
        resp = client.get(f"{API}{path}?offset=1000", headers=admin_headers)
        assert resp.status_code == 200
        assert resp.json()["items"] == []


def test_default_pagination_is_25_and_zero(client, admin_headers):
    body = client.get(f"{API}/requirements", headers=admin_headers).json()
    assert (body["limit"], body["offset"]) == (25, 0)


def test_pagination_pages_do_not_overlap(client, factory, admin_headers):
    for i in range(3):
        factory.requirement(title=f"Paged requirement {i}")
    first = client.get(f"{API}/requirements?limit=2&offset=0", headers=admin_headers).json()
    second = client.get(f"{API}/requirements?limit=2&offset=2", headers=admin_headers).json()
    first_ids = {r["id"] for r in first["items"]}
    second_ids = {r["id"] for r in second["items"]}
    assert first["total"] == second["total"] == 3
    assert len(first_ids) == 2 and len(second_ids) == 1
    assert first_ids.isdisjoint(second_ids)


# ---- Filter / path parameter negatives ---------------------------------------------------


@pytest.mark.parametrize(
    "query",
    ["test_case_id=0", "executed_by=0", "test_case_id=abc", "result=Maybe", "from=not-a-date", "to=2024-13-45"],
)
def test_execution_list_rejects_invalid_filters(client, admin_headers, query):
    assert client.get(f"{API}/executions?{query}", headers=admin_headers).status_code == 422


@pytest.mark.parametrize("query", ["assigned_to=0", "execution_id=0", "status=Done", "severity=Severe"])
def test_defect_list_rejects_invalid_filters(client, admin_headers, query):
    assert client.get(f"{API}/defects?{query}", headers=admin_headers).status_code == 422


def test_search_query_of_101_characters_is_rejected(client, admin_headers):
    assert client.get(f"{API}/requirements?q={'q' * 100}", headers=admin_headers).status_code == 200
    assert client.get(f"{API}/requirements?q={'q' * 101}", headers=admin_headers).status_code == 422


@pytest.mark.parametrize("path", ["/requirements/abc", "/test-cases/abc", "/executions/abc", "/defects/abc"])
def test_non_numeric_path_id_returns_422(client, admin_headers, path):
    assert client.get(f"{API}{path}", headers=admin_headers).status_code == 422


@pytest.mark.parametrize(
    "path", ["/requirements/9999", "/test-cases/9999", "/executions/9999", "/defects/9999", "/requirements/9999/traceability"]
)
def test_unknown_resource_returns_404_with_error_envelope(client, admin_headers, path):
    resp = client.get(f"{API}{path}", headers=admin_headers)
    assert resp.status_code == 404
    assert resp.json()["error"]["code"] == "not_found"


@pytest.mark.parametrize("path", ["/requirements/9999", "/test-cases/9999", "/executions/9999", "/defects/9999"])
def test_admin_delete_unknown_resource_returns_404(client, admin_headers, path):
    assert client.delete(f"{API}{path}", headers=admin_headers).status_code == 404


@pytest.mark.parametrize("path", ["/requirements/9999", "/test-cases/9999", "/defects/9999"])
def test_patch_unknown_resource_returns_404(client, admin_headers, path):
    resp = client.patch(f"{API}{path}", json={"title": "New title"}, headers=admin_headers)
    assert resp.status_code == 404


def test_unlink_missing_link_returns_404_and_unlink_existing_returns_204(client, factory, admin_headers):
    req = factory.requirement()
    tc = factory.test_case()
    url = f"{API}/requirements/{req['id']}/test-cases/{tc['id']}"
    missing = client.delete(url, headers=admin_headers)
    client.put(url, headers=admin_headers)
    removed = client.delete(url, headers=admin_headers)
    again = client.delete(url, headers=admin_headers)
    assert missing.status_code == 404
    assert removed.status_code == 204
    assert again.status_code == 404


def test_link_to_unknown_requirement_returns_404(client, factory, admin_headers):
    tc = factory.test_case()
    resp = client.put(f"{API}/requirements/9999/test-cases/{tc['id']}", headers=admin_headers)
    assert resp.status_code == 404


def test_delete_requirement_succeeds_after_unlink(client, factory, admin_headers):
    req = factory.requirement()
    tc = factory.test_case(requirement_ids=[req["id"]])
    blocked = client.delete(f"{API}/requirements/{req['id']}", headers=admin_headers)
    client.delete(f"{API}/requirements/{req['id']}/test-cases/{tc['id']}", headers=admin_headers)
    allowed = client.delete(f"{API}/requirements/{req['id']}", headers=admin_headers)
    assert blocked.status_code == 409
    assert allowed.status_code == 204


def test_empty_patch_body_leaves_requirement_unchanged(client, factory, admin_headers):
    req = factory.requirement(title="Stable title")
    resp = client.patch(f"{API}/requirements/{req['id']}", json={}, headers=admin_headers)
    assert resp.status_code == 200
    assert resp.json()["title"] == "Stable title"


# ---- Defect negatives --------------------------------------------------------------------


def test_defect_invalid_severity_and_unknown_field_rejected(client, admin_headers):
    bad_severity = client.post(f"{API}/defects", json={"title": "D", "severity": "Severe"}, headers=admin_headers)
    zero_exec = client.post(
        f"{API}/defects", json={"title": "D", "severity": "Low", "execution_id": 0}, headers=admin_headers
    )
    assert bad_severity.status_code == 422
    assert zero_exec.status_code == 422


def test_transition_unknown_defect_returns_404(client, admin_headers):
    resp = client.post(f"{API}/defects/9999/transition", json={"status": "In Progress"}, headers=admin_headers)
    assert resp.status_code == 404


def test_transition_to_same_status_is_rejected(client, factory, admin_headers):
    defect = factory.defect()
    resp = client.post(f"{API}/defects/{defect['id']}/transition", json={"status": "Open"}, headers=admin_headers)
    assert resp.status_code == 422


# ---- User validation boundaries (Admin) --------------------------------------------------


def _user(**over):
    return {"username": "boundary.user", "email": "boundary.user@example.test", "password": "p" * 12, **over}


@pytest.mark.parametrize("username", ["abc", "a" * 50, "a_b-c.d", "UPPER123"])
def test_username_valid_boundaries_accepted(client, admin_headers, username):
    resp = client.post(
        f"{API}/users", json=_user(username=username, email=f"{username.lower()}@example.test"), headers=admin_headers
    )
    assert resp.status_code == 201


@pytest.mark.parametrize("username", ["ab", "a" * 51, "has space", "semi;colon", "o'brien", "<script>", ""])
def test_username_invalid_boundaries_rejected(client, admin_headers, username):
    resp = client.post(f"{API}/users", json=_user(username=username), headers=admin_headers)
    assert resp.status_code == 422


@pytest.mark.parametrize(("length", "expected"), [(11, 422), (12, 201), (128, 201), (129, 422)])
def test_user_password_length_boundaries(client, admin_headers, length, expected):
    resp = client.post(f"{API}/users", json=_user(password="p" * length), headers=admin_headers)
    assert resp.status_code == expected


def test_user_password_never_returned_in_list_or_detail(client, admin_headers):
    created = client.post(f"{API}/users", json=_user(), headers=admin_headers).json()
    listing = client.get(f"{API}/users", headers=admin_headers).text
    detail = client.get(f"{API}/users/{created['id']}", headers=admin_headers).text
    for text in (listing, detail):
        assert "password" not in text.lower()
        assert "argon2" not in text.lower()


def test_user_update_rejects_invalid_role_and_email(client, admin_headers):
    created = client.post(f"{API}/users", json=_user(), headers=admin_headers).json()
    bad_role = client.patch(f"{API}/users/{created['id']}", json={"role": "Root"}, headers=admin_headers)
    bad_email = client.patch(f"{API}/users/{created['id']}", json={"email": "nope"}, headers=admin_headers)
    assert bad_role.status_code == 422
    assert bad_email.status_code == 422


@pytest.mark.parametrize("action", ["revoke-sessions", "reset-password"])
def test_user_actions_on_unknown_user_return_404(client, admin_headers, action):
    body = {"new_password": "valid-password-123"} if action == "reset-password" else None
    resp = client.post(f"{API}/users/9999/{action}", json=body, headers=admin_headers)
    assert resp.status_code == 404


@pytest.mark.parametrize(("length", "expected"), [(11, 422), (12, 204), (129, 422)])
def test_reset_password_length_boundaries(client, admin_headers, tester_headers, length, expected):
    tester_id = client.get(f"{API}/auth/me", headers=tester_headers).json()["id"]
    resp = client.post(
        f"{API}/users/{tester_id}/reset-password", json={"new_password": "r" * length}, headers=admin_headers
    )
    assert resp.status_code == expected


# ---- Login input boundaries --------------------------------------------------------------


@pytest.mark.parametrize(
    "payload",
    [
        {"username": "", "password": "x"},
        {"username": "u" * 51, "password": "x"},
        {"username": "admin.demo", "password": ""},
        {"username": "admin.demo", "password": "x" * 129},
        {"username": "admin.demo", "password": "x", "role": "Admin"},
    ],
)
def test_login_rejects_out_of_bound_or_extra_input(client, payload):
    assert client.post(f"{API}/auth/login", json=payload).status_code == 422


def test_login_sql_injection_string_is_rejected_without_server_error(client, admin_headers):
    resp = client.post(f"{API}/auth/login", json={"username": "' OR '1'='1", "password": "' OR '1'='1"})
    assert resp.status_code == 401
