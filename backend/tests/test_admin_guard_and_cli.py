"""Last-Admin guard is atomic (BEGIN IMMEDIATE) and the bootstrap CLI validates like the API."""
import sqlite3
import threading

import pytest

from app import cli
from app.db import connect
from app.repositories import users as users_repo
from app.schemas import UserUpdate
from app.services import users as users_service
from tests.conftest import PASSWORD, seed_user


def _active_admins(db_path: str) -> int:
    conn = connect(db_path)
    try:
        return users_repo.count_active_admins(conn)
    finally:
        conn.close()


def test_guard_runs_while_holding_the_write_lock(db_path, monkeypatch) -> None:
    first = seed_user(db_path, "admin.one", "Admin")
    seed_user(db_path, "admin.two", "Admin")
    observed: dict[str, str] = {}
    real_count = users_repo.count_active_admins

    def spying_count(conn: sqlite3.Connection) -> int:
        other = sqlite3.connect(db_path, timeout=0.2)
        try:
            other.execute("BEGIN IMMEDIATE")
            observed["other_writer"] = "acquired"
        except sqlite3.OperationalError as exc:
            observed["other_writer"] = str(exc)
        finally:
            other.close()
        return real_count(conn)

    monkeypatch.setattr(users_repo, "count_active_admins", spying_count)
    conn = connect(db_path)
    try:
        users_service.update(conn, first, UserUpdate(role="Tester"))
    finally:
        conn.close()
    assert "locked" in observed["other_writer"]


def test_concurrent_demotions_never_leave_zero_active_admins(db_path) -> None:
    ids = [seed_user(db_path, "race.admin.a", "Admin"), seed_user(db_path, "race.admin.b", "Admin")]
    barrier = threading.Barrier(2)
    outcomes: list[str] = []

    def demote(user_id: int) -> None:
        conn = connect(db_path)
        try:
            barrier.wait()
            users_service.update(conn, user_id, UserUpdate(is_active=False))
            outcomes.append("ok")
        except Exception as exc:  # noqa: BLE001 - recording the outcome type is the point
            outcomes.append(type(exc).__name__)
        finally:
            conn.close()

    threads = [threading.Thread(target=demote, args=(i,)) for i in ids]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(outcomes) == ["AppError", "ok"]
    assert _active_admins(db_path) == 1


def test_rejected_last_admin_change_rolls_back_and_releases_lock(db_path) -> None:
    only = seed_user(db_path, "sole.admin", "Admin")
    conn = connect(db_path)
    try:
        with pytest.raises(Exception, match="zero active Admins"):
            users_service.update(conn, only, UserUpdate(role="Tester"))
        assert not conn.in_transaction
    finally:
        conn.close()
    other = connect(db_path)
    other.execute("BEGIN IMMEDIATE")  # lock must be free again
    other.rollback()
    other.close()
    assert _active_admins(db_path) == 1


@pytest.fixture
def cli_env(tmp_path, monkeypatch):
    monkeypatch.setenv("TESTPILOT_DB_PATH", str(tmp_path / "cli.db"))
    monkeypatch.setenv("TESTPILOT_ADMIN_USERNAME", "admin.cli")
    monkeypatch.setenv("TESTPILOT_ADMIN_PASSWORD", PASSWORD)
    monkeypatch.delenv("TESTPILOT_ADMIN_EMAIL", raising=False)
    return str(tmp_path / "cli.db")


@pytest.mark.parametrize("username", ["ab", "has space", "bad/slash", "x" * 51, "emoji\u2603user"])
def test_cli_rejects_usernames_the_api_would_reject(cli_env, monkeypatch, capsys, username) -> None:
    monkeypatch.setenv("TESTPILOT_ADMIN_USERNAME", username)
    assert cli.main(["create-admin"]) == 1
    assert "Username is invalid" in capsys.readouterr().err


@pytest.mark.parametrize("email", ["not-an-email", "a@b", "two@@example.test", "sp ace@example.test"])
def test_cli_rejects_invalid_email(cli_env, monkeypatch, capsys, email) -> None:
    monkeypatch.setenv("TESTPILOT_ADMIN_EMAIL", email)
    assert cli.main(["create-admin"]) == 1
    assert "Email is invalid" in capsys.readouterr().err


@pytest.mark.parametrize("length, expected", [(11, 1), (12, 0), (128, 0), (129, 1)])
def test_cli_password_length_boundaries(cli_env, monkeypatch, length, expected) -> None:
    monkeypatch.setenv("TESTPILOT_ADMIN_PASSWORD", "a" * length)
    assert cli.main(["create-admin"]) == expected


def test_cli_never_prints_the_password(cli_env, monkeypatch, capsys) -> None:
    secret = "Zz9-" + "q" * 140  # too long: error path
    monkeypatch.setenv("TESTPILOT_ADMIN_PASSWORD", secret)
    assert cli.main(["create-admin"]) == 1
    monkeypatch.setenv("TESTPILOT_ADMIN_PASSWORD", PASSWORD)
    assert cli.main(["create-admin"]) == 0
    assert cli.main(["create-admin"]) == 1  # duplicate path
    out = capsys.readouterr()
    assert secret not in out.out + out.err and PASSWORD not in out.out + out.err


def test_cli_duplicate_email_gives_clean_message(cli_env, monkeypatch, capsys) -> None:
    monkeypatch.setenv("TESTPILOT_ADMIN_EMAIL", "shared@example.test")
    assert cli.main(["create-admin"]) == 0
    monkeypatch.setenv("TESTPILOT_ADMIN_USERNAME", "admin.second")
    assert cli.main(["create-admin"]) == 1
    err = capsys.readouterr().err
    assert "already exists" in err and "Traceback" not in err


def test_cli_integrity_error_is_reported_cleanly(cli_env, monkeypatch, capsys) -> None:
    def boom(*_args, **_kwargs):
        raise sqlite3.IntegrityError("UNIQUE constraint failed: users.username")

    monkeypatch.setattr(users_repo, "insert", boom)
    assert cli.main(["create-admin"]) == 1
    err = capsys.readouterr().err
    assert "already exists" in err and "UNIQUE" not in err and "Traceback" not in err
