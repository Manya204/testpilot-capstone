"""Synthetic-data seeding helpers that use the API directly (keeps UI tests independent and fast)."""
from __future__ import annotations

import os
import secrets
from collections.abc import Mapping

import httpx

# Names (compared case-insensitively) that child processes need to run on Windows/Linux. Everything else,
# including inherited TESTPILOT_*, VITE_*, tokens and unrelated secrets, is deliberately NOT forwarded.
_ENV_ALLOW = frozenset(
    name.upper()
    for name in (
        "PATH", "PATHEXT", "SYSTEMROOT", "SYSTEMDRIVE", "WINDIR", "COMSPEC", "OS", "USERNAME",
        "TEMP", "TMP", "TMPDIR", "USERPROFILE", "HOME", "HOMEDRIVE", "HOMEPATH",
        "APPDATA", "LOCALAPPDATA", "PROGRAMDATA", "PROGRAMFILES", "PROGRAMFILES(X86)", "PROGRAMW6432",
        "COMMONPROGRAMFILES", "COMMONPROGRAMFILES(X86)", "COMMONPROGRAMW6432",
        "NUMBER_OF_PROCESSORS", "PROCESSOR_ARCHITECTURE", "LANG", "LC_ALL", "TZ",
        "NODE", "NODE_PATH", "NODE_EXTRA_CA_CERTS", "NPM_CONFIG_CACHE", "NPM_CONFIG_PREFIX",
    )
)


def minimal_env(explicit: Mapping[str, str] | None = None, source: Mapping[str, str] | None = None) -> dict[str, str]:
    """Allow-listed process environment plus explicitly supplied test variables.

    ``source`` defaults to ``os.environ`` and exists so the filter can be unit tested.
    """
    base = os.environ if source is None else source
    env = {k: v for k, v in base.items() if k.upper() in _ENV_ALLOW}
    env.update(explicit or {})
    return env


def unique(prefix: str) -> str:
    """Unique synthetic label, safe for search filters."""
    return f"{prefix} {secrets.token_hex(4)}"


def _post(api: httpx.Client, headers: dict[str, str], path: str, body: dict) -> dict:
    response = api.post(path, json=body, headers=headers)
    assert response.status_code == 201, f"seed POST {path} returned {response.status_code}"
    return response.json()


def seed_requirement(api: httpx.Client, headers: dict[str, str], title: str | None = None) -> dict:
    """Create a synthetic requirement."""
    return _post(api, headers, "/requirements",
                 {"title": title or unique("E2E requirement"), "description": "Synthetic E2E data.",
                  "priority": "Medium"})


def seed_test_case(api: httpx.Client, headers: dict[str, str], requirement_ids: list[int] | None = None,
                   title: str | None = None) -> dict:
    """Create a synthetic test case."""
    return _post(api, headers, "/test-cases",
                 {"title": title or unique("E2E test case"), "steps": "1. Open page\n2. Observe",
                  "expected_result": "Page renders", "priority": "Medium",
                  "requirement_ids": requirement_ids or []})


def seed_execution(api: httpx.Client, headers: dict[str, str], test_case_id: int, result: str = "Fail") -> dict:
    """Record a synthetic execution."""
    return _post(api, headers, f"/test-cases/{test_case_id}/executions",
                 {"result": result, "environment": "e2e-env", "build_version": "0.0.0-e2e"})


def seed_defect(api: httpx.Client, headers: dict[str, str], execution_id: int | None = None,
                title: str | None = None) -> dict:
    """Create a synthetic defect."""
    return _post(api, headers, "/defects",
                 {"title": title or unique("E2E defect"), "severity": "High", "execution_id": execution_id})
