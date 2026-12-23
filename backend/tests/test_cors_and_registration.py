"""CORS allow-list and Admin-managed registration (docs/requirements.md assumption 3)."""
import pytest
from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.main import create_app
from tests.conftest import PASSWORD

LOGIN = "/api/v1/auth/login"


def _preflight(client: TestClient, origin: str):
    return client.options(
        LOGIN,
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )


def test_default_cors_allows_localhost_and_loopback_ip(client: TestClient, monkeypatch) -> None:
    monkeypatch.delenv("TESTPILOT_CORS_ORIGIN", raising=False)
    with TestClient(create_app()) as c:
        for origin in ("http://localhost:5173", "http://127.0.0.1:5173"):
            resp = _preflight(c, origin)
            assert resp.status_code == 200
            assert resp.headers["access-control-allow-origin"] == origin


def test_cors_rejects_unlisted_origin(client: TestClient) -> None:
    resp = _preflight(client, "http://evil.example.test")
    assert resp.status_code == 400
    assert "access-control-allow-origin" not in resp.headers


def test_cors_rejects_other_dev_server_port_by_default(client: TestClient, monkeypatch) -> None:
    """Vite falling back to 5174 is a different origin and must not be silently allowed."""
    monkeypatch.delenv("TESTPILOT_CORS_ORIGIN", raising=False)
    with TestClient(create_app()) as c:
        for origin in ("http://localhost:5174", "http://127.0.0.1:5174", "http://192.0.2.10:5173"):
            resp = _preflight(c, origin)
            assert resp.status_code == 400
            assert resp.text == "Disallowed CORS origin"


def test_cors_explicit_override_allows_only_listed_origins(monkeypatch) -> None:
    monkeypatch.setenv("TESTPILOT_CORS_ORIGIN", "http://localhost:5174")
    with TestClient(create_app()) as c:
        assert _preflight(c, "http://localhost:5174").status_code == 200
        assert _preflight(c, "http://localhost:5173").status_code == 400


def test_cors_rejects_disallowed_request_header(client: TestClient) -> None:
    resp = client.options(
        LOGIN,
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "x-custom",
        },
    )
    assert resp.status_code == 400
    assert resp.text == "Disallowed CORS headers"


def test_cors_allows_login_preflight_with_authorization_header(client: TestClient) -> None:
    resp = client.options(
        LOGIN,
        headers={
            "Origin": "http://localhost:5173",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type,authorization",
        },
    )
    assert resp.status_code == 200
    assert resp.headers["access-control-allow-origin"] == "http://localhost:5173"


def test_default_db_path_is_anchored_to_backend_dir_not_cwd(tmp_path, monkeypatch) -> None:
    from app.config import BACKEND_DIR

    monkeypatch.delenv("TESTPILOT_DB_PATH", raising=False)
    monkeypatch.chdir(tmp_path)
    assert get_settings().db_path == str(BACKEND_DIR / "testpilot.db")
    monkeypatch.setenv("TESTPILOT_DB_PATH", "other.db")
    assert get_settings().db_path == str(BACKEND_DIR / "other.db")
    absolute = str(tmp_path / "abs.db")
    monkeypatch.setenv("TESTPILOT_DB_PATH", absolute)
    assert get_settings().db_path == absolute


def test_cors_wildcard_is_never_allowed(monkeypatch) -> None:
    monkeypatch.setenv("TESTPILOT_CORS_ORIGIN", "*, http://localhost:5173/")
    assert get_settings().cors_origins == ["http://localhost:5173"]
    assert Settings("x.db", 1, "*").cors_origins == []


def test_no_public_registration_route(client: TestClient) -> None:
    for path in ("/api/v1/auth/register", "/api/v1/auth/signup", "/api/v1/register"):
        resp = client.post(path, json={"username": "new.user", "password": PASSWORD})
        assert resp.status_code in (404, 405)


def test_unauthenticated_user_creation_is_rejected(client: TestClient) -> None:
    body = {"username": "anon.admin", "email": "anon@example.test", "password": PASSWORD + "x1", "role": "Admin"}
    assert client.post("/api/v1/users", json=body).status_code == 401


def test_tester_cannot_create_users(client: TestClient, tester_headers: dict[str, str]) -> None:
    body = {"username": "t.admin", "email": "t@example.test", "password": PASSWORD + "x1", "role": "Admin"}
    assert client.post("/api/v1/users", json=body, headers=tester_headers).status_code == 403


def test_admin_creates_tester_who_can_log_in(client: TestClient, admin_headers: dict[str, str]) -> None:
    body = {"username": "new.tester", "email": "new.tester@example.test", "password": PASSWORD}
    created = client.post("/api/v1/users", json=body, headers=admin_headers)
    assert created.status_code == 201
    assert created.json()["role"] == "Tester"
    assert "password" not in created.text and "password_hash" not in created.text
    login = client.post(LOGIN, json={"username": "new.tester", "password": PASSWORD})
    assert login.status_code == 200


@pytest.mark.parametrize("field", ["password"])
def test_admin_create_user_validates_short_password(
    client: TestClient, admin_headers: dict[str, str], field: str
) -> None:
    body = {"username": "short.pw", "email": "short@example.test", field: "short"}
    assert client.post("/api/v1/users", json=body, headers=admin_headers).status_code == 422
