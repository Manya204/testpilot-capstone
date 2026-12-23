"""E2E: Admin user creation and Tester access restrictions (RBAC)."""
from __future__ import annotations

import secrets

import httpx
import pytest
from playwright.sync_api import expect

from helpers import seed_requirement

pytestmark = pytest.mark.rbac


def test_admin_creates_tester_who_can_then_sign_in(stack, admin_page, browser, admin_headers, shot):
    # Arrange
    username = f"qa_ui_tester_{secrets.token_hex(4)}"
    password = secrets.token_urlsafe(24)
    admin_page.get_by_role("link", name="Users").click()
    expect(admin_page.get_by_role("heading", name="Users", level=1)).to_be_visible()
    admin_page.get_by_role("button", name="New user").click()
    form = admin_page.get_by_role("form", name="New user")

    # Act
    form.get_by_label("Username").fill(username)
    form.get_by_label("Email").fill(f"{username}@testpilot.invalid")
    form.get_by_label("Initial password").fill(password)
    form.get_by_label("Role").select_option("Tester")
    shot(admin_page, "rbac-01-admin-new-user-form")
    form.get_by_role("button", name="Create user").click()

    # Assert: created and listed as Tester
    expect(admin_page.get_by_text("User created.")).to_be_visible()
    row = admin_page.get_by_role("row").filter(has_text=username)
    expect(row).to_be_visible()
    expect(row.get_by_label(f"Role for {username}")).to_have_value("Tester")
    shot(admin_page, "rbac-02-admin-users-list-with-new-tester")

    # Assert: the new Tester can sign in (fresh context) and has no Users entry
    context = browser.new_context()
    try:
        page = context.new_page()
        page.set_default_timeout(15_000)
        page.goto(stack.ui_url)
        page.get_by_label("Username").fill(username)
        page.get_by_label("Password").fill(password)
        page.get_by_role("button", name="Sign in").click()
        expect(page.get_by_text(f"{username} (Tester)")).to_be_visible()
        expect(page.get_by_role("navigation", name="Main").get_by_role("link", name="Users")).to_have_count(0)
        shot(page, "rbac-03-new-tester-dashboard")
    finally:
        context.close()


def test_admin_create_user_rejects_short_password_without_creating(stack, admin_page, admin_headers):
    # Arrange
    username = f"qa_short_{secrets.token_hex(4)}"
    admin_page.get_by_role("link", name="Users").click()
    admin_page.get_by_role("button", name="New user").click()
    form = admin_page.get_by_role("form", name="New user")
    form.get_by_label("Username").fill(username)
    form.get_by_label("Email").fill(f"{username}@testpilot.invalid")
    form.get_by_label("Initial password").fill("short")

    # Act
    form.get_by_role("button", name="Create user").click()

    # Assert
    expect(form.locator(".field-error").first).to_be_visible()
    expect(admin_page.get_by_text("User created.")).to_have_count(0)


def test_tester_navigation_hides_users_page(tester_page, shot):
    # Arrange
    nav = tester_page.get_by_role("navigation", name="Main")

    # Assert
    expect(nav.get_by_role("link", name="Dashboard")).to_be_visible()
    expect(nav.get_by_role("link", name="Requirements")).to_be_visible()
    expect(nav.get_by_role("link", name="Users")).to_have_count(0)
    shot(tester_page, "rbac-04-tester-nav-without-users")


def test_tester_direct_navigation_to_users_is_blocked(stack, tester_page, shot):
    # Arrange
    user_api_calls: list[str] = []
    tester_page.on("request", lambda r: user_api_calls.append(r.url) if "/api/v1/users" in r.url else None)

    # Act
    tester_page.goto(f"{stack.ui_url}/#/users")

    # Assert
    expect(tester_page.get_by_text("You do not have permission to manage users.")).to_be_visible()
    expect(tester_page.get_by_role("button", name="New user")).to_have_count(0)
    expect(tester_page.get_by_role("table")).to_have_count(0)
    assert user_api_calls == []
    shot(tester_page, "rbac-05-tester-direct-users-blocked")


def _tester_requests(stack, tester_session, admin_headers, api):
    own_id = tester_session["user"]["id"]
    requirement = seed_requirement(api, admin_headers)
    password = secrets.token_urlsafe(24)
    return [
        ("GET", "/users", None),
        ("POST", "/users", {"username": f"qa_x_{secrets.token_hex(3)}", "email": "x@testpilot.invalid",
                            "password": password, "role": "Admin"}),
        ("GET", f"/users/{own_id}", None),
        ("PATCH", f"/users/{own_id}", {"role": "Admin"}),
        ("POST", f"/users/{own_id}/revoke-sessions", None),
        ("POST", f"/users/{own_id}/reset-password", {"new_password": password}),
        ("DELETE", f"/requirements/{requirement['id']}", None),
    ]


def test_tester_api_calls_to_admin_endpoints_return_403(stack, api, tester_session, admin_headers):
    # Arrange
    headers = {"Authorization": f"Bearer {tester_session['access_token']}"}
    requests = _tester_requests(stack, tester_session, admin_headers, api)

    # Act
    statuses = {f"{m} {p}": api.request(m, p, json=b, headers=headers).status_code for m, p, b in requests}

    # Assert
    assert all(code == 403 for code in statuses.values()), statuses
    me = api.get("/auth/me", headers=headers)
    assert me.status_code == 200 and me.json()["role"] == "Tester", "Tester must not self-escalate"


def test_unauthenticated_admin_endpoint_returns_401(api):
    # Act
    response = api.get("/users")

    # Assert
    assert response.status_code == 401
