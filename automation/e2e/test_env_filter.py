"""Unit tests for the child-process environment allow-list used by the isolated E2E stack."""
from __future__ import annotations

from helpers import minimal_env

SOURCE = {
    "Path": "C:\\bin",
    "SYSTEMROOT": "C:\\Windows",
    "TEMP": "C:\\tmp",
    "TESTPILOT_ADMIN_PASSWORD": "inherited-synthetic-value",
    "TESTPILOT_DB_PATH": "inherited.db",
    "TESTPILOT_CORS_ORIGIN": "http://inherited.invalid",
    "VITE_API_BASE_URL": "http://inherited.invalid",
    "GITHUB_TOKEN": "inherited-synthetic-value",
    "NPM_CONFIG__AUTH": "inherited-synthetic-value",
    "NODE_OPTIONS": "--inspect",
}


def test_minimal_env_drops_inherited_testpilot_and_secret_variables():
    # Act
    env = minimal_env(source=SOURCE)

    # Assert
    assert not [k for k in env if k.upper().startswith(("TESTPILOT_", "VITE_"))]
    assert "GITHUB_TOKEN" not in env and "NPM_CONFIG__AUTH" not in env and "NODE_OPTIONS" not in env


def test_minimal_env_keeps_runtime_essentials_case_insensitively():
    # Act
    env = minimal_env(source=SOURCE)

    # Assert
    assert env["Path"] == "C:\\bin" and env["SYSTEMROOT"] == "C:\\Windows" and env["TEMP"] == "C:\\tmp"


def test_minimal_env_adds_only_explicit_test_variables():
    # Act
    env = minimal_env({"TESTPILOT_DB_PATH": "explicit.db"}, source=SOURCE)

    # Assert
    assert env["TESTPILOT_DB_PATH"] == "explicit.db"
    assert "TESTPILOT_CORS_ORIGIN" not in env
