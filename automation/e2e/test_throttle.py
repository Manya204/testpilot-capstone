"""E2E: login throttling (FR-AUTH-08, SEC-01) using the isolated stack and disposable users.

Config-agnostic: failures are sent until the API answers 429 (bounded), so it works with any
TESTPILOT_LOGIN_MAX_FAILURES value. The per-IP limit is raised by conftest so only the per-username
throttle of the disposable user is exercised; other users must be unaffected. The test does not wait for
the lockout to expire (no fixed sleeps).
"""
from __future__ import annotations

import secrets

import httpx
import pytest
from playwright.sync_api import expect

pytestmark = pytest.mark.auth

MAX_ATTEMPTS = 25


def test_repeated_failures_lock_the_account_even_for_the_correct_password(
    stack, anon_page, make_account, login_session, shot
):
    """FR-AUTH-08: lockout returns 429 + Retry-After, the UI shows it, other users are unaffected."""
    # Arrange
    victim = make_account("Tester")
    bystander = make_account("Tester")
    login_url = f"{stack.api_url}/api/v1/auth/login"

    # Act: submit wrong passwords until the throttle engages
    locked = None
    for _ in range(MAX_ATTEMPTS):
        response = httpx.post(login_url, json={"username": victim.username, "password": secrets.token_urlsafe(16)},
                              timeout=15)
        if response.status_code == 429:
            locked = response
            break
        assert response.status_code == 401
    assert locked is not None, "no 429 after repeated failed logins"
    assert int(locked.headers["Retry-After"]) >= 1

    # Assert (UI): the correct password is still rejected while locked, with a clear message
    anon_page.goto(stack.ui_url)
    anon_page.get_by_label("Username").fill(victim.username)
    anon_page.get_by_label("Password").fill(victim.password)
    anon_page.get_by_role("button", name="Sign in").click()
    expect(anon_page.get_by_role("alert")).to_contain_text("Too many login attempts")
    expect(anon_page.get_by_role("heading", name="Sign in")).to_be_visible()
    assert anon_page.evaluate("window.sessionStorage.getItem('testpilot.session')") is None
    shot(anon_page, "auth-05-login-throttled")

    # Assert (isolation): another user can still sign in
    assert login_session(bystander)["user"]["username"] == bystander.username
