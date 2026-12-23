"""E2E: authentication — login, invalid credentials, logout (NFR/FR-AUTH)."""
from __future__ import annotations

import secrets

import httpx
import pytest
from playwright.sync_api import Page, expect

pytestmark = pytest.mark.auth


def _sign_in(page: Page, username: str, password: str) -> None:
    page.get_by_label("Username").fill(username)
    page.get_by_label("Password").fill(password)
    page.get_by_role("button", name="Sign in").click()


def _stored_session(page: Page):
    return page.evaluate("window.sessionStorage.getItem('testpilot.session')")


@pytest.mark.parametrize("role", ["Admin", "Tester"])
def test_valid_credentials_sign_in_and_show_dashboard(stack, anon_page, make_account, shot, role):
    # Arrange
    account = make_account(role)
    anon_page.goto(stack.ui_url)
    expect(anon_page.get_by_role("heading", name="Sign in")).to_be_visible()
    shot(anon_page, f"auth-01-login-page-before-{role.lower()}")

    # Act
    _sign_in(anon_page, account.username, account.password)

    # Assert
    expect(anon_page.get_by_role("heading", name="Dashboard", level=1)).to_be_visible()
    expect(anon_page.get_by_text(f"{account.username} ({role})")).to_be_visible()
    assert _stored_session(anon_page) is not None
    shot(anon_page, f"auth-02-dashboard-{role.lower()}")


def test_wrong_password_shows_error_and_no_session(stack, anon_page, make_account, shot):
    # Arrange
    account = make_account("Tester")
    anon_page.goto(stack.ui_url)

    # Act
    _sign_in(anon_page, account.username, secrets.token_urlsafe(20))

    # Assert
    alert = anon_page.get_by_role("alert")
    expect(alert).to_be_visible()
    expect(anon_page.get_by_role("heading", name="Sign in")).to_be_visible()
    assert _stored_session(anon_page) is None
    shot(anon_page, "auth-03-invalid-credentials")


def test_unknown_user_error_matches_wrong_password_error(stack, anon_page, make_account):
    """Account enumeration guard: both failures must present the same message."""
    # Arrange
    account = make_account("Tester")
    anon_page.goto(stack.ui_url)
    _sign_in(anon_page, account.username, secrets.token_urlsafe(20))
    expect(anon_page.get_by_role("alert")).to_be_visible()
    wrong_password_message = anon_page.get_by_role("alert").inner_text()

    # Act
    anon_page.reload()
    _sign_in(anon_page, f"no_such_user_{secrets.token_hex(4)}", secrets.token_urlsafe(20))

    # Assert
    expect(anon_page.get_by_role("alert")).to_have_text(wrong_password_message)


def test_empty_form_is_rejected_client_side_without_api_call(stack, anon_page):
    # Arrange
    anon_page.goto(stack.ui_url)
    login_calls = []
    anon_page.on("request", lambda r: login_calls.append(r.url) if "/auth/login" in r.url else None)

    # Act
    anon_page.get_by_role("button", name="Sign in").click()

    # Assert
    expect(anon_page.locator(".field-error").first).to_be_visible()
    assert login_calls == []


def test_logout_clears_session_and_revokes_token(stack, browser, make_account, login_session, inject_session, shot):
    # Arrange
    account = make_account("Tester")
    session = login_session(account)
    context = browser.new_context()
    try:
        inject_session(context, session)
        page = context.new_page()
        page.set_default_timeout(15_000)
        page.goto(stack.ui_url)
        expect(page.get_by_role("heading", name="Dashboard", level=1)).to_be_visible()

        # Act
        page.get_by_role("button", name="Sign out").click()

        # Assert
        expect(page.get_by_role("heading", name="Sign in")).to_be_visible()
        assert _stored_session(page) is None
        shot(page, "auth-04-after-logout")
        stale = httpx.get(f"{stack.api_url}/api/v1/auth/me",
                          headers={"Authorization": f"Bearer {session['access_token']}"}, timeout=15)
        assert stale.status_code == 401
        # A reload must not restore the session.
        page.reload()
        expect(page.get_by_role("heading", name="Sign in")).to_be_visible()
    finally:
        context.close()


def test_protected_route_requires_sign_in(stack, anon_page):
    # Arrange / Act
    anon_page.goto(f"{stack.ui_url}/#/requirements")

    # Assert
    expect(anon_page.get_by_role("heading", name="Sign in")).to_be_visible()
    expect(anon_page.get_by_role("heading", name="Requirements")).to_have_count(0)
