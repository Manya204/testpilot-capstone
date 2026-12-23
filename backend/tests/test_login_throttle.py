"""Login throttling (per username and per IP, incremental lockout, no account enumeration)."""
import pytest
from fastapi.testclient import TestClient

from app.services import throttle
from tests.conftest import PASSWORD, seed_user

LOGIN = "/api/v1/auth/login"
WRONG = "not-the-password-123"


class FakeClock:
    """Controllable replacement for the throttle's monotonic clock."""

    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


@pytest.fixture
def clock(monkeypatch) -> FakeClock:
    fake = FakeClock()
    monkeypatch.setattr(throttle, "_clock", fake)
    return fake


@pytest.fixture(autouse=True)
def small_limits(monkeypatch) -> None:
    monkeypatch.setenv("TESTPILOT_LOGIN_MAX_FAILURES", "3")
    monkeypatch.setenv("TESTPILOT_LOGIN_IP_MAX_FAILURES", "50")
    monkeypatch.setenv("TESTPILOT_LOGIN_LOCKOUT_SECONDS", "10")
    monkeypatch.setenv("TESTPILOT_LOGIN_LOCKOUT_MAX_SECONDS", "40")
    monkeypatch.setenv("TESTPILOT_LOGIN_FAILURE_WINDOW_SECONDS", "100")


def _attempt(client: TestClient, username: str, password: str = WRONG, ip: str | None = None):
    headers = {}
    if ip:
        headers["X-Forwarded-For"] = ip  # must be ignored by the server
    return client.post(LOGIN, json={"username": username, "password": password}, headers=headers)


def test_lockout_after_max_failures_returns_429_with_retry_after(client, db_path, clock) -> None:
    seed_user(db_path, "lock.target", "Tester")
    for _ in range(3):
        assert _attempt(client, "lock.target").status_code == 401
    resp = _attempt(client, "lock.target")
    assert resp.status_code == 429
    assert resp.headers["retry-after"] == "10"
    assert resp.json()["error"]["code"] == "too_many_attempts"


def test_correct_password_is_also_rejected_while_locked(client, db_path, clock) -> None:
    seed_user(db_path, "lock.valid", "Tester")
    for _ in range(3):
        _attempt(client, "lock.valid")
    assert _attempt(client, "lock.valid", PASSWORD).status_code == 429


def test_unknown_and_known_accounts_are_throttled_identically(client, db_path, clock) -> None:
    seed_user(db_path, "real.user", "Tester")
    seen = {}
    for name in ("real.user", "ghost.user"):
        codes = [_attempt(client, name).status_code for _ in range(4)]
        resp = _attempt(client, name)
        seen[name] = (codes, resp.status_code, resp.json()["error"]["message"], resp.headers["retry-after"])
    assert seen["real.user"] == seen["ghost.user"]
    assert seen["real.user"][0] == [401, 401, 401, 429]


def test_username_match_is_case_insensitive(client, db_path, clock) -> None:
    seed_user(db_path, "case.user", "Tester")
    for name in ("case.user", "CASE.USER", "Case.User"):
        _attempt(client, name)
    assert _attempt(client, "case.USER").status_code == 429


def test_lockout_expires_and_login_succeeds_and_resets(client, db_path, clock) -> None:
    seed_user(db_path, "recover.user", "Tester")
    for _ in range(3):
        _attempt(client, "recover.user")
    clock.now += 11
    assert _attempt(client, "recover.user", PASSWORD).status_code == 200
    # Success cleared the counter: two more failures do not lock.
    assert _attempt(client, "recover.user").status_code == 401
    assert _attempt(client, "recover.user").status_code == 401
    assert _attempt(client, "recover.user").status_code == 401  # third failure, locks next time
    assert _attempt(client, "recover.user").status_code == 429


def test_lockout_grows_incrementally_up_to_the_cap(client, db_path, clock) -> None:
    seed_user(db_path, "grow.user", "Tester")
    waits = []
    for _ in range(3):
        _attempt(client, "grow.user")
    for _ in range(4):
        waits.append(int(_attempt(client, "grow.user").headers["retry-after"]))
        clock.now += waits[-1] + 1
        assert _attempt(client, "grow.user").status_code == 401  # failure beyond the limit doubles the lock
    waits.append(int(_attempt(client, "grow.user").headers["retry-after"]))
    assert waits == [10, 20, 40, 40, 40]


def test_attempts_while_locked_do_not_extend_the_lock(client, db_path, clock) -> None:
    seed_user(db_path, "steady.user", "Tester")
    for _ in range(3):
        _attempt(client, "steady.user")
    for _ in range(10):
        assert _attempt(client, "steady.user").status_code == 429
    clock.now += 11
    assert _attempt(client, "steady.user", PASSWORD).status_code == 200


def test_failures_decay_after_the_window(client, db_path, clock) -> None:
    seed_user(db_path, "decay.user", "Tester")
    for _ in range(2):
        _attempt(client, "decay.user")
    clock.now += 101
    assert _attempt(client, "decay.user").status_code == 401
    assert _attempt(client, "decay.user").status_code == 401
    assert _attempt(client, "decay.user").status_code == 401
    assert _attempt(client, "decay.user").status_code == 429


def test_ip_limit_locks_across_different_usernames(client, monkeypatch, clock) -> None:
    monkeypatch.setenv("TESTPILOT_LOGIN_IP_MAX_FAILURES", "4")
    for i in range(4):
        assert _attempt(client, f"spray.{i}").status_code == 401
    resp = _attempt(client, "spray.fresh")
    assert resp.status_code == 429 and "retry-after" in resp.headers


def test_forwarded_header_cannot_dodge_ip_tracking(client, monkeypatch, clock) -> None:
    monkeypatch.setenv("TESTPILOT_LOGIN_IP_MAX_FAILURES", "3")
    for i in range(3):
        _attempt(client, f"dodge.{i}", ip=f"203.0.113.{i}")
    assert _attempt(client, "dodge.new", ip="198.51.100.9").status_code == 429


def test_success_does_not_clear_ip_failures(client, db_path, monkeypatch, clock) -> None:
    monkeypatch.setenv("TESTPILOT_LOGIN_IP_MAX_FAILURES", "3")
    seed_user(db_path, "own.account", "Tester")
    _attempt(client, "x.one")
    _attempt(client, "x.two")
    assert _attempt(client, "own.account", PASSWORD).status_code == 200
    _attempt(client, "x.three")  # third IP failure
    assert _attempt(client, "own.account", PASSWORD).status_code == 429


def test_invalid_env_values_fall_back_to_defaults(monkeypatch) -> None:
    from app.config import get_settings

    monkeypatch.setenv("TESTPILOT_LOGIN_MAX_FAILURES", "abc")
    monkeypatch.setenv("TESTPILOT_LOGIN_LOCKOUT_SECONDS", "-5")
    cfg = get_settings()
    assert (cfg.login_max_failures, cfg.login_lockout_seconds) == (5, 30)


def test_normal_401_is_unchanged_below_the_limit(client, db_path, clock) -> None:
    seed_user(db_path, "plain.user", "Tester")
    resp = _attempt(client, "plain.user")
    assert resp.status_code == 401
    assert resp.json()["error"]["message"] == "Invalid username or password"
    assert "retry-after" not in resp.headers
