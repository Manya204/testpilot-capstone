"""Auth and session behaviour (FR-AUTH)."""
from conftest import PASSWORD, login_headers, seed_user

from app.db import connect

API = "/api/v1"


def test_health_is_public(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_login_returns_bearer_token_and_user(client, db_path):
    seed_user(db_path, "tester.demo", "Tester")
    resp = client.post(f"{API}/auth/login", json={"username": "tester.demo", "password": PASSWORD})
    body = resp.json()
    assert resp.status_code == 200
    assert body["token_type"] == "Bearer" and body["access_token"]
    assert body["user"]["role"] == "Tester"
    assert "password_hash" not in str(body)


def test_login_wrong_password_returns_401(client, admin_headers):
    resp = client.post(f"{API}/auth/login", json={"username": "admin.demo", "password": "wrong-password-1"})
    assert resp.status_code == 401
    assert resp.json()["error"]["code"] == "invalid_credentials"


def test_login_unknown_user_returns_same_401(client):
    resp = client.post(f"{API}/auth/login", json={"username": "nobody", "password": "whatever-password"})
    assert resp.status_code == 401
    assert resp.json()["error"]["message"] == "Invalid username or password"


def test_malformed_json_returns_400(client):
    resp = client.post(f"{API}/auth/login", content="{bad", headers={"Content-Type": "application/json"})
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "bad_request"


def test_missing_fields_return_422_with_error_envelope(client):
    resp = client.post(f"{API}/auth/login", json={"username": "x"})
    assert resp.status_code == 422
    assert resp.json()["error"]["code"] == "validation_error"


def test_protected_endpoint_without_token_returns_401(client):
    assert client.get(f"{API}/auth/me").status_code == 401


def test_invalid_token_returns_401(client):
    resp = client.get(f"{API}/auth/me", headers={"Authorization": "Bearer not-a-real-token"})
    assert resp.status_code == 401


def test_me_returns_current_user(client, admin_headers):
    resp = client.get(f"{API}/auth/me", headers=admin_headers)
    assert resp.status_code == 200
    assert resp.json()["username"] == "admin.demo"


def test_logout_revokes_session(client, admin_headers):
    assert client.post(f"{API}/auth/logout", headers=admin_headers).status_code == 204
    assert client.get(f"{API}/auth/me", headers=admin_headers).status_code == 401


def test_expired_session_is_rejected(client, admin_headers, db_path):
    conn = connect(db_path)
    conn.execute("UPDATE auth_sessions SET expires_at = '2000-01-01T00:00:00Z'")
    conn.commit()
    conn.close()
    assert client.get(f"{API}/auth/me", headers=admin_headers).status_code == 401


def test_raw_token_is_not_stored(client, admin_headers, db_path):
    token = admin_headers["Authorization"].split()[1]
    conn = connect(db_path)
    stored = [r["token_hash"] for r in conn.execute("SELECT token_hash FROM auth_sessions")]
    conn.close()
    assert token not in stored and len(stored[0]) == 64


def test_change_password_revokes_other_sessions_only(client, admin_headers):
    other = login_headers(client, "admin.demo")
    new_password = "a-brand-new-password-9"
    resp = client.post(
        f"{API}/auth/change-password",
        json={"current_password": PASSWORD, "new_password": new_password},
        headers=admin_headers,
    )
    assert resp.status_code == 204
    assert client.get(f"{API}/auth/me", headers=admin_headers).status_code == 200
    assert client.get(f"{API}/auth/me", headers=other).status_code == 401
    relogin = client.post(f"{API}/auth/login", json={"username": "admin.demo", "password": new_password})
    assert relogin.status_code == 200


def test_change_password_rejects_wrong_current_and_short_new(client, admin_headers):
    wrong = client.post(
        f"{API}/auth/change-password",
        json={"current_password": "incorrect-password", "new_password": "long-enough-password"},
        headers=admin_headers,
    )
    short = client.post(
        f"{API}/auth/change-password",
        json={"current_password": PASSWORD, "new_password": "short"},
        headers=admin_headers,
    )
    assert wrong.status_code == 401
    assert short.status_code == 422
