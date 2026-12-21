"""RBAC and authentication matrix across all protected endpoints (synthetic data only).

Traceability: RBAC matrix (Admin vs Tester), FR-AUTH. Gap-filling tests added after QE review.
"""
import pytest

from conftest import PASSWORD

API = "/api/v1"

# (method, path, json body) - ids need not exist: authentication is resolved before lookup.
PROTECTED_ENDPOINTS = [
    ("GET", "/auth/me", None),
    ("POST", "/auth/logout", None),
    ("GET", "/users", None),
    ("GET", "/users/1", None),
    ("GET", "/requirements", None),
    ("POST", "/requirements", {"title": "Synthetic requirement", "priority": "Low"}),
    ("GET", "/requirements/1", None),
    ("PATCH", "/requirements/1", {"title": "Renamed"}),
    ("DELETE", "/requirements/1", None),
    ("PUT", "/requirements/1/test-cases/1", None),
    ("DELETE", "/requirements/1/test-cases/1", None),
    ("GET", "/requirements/1/traceability", None),
    ("GET", "/test-cases", None),
    (
        "POST",
        "/test-cases",
        {"title": "Synthetic case", "steps": "Do it", "expected_result": "Done", "priority": "Low"},
    ),
    ("GET", "/test-cases/1", None),
    ("PATCH", "/test-cases/1", {"title": "Renamed"}),
    ("DELETE", "/test-cases/1", None),
    ("POST", "/test-cases/1/executions", {"result": "Pass"}),
    ("GET", "/executions", None),
    ("GET", "/executions/1", None),
    ("DELETE", "/executions/1", None),
    ("GET", "/defects", None),
    ("POST", "/defects", {"title": "Synthetic defect", "severity": "Low"}),
    ("GET", "/defects/1", None),
    ("PATCH", "/defects/1", {"title": "Renamed"}),
    ("POST", "/defects/1/transition", {"status": "In Progress"}),
    ("DELETE", "/defects/1", None),
    ("GET", "/dashboard/summary", None),
]

ADMIN_ONLY_USER_ENDPOINTS = [
    ("GET", "/users", None),
    ("GET", "/users/1", None),
    ("POST", "/users", {"username": "rbac.user", "email": "rbac.user@example.test", "password": PASSWORD}),
    ("PATCH", "/users/1", {"is_active": True}),
    ("POST", "/users/1/revoke-sessions", None),
    ("POST", "/users/1/reset-password", {"new_password": "another-password-123"}),
]


@pytest.mark.parametrize(("method", "path", "body"), PROTECTED_ENDPOINTS)
def test_protected_endpoint_without_token_returns_401(client, method, path, body):
    # Arrange: no Authorization header
    # Act
    resp = client.request(method, f"{API}{path}", json=body)
    # Assert
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "unauthorized"


@pytest.mark.parametrize(("method", "path", "body"), ADMIN_ONLY_USER_ENDPOINTS)
def test_every_user_admin_endpoint_forbids_tester(client, tester_headers, method, path, body):
    # Act
    resp = client.request(method, f"{API}{path}", json=body, headers=tester_headers)
    # Assert
    assert resp.status_code == 403
    assert resp.json()["error"]["code"] == "forbidden"


def test_tester_cannot_escalate_own_role(client, tester_headers):
    # Arrange
    me = client.get(f"{API}/auth/me", headers=tester_headers).json()
    # Act
    resp = client.patch(f"{API}/users/{me['id']}", json={"role": "Admin"}, headers=tester_headers)
    # Assert
    assert resp.status_code == 403
    assert client.get(f"{API}/auth/me", headers=tester_headers).json()["role"] == "Tester"


def test_forbidden_is_returned_before_not_found_for_tester_delete(client, tester_headers):
    # Act: resource does not exist, but the role check must win
    resp = client.delete(f"{API}/requirements/9999", headers=tester_headers)
    # Assert
    assert resp.status_code == 403


def test_admin_can_delete_execution_without_defects(client, factory, admin_headers):
    # Arrange
    tc = factory.test_case()
    execution = factory.execution(tc["id"])
    # Act
    resp = client.delete(f"{API}/executions/{execution['id']}", headers=admin_headers)
    # Assert
    assert resp.status_code == 204
    assert client.get(f"{API}/executions/{execution['id']}", headers=admin_headers).status_code == 404


def test_admin_can_delete_unlinked_requirement_and_test_case(client, factory, admin_headers):
    # Arrange
    req = factory.requirement()
    tc = factory.test_case()
    # Act
    req_resp = client.delete(f"{API}/requirements/{req['id']}", headers=admin_headers)
    tc_resp = client.delete(f"{API}/test-cases/{tc['id']}", headers=admin_headers)
    # Assert
    assert req_resp.status_code == 204
    assert tc_resp.status_code == 204


def test_tester_can_perform_shared_write_workflow(client, factory, tester_headers):
    # Arrange: records created by Admin, mutated by Tester
    req = factory.requirement()
    tc = factory.test_case()
    defect = factory.defect()
    # Act
    link = client.put(f"{API}/requirements/{req['id']}/test-cases/{tc['id']}", headers=tester_headers)
    patch_tc = client.patch(f"{API}/test-cases/{tc['id']}", json={"status": "Ready"}, headers=tester_headers)
    run = client.post(
        f"{API}/test-cases/{tc['id']}/executions", json={"result": "Fail"}, headers=tester_headers
    )
    transition = client.post(
        f"{API}/defects/{defect['id']}/transition", json={"status": "In Progress"}, headers=tester_headers
    )
    unlink_blocked = client.delete(
        f"{API}/requirements/{req['id']}/test-cases/{tc['id']}", headers=tester_headers
    )
    # Assert
    assert link.status_code == 200
    assert patch_tc.status_code == 200 and patch_tc.json()["status"] == "Ready"
    assert run.status_code == 201 and run.json()["result"] == "Fail"
    assert transition.status_code == 200 and transition.json()["status"] == "In Progress"
    assert unlink_blocked.status_code == 204


def test_tester_execution_records_tester_as_executor(client, factory, tester_headers):
    # Arrange
    tc = factory.test_case()
    me = client.get(f"{API}/auth/me", headers=tester_headers).json()
    # Act
    resp = client.post(f"{API}/test-cases/{tc['id']}/executions", json={"result": "Pass"}, headers=tester_headers)
    # Assert
    assert resp.status_code == 201
    assert resp.json()["executed_by"] == me["id"]


def test_executor_cannot_be_spoofed_in_request_body(client, factory, tester_headers):
    # Arrange
    tc = factory.test_case()
    # Act
    resp = client.post(
        f"{API}/test-cases/{tc['id']}/executions",
        json={"result": "Pass", "executed_by": 1},
        headers=tester_headers,
    )
    # Assert: extra fields are forbidden by the schema
    assert resp.status_code == 422


def test_token_of_deleted_session_cannot_reach_admin_endpoint(client, admin_headers):
    # Arrange
    assert client.post(f"{API}/auth/logout", headers=admin_headers).status_code in (200, 204)
    # Act
    resp = client.get(f"{API}/users", headers=admin_headers)
    # Assert
    assert resp.status_code == 401


def test_non_bearer_authorization_scheme_returns_401(client):
    # Act
    resp = client.get(f"{API}/requirements", headers={"Authorization": "Basic YWJjOmRlZg=="})
    # Assert
    assert resp.status_code == 401
