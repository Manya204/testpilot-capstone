"""User administration and RBAC enforcement (FR-AUTH / RBAC matrix)."""
from conftest import PASSWORD

API = "/api/v1"
NEW_USER = {"username": "new.tester", "email": "new.tester@example.test", "password": PASSWORD}


def test_tester_cannot_access_user_admin(client, tester_headers):
    assert client.get(f"{API}/users", headers=tester_headers).status_code == 403
    assert client.post(f"{API}/users", json=NEW_USER, headers=tester_headers).status_code == 403


def test_admin_creates_user_without_exposing_hash(client, admin_headers):
    resp = client.post(f"{API}/users", json=NEW_USER, headers=admin_headers)
    assert resp.status_code == 201
    assert resp.json()["role"] == "Tester"
    assert "password" not in str(resp.json())


def test_duplicate_username_or_email_returns_409(client, admin_headers):
    client.post(f"{API}/users", json=NEW_USER, headers=admin_headers)
    dup_name = client.post(f"{API}/users", json={**NEW_USER, "email": "other@example.test"}, headers=admin_headers)
    dup_mail = client.post(f"{API}/users", json={**NEW_USER, "username": "someone.else"}, headers=admin_headers)
    assert dup_name.status_code == 409
    assert dup_mail.status_code == 409


def test_create_user_validation(client, admin_headers):
    bad = [
        {**NEW_USER, "password": "short"},
        {**NEW_USER, "email": "not-an-email"},
        {**NEW_USER, "username": "ab"},
        {**NEW_USER, "role": "Root"},
    ]
    for payload in bad:
        assert client.post(f"{API}/users", json=payload, headers=admin_headers).status_code == 422


def test_cannot_demote_or_deactivate_last_admin(client, admin_headers):
    me = client.get(f"{API}/auth/me", headers=admin_headers).json()
    demote = client.patch(f"{API}/users/{me['id']}", json={"role": "Tester"}, headers=admin_headers)
    deactivate = client.patch(f"{API}/users/{me['id']}", json={"is_active": False}, headers=admin_headers)
    assert demote.status_code == 422
    assert deactivate.status_code == 422


def test_deactivating_user_revokes_sessions_and_blocks_login(client, admin_headers, tester_headers):
    tester_id = client.get(f"{API}/auth/me", headers=tester_headers).json()["id"]
    resp = client.patch(f"{API}/users/{tester_id}", json={"is_active": False}, headers=admin_headers)
    assert resp.status_code == 200 and resp.json()["is_active"] is False
    assert client.get(f"{API}/auth/me", headers=tester_headers).status_code == 401
    relogin = client.post(f"{API}/auth/login", json={"username": "tester.demo", "password": PASSWORD})
    assert relogin.status_code == 401


def test_admin_revokes_and_resets_password(client, admin_headers, tester_headers):
    tester_id = client.get(f"{API}/auth/me", headers=tester_headers).json()["id"]
    assert client.post(f"{API}/users/{tester_id}/revoke-sessions", headers=admin_headers).status_code == 204
    assert client.get(f"{API}/auth/me", headers=tester_headers).status_code == 401
    reset = client.post(
        f"{API}/users/{tester_id}/reset-password", json={"new_password": "reset-password-123"}, headers=admin_headers
    )
    assert reset.status_code == 204
    ok = client.post(f"{API}/auth/login", json={"username": "tester.demo", "password": "reset-password-123"})
    assert ok.status_code == 200


def test_unknown_user_returns_404(client, admin_headers):
    assert client.get(f"{API}/users/9999", headers=admin_headers).status_code == 404


def test_tester_cannot_delete_but_admin_can(client, factory, tester_headers, admin_headers):
    req = factory.requirement()
    tc = factory.test_case()
    execution = factory.execution(tc["id"])
    defect = factory.defect()
    for path in (
        f"/requirements/{req['id']}",
        f"/test-cases/{tc['id']}",
        f"/executions/{execution['id']}",
        f"/defects/{defect['id']}",
    ):
        assert client.delete(f"{API}{path}", headers=tester_headers).status_code == 403
    assert client.delete(f"{API}/defects/{defect['id']}", headers=admin_headers).status_code == 204


def test_tester_can_use_shared_resources(client, tester_headers):
    created = client.post(
        f"{API}/requirements", json={"title": "Tester-created", "priority": "Low"}, headers=tester_headers
    )
    assert created.status_code == 201
    assert client.get(f"{API}/dashboard/summary", headers=tester_headers).status_code == 200
    assert client.get(f"{API}/exports/requirements.csv", headers=tester_headers).status_code == 200
