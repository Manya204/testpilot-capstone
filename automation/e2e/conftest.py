"""Isolated-stack fixtures for TestPilot browser E2E tests.

Starts a throwaway backend (temp SQLite DB, free port) and a Vite dev server (free port) wired together,
bootstraps a synthetic Admin through the CLI, and tears everything down afterwards.

Credentials are generated per run, passed only through environment variables / form fields and are never
printed, logged, written to evidence or hardcoded. Each user performs exactly one API login per session
(login throttling tolerance); UI tests reuse that session via sessionStorage injection, except the
dedicated UI login tests.

Optional overrides: TESTPILOT_E2E_BACKEND_PORT (default 8100), TESTPILOT_E2E_FRONTEND_PORT (default 5273),
TESTPILOT_E2E_EXTRA_ENV="NAME=value;NAME2=value" (e.g. a login-throttle setting, if the backend defines one).
"""
from __future__ import annotations

import json
import os
import secrets
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterator

import httpx
import pytest
from playwright.sync_api import BrowserContext, Page

from helpers import minimal_env

REPO_ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = REPO_ROOT / "backend"
FRONTEND_DIR = REPO_ROOT / "frontend"
EVIDENCE_DIR = REPO_ROOT / "evidence" / "e2e"
SCREENSHOT_DIR = EVIDENCE_DIR / "screenshots"
SESSION_KEY = "testpilot.session"
STARTUP_TIMEOUT_S = 90


@dataclass
class Account:
    """Synthetic user; the password is excluded from repr so assertion output cannot leak it."""

    username: str
    role: str
    password: str = field(repr=False)
    email: str = ""


@dataclass
class Stack:
    """Addresses of the isolated stack."""

    api_url: str
    ui_url: str
    admin: Account


def _free_port(preferred: int) -> int:
    """Return the preferred port if free, otherwise an OS-assigned free port."""
    for candidate in (preferred, 0):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
            try:
                sock.bind(("127.0.0.1", candidate))
            except OSError:
                continue
            return sock.getsockname()[1]
    raise RuntimeError("no free port available")


def _wait_http(url: str, proc: subprocess.Popen, name: str) -> None:
    """Poll a URL until it answers, failing fast if the process exits."""
    deadline = time.monotonic() + STARTUP_TIMEOUT_S
    while time.monotonic() < deadline:
        if proc.poll() is not None:
            raise RuntimeError(f"{name} exited early with code {proc.returncode}")
        try:
            if httpx.get(url, timeout=2).status_code < 500:
                return
        except httpx.HTTPError:
            time.sleep(0.5)
    raise RuntimeError(f"{name} did not become ready at {url}")


def _kill_tree(proc: subprocess.Popen) -> None:
    """Terminate a process and its children (Windows-safe)."""
    if proc.poll() is not None:
        return
    if os.name == "nt":
        subprocess.run(["taskkill", "/PID", str(proc.pid), "/T", "/F"], capture_output=True, check=False)
    else:
        proc.terminate()
    try:
        proc.wait(timeout=15)
    except subprocess.TimeoutExpired:
        proc.kill()


def _extra_env() -> dict[str, str]:
    raw = os.environ.get("TESTPILOT_E2E_EXTRA_ENV", "")
    pairs = (item.split("=", 1) for item in raw.split(";") if "=" in item)
    return {k.strip(): v for k, v in pairs}


@pytest.fixture(scope="session")
def stack() -> Iterator[Stack]:
    """Start the isolated backend and frontend, bootstrap a synthetic Admin, and clean up afterwards."""
    tmp = Path(tempfile.mkdtemp(prefix="testpilot-e2e-"))
    api_port = _free_port(int(os.environ.get("TESTPILOT_E2E_BACKEND_PORT", "8100")))
    ui_port = _free_port(int(os.environ.get("TESTPILOT_E2E_FRONTEND_PORT", "5273")))
    api_url = f"http://127.0.0.1:{api_port}"
    ui_url = f"http://localhost:{ui_port}"
    admin = Account(
        username=f"qa_admin_{secrets.token_hex(4)}",
        role="Admin",
        password=secrets.token_urlsafe(24),
    )
    admin.email = f"{admin.username}@testpilot.invalid"

    # Allow-listed environment only: inherited TESTPILOT_*, VITE_* and unrelated secrets are not forwarded.
    backend_env = minimal_env({
        # Raise the per-IP login throttle so repeated invalid-login checks never lock the suite out
        # (ignored by backends without this setting). Per-account throttling stays at its default.
        "TESTPILOT_LOGIN_IP_MAX_FAILURES": "1000",
        **_extra_env(),
        "TESTPILOT_DB_PATH": str(tmp / "e2e.db"),
        "TESTPILOT_CORS_ORIGIN": ui_url,
        "TESTPILOT_ADMIN_USERNAME": admin.username,
        "TESTPILOT_ADMIN_PASSWORD": admin.password,
    })
    procs: list[subprocess.Popen] = []
    logs = []
    try:
        boot = subprocess.run(
            [sys.executable, "-m", "app.cli", "create-admin"],
            cwd=BACKEND_DIR, env=backend_env, capture_output=True, text=True, timeout=120, check=False,
        )
        if boot.returncode != 0:
            # Output is deliberately not echoed: it could contain environment-derived details.
            raise RuntimeError(f"create-admin failed with exit code {boot.returncode}")
        # The server does not need the bootstrap credentials.
        server_env = {k: v for k, v in backend_env.items() if not k.startswith("TESTPILOT_ADMIN_")}

        api_log = open(tmp / "api.log", "wb")
        logs.append(api_log)
        api = subprocess.Popen(
            [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", str(api_port)],
            cwd=BACKEND_DIR, env=server_env, stdout=api_log, stderr=subprocess.STDOUT,
        )
        procs.append(api)
        _wait_http(f"{api_url}/health", api, "backend")

        ui_log = open(tmp / "ui.log", "wb")
        logs.append(ui_log)
        ui_env = minimal_env({"VITE_API_BASE_URL": api_url})
        npm = "npm.cmd" if os.name == "nt" else "npm"
        # Vite 8 allows one dev server per project by default (command lock); the isolated test server
        # must coexist with a developer's running server, so bypass the lock. Ports differ and are strict.
        ui = subprocess.Popen(
            [npm, "run", "dev", "--", "--host", "localhost", "--port", str(ui_port), "--strictPort",
             "--bypass-lock"],
            cwd=FRONTEND_DIR, env=ui_env, stdout=ui_log, stderr=subprocess.STDOUT,
        )
        procs.append(ui)
        _wait_http(ui_url, ui, "frontend")

        yield Stack(api_url=api_url, ui_url=ui_url, admin=admin)
    finally:
        for proc in reversed(procs):
            _kill_tree(proc)
        for handle in logs:
            handle.close()
        shutil.rmtree(tmp, ignore_errors=True)


def _api_login(stack: Stack, account: Account) -> dict:
    """Single API login for an account; returns the login response (contains the bearer token)."""
    response = httpx.post(
        f"{stack.api_url}/api/v1/auth/login",
        json={"username": account.username, "password": account.password},
        timeout=15,
    )
    assert response.status_code == 200, f"API login for {account.username} returned {response.status_code}"
    return response.json()


@pytest.fixture(scope="session")
def admin_session(stack: Stack) -> dict:
    """One login for the synthetic Admin, shared by the whole session."""
    return _api_login(stack, stack.admin)


@pytest.fixture(scope="session")
def admin_headers(admin_session: dict) -> dict[str, str]:
    """Authorization header for seeding data through the API as Admin."""
    return {"Authorization": f"Bearer {admin_session['access_token']}"}


@pytest.fixture(scope="session")
def tester_account(stack: Stack, admin_headers: dict[str, str]) -> Account:
    """Synthetic Tester created through the API (separate from the UI creation scenario)."""
    username = f"qa_tester_{secrets.token_hex(4)}"
    account = Account(username=username, role="Tester", password=secrets.token_urlsafe(24),
                      email=f"{username}@testpilot.invalid")
    response = httpx.post(
        f"{stack.api_url}/api/v1/users",
        headers=admin_headers,
        json={"username": username, "email": account.email, "password": account.password, "role": "Tester"},
        timeout=15,
    )
    assert response.status_code == 201, f"Tester seed returned {response.status_code}"
    return account


@pytest.fixture(scope="session")
def tester_session(stack: Stack, tester_account: Account) -> dict:
    """One login for the seeded Tester, shared by the whole session."""
    return _api_login(stack, tester_account)


@pytest.fixture(scope="session")
def api(stack: Stack) -> Iterator[httpx.Client]:
    """HTTP client bound to the isolated API."""
    with httpx.Client(base_url=f"{stack.api_url}/api/v1", timeout=15) as client:
        yield client


@pytest.fixture
def make_account(stack: Stack, admin_headers: dict[str, str]):
    """Factory for disposable synthetic users created through the API (they have not logged in yet)."""

    def _make(role: str) -> Account:
        username = f"qa_{role.lower()}_{secrets.token_hex(4)}"
        account = Account(username=username, role=role, password=secrets.token_urlsafe(24),
                          email=f"{username}@testpilot.invalid")
        response = httpx.post(
            f"{stack.api_url}/api/v1/users",
            headers=admin_headers,
            json={"username": username, "email": account.email, "password": account.password, "role": role},
            timeout=15,
        )
        assert response.status_code == 201, f"{role} seed returned {response.status_code}"
        return account

    return _make


@pytest.fixture
def login_session(stack: Stack):
    """Factory: performs one API login for an account and returns the login response."""
    return lambda account: _api_login(stack, account)


@pytest.fixture
def inject_session():
    """Factory: pre-loads a login response into a browser context's sessionStorage."""
    return _inject_session


def _inject_session(context: BrowserContext, session: dict) -> None:
    """Pre-load an existing session into sessionStorage so the UI needs no extra login."""
    payload = {"token": session["access_token"], "expiresAt": session["expires_at"], "user": session["user"]}
    context.add_init_script(
        f"if (!window.sessionStorage.getItem({SESSION_KEY!r})) "
        f"window.sessionStorage.setItem({SESSION_KEY!r}, {json.dumps(json.dumps(payload))});"
    )


@pytest.fixture
def anon_page(stack: Stack, context: BrowserContext, page: Page) -> Page:
    """Unauthenticated page."""
    page.set_default_timeout(15_000)
    return page


@pytest.fixture
def admin_page(stack: Stack, admin_session: dict, context: BrowserContext, page: Page) -> Page:
    """Page already signed in as Admin (session injected, no extra login)."""
    _inject_session(context, admin_session)
    page.set_default_timeout(15_000)
    page.goto(stack.ui_url)
    return page


@pytest.fixture
def tester_page(stack: Stack, tester_session: dict, context: BrowserContext, page: Page) -> Page:
    """Page already signed in as Tester (session injected, no extra login)."""
    _inject_session(context, tester_session)
    page.set_default_timeout(15_000)
    page.goto(stack.ui_url)
    return page


@pytest.fixture(scope="session")
def shot():
    """Screenshot helper: always masks password inputs, writes under evidence/e2e/screenshots."""
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)

    def _shot(page: Page, name: str) -> Path:
        path = SCREENSHOT_DIR / f"{name}.png"
        page.screenshot(path=str(path), mask=[page.locator("input[type=password]")], mask_color="#000000")
        return path

    return _shot


@pytest.fixture(scope="session", autouse=True)
def _clean_screenshots() -> None:
    """Start each run with a fresh screenshot folder."""
    if SCREENSHOT_DIR.exists():
        shutil.rmtree(SCREENSHOT_DIR)
    SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
