"""Shared fixtures. All data is synthetic; passwords are generated per test session."""
import os
import secrets
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app import security
from app.db import connect, init_db, utc_now
from app.main import create_app
from app.repositories import users as users_repo
from app.services import throttle

PASSWORD = secrets.token_urlsafe(16)


def seed_user(db_path: str, username: str, role: str = "Admin") -> int:
    """Insert a user directly into the DB."""
    conn = connect(db_path)
    try:
        user_id = users_repo.insert(
            conn, username, f"{username}@example.test", security.hash_password(PASSWORD), role, utc_now()
        )
        conn.commit()
    finally:
        conn.close()
    return user_id


def login_headers(client: TestClient, username: str) -> dict[str, str]:
    """Log in and return Authorization headers."""
    resp = client.post("/api/v1/auth/login", json={"username": username, "password": PASSWORD})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


@pytest.fixture(autouse=True)
def _isolate_testpilot_env(monkeypatch):
    """Do not inherit TESTPILOT_* settings from the developer's shell or a harness (e.g. a tiny
    login limit or a custom CORS origin would otherwise change test outcomes)."""
    for name in [k for k in os.environ if k.startswith("TESTPILOT_")]:
        monkeypatch.delenv(name)


@pytest.fixture(autouse=True)
def _reset_login_throttle():
    """Isolate tests: login failure state is process-global."""
    throttle.reset_all()
    yield
    throttle.reset_all()


@pytest.fixture
def db_path(tmp_path, monkeypatch) -> str:
    path = str(tmp_path / "test.db")
    monkeypatch.setenv("TESTPILOT_DB_PATH", path)
    init_db(path)
    return path


@pytest.fixture
def client(db_path: str):
    with TestClient(create_app()) as test_client:
        yield test_client


@pytest.fixture
def admin_headers(client: TestClient, db_path: str) -> dict[str, str]:
    seed_user(db_path, "admin.demo", "Admin")
    return login_headers(client, "admin.demo")


@pytest.fixture
def tester_headers(client: TestClient, db_path: str) -> dict[str, str]:
    seed_user(db_path, "tester.demo", "Tester")
    return login_headers(client, "tester.demo")


class Factory:
    """Helpers that create records through the public API."""

    def __init__(self, client: TestClient, headers: dict[str, str]) -> None:
        self.client = client
        self.headers = headers

    def _post(self, url: str, payload: dict[str, Any]) -> dict[str, Any]:
        resp = self.client.post(f"/api/v1{url}", json=payload, headers=self.headers)
        assert resp.status_code == 201, resp.text
        return resp.json()

    def requirement(self, **over: Any) -> dict[str, Any]:
        return self._post("/requirements", {"title": "User can log in", "priority": "High", **over})

    def test_case(self, **over: Any) -> dict[str, Any]:
        payload = {
            "title": "Login with valid credentials",
            "steps": "Open login page; submit valid credentials",
            "expected_result": "Dashboard is shown",
            "priority": "High",
            **over,
        }
        return self._post("/test-cases", payload)

    def execution(self, tc_id: int, result: str = "Pass", **over: Any) -> dict[str, Any]:
        return self._post(f"/test-cases/{tc_id}/executions", {"result": result, **over})

    def defect(self, **over: Any) -> dict[str, Any]:
        return self._post("/defects", {"title": "Login fails", "severity": "High", **over})


@pytest.fixture
def factory(client: TestClient, admin_headers: dict[str, str]) -> Factory:
    return Factory(client, admin_headers)
