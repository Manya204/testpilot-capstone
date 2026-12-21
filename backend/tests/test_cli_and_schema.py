"""Management CLI and schema initialisation."""
import sqlite3

import pytest

from app import cli
from app.db import connect, init_db
from conftest import PASSWORD


def test_init_db_is_idempotent_and_enforces_foreign_keys(tmp_path):
    path = str(tmp_path / "fresh.db")
    assert init_db(path) is True
    assert init_db(path) is False
    conn = connect(path)
    assert conn.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO test_cases (tc_key, title, steps, expected_result, priority, status, created_by,"
            " created_at, updated_at) VALUES ('x', 't', 's', 'e', 'Low', 'Draft', 999, 'n', 'n')"
        )
    conn.close()


def test_create_admin_refuses_without_environment(tmp_path, monkeypatch):
    monkeypatch.setenv("TESTPILOT_DB_PATH", str(tmp_path / "cli.db"))
    monkeypatch.delenv("TESTPILOT_ADMIN_USERNAME", raising=False)
    monkeypatch.delenv("TESTPILOT_ADMIN_PASSWORD", raising=False)
    assert cli.main(["create-admin"]) == 1


def test_create_admin_rejects_short_password_and_creates_once(tmp_path, monkeypatch):
    monkeypatch.setenv("TESTPILOT_DB_PATH", str(tmp_path / "cli.db"))
    monkeypatch.setenv("TESTPILOT_ADMIN_USERNAME", "admin.cli")
    monkeypatch.setenv("TESTPILOT_ADMIN_PASSWORD", "short")
    assert cli.main(["create-admin"]) == 1
    monkeypatch.setenv("TESTPILOT_ADMIN_PASSWORD", PASSWORD)
    assert cli.main(["create-admin"]) == 0
    assert cli.main(["create-admin"]) == 1
    conn = connect(str(tmp_path / "cli.db"))
    row = conn.execute("SELECT role, password_hash FROM users").fetchone()
    conn.close()
    assert row["role"] == "Admin" and row["password_hash"].startswith("$argon2id$")
