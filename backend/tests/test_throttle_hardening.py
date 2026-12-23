"""Throttle hardening: IPv6 /64 grouping, eviction keeps locks, env bounds, test env isolation (R-02, R-05, R-06)."""
import os

import pytest

from app.config import get_settings
from app.errors import AppError
from app.services import throttle


@pytest.fixture
def clock(monkeypatch):
    state = {"now": 1000.0}
    monkeypatch.setattr(throttle, "_clock", lambda: state["now"])
    return state


@pytest.mark.parametrize(
    "address, expected",
    [
        ("203.0.113.7", "203.0.113.7"),
        ("2001:db8:1:2:aaaa:bbbb:cccc:dddd", "2001:db8:1:2::/64"),
        ("2001:db8:1:2:1111:2222:3333:4444", "2001:db8:1:2::/64"),
        ("2001:db8:1:3::1", "2001:db8:1:3::/64"),
        ("::ffff:203.0.113.7", "203.0.113.7"),
        ("fe80::1%eth0", "fe80::/64"),
        ("not-an-ip", "not-an-ip"),
    ],
)
def test_ip_key_normalisation(address: str, expected: str) -> None:
    assert throttle._ip_key(address) == expected


def test_rotating_addresses_inside_one_ipv6_64_share_the_ip_limit(monkeypatch, clock) -> None:
    monkeypatch.setenv("TESTPILOT_LOGIN_IP_MAX_FAILURES", "3")
    for i in range(3):
        throttle.record_failure(f"user{i}", f"2001:db8:9:9::{i + 1}")
    with pytest.raises(AppError) as exc:
        throttle.check_allowed("fresh", "2001:db8:9:9:ffff::1")
    assert exc.value.status_code == 429
    throttle.check_allowed("fresh", "2001:db8:9:8::1")  # different /64 is unaffected


def test_eviction_never_removes_an_active_lock(monkeypatch, clock) -> None:
    monkeypatch.setattr(throttle, "_MAX_TRACKED_KEYS", 5)
    monkeypatch.setenv("TESTPILOT_LOGIN_MAX_FAILURES", "1")
    monkeypatch.setenv("TESTPILOT_LOGIN_IP_MAX_FAILURES", "1000")
    throttle.record_failure("victim", None)  # locked immediately
    for i in range(20):
        clock["now"] += 0.1
        throttle.record_failure(f"noise{i}", None)
    with pytest.raises(AppError) as exc:
        throttle.check_allowed("victim", None)
    assert exc.value.status_code == 429


def test_env_values_are_clamped_to_upper_bounds(monkeypatch) -> None:
    monkeypatch.setenv("TESTPILOT_LOGIN_MAX_FAILURES", "999999999999")
    monkeypatch.setenv("TESTPILOT_LOGIN_LOCKOUT_SECONDS", "999999999999")
    monkeypatch.setenv("TESTPILOT_SESSION_TTL_MINUTES", "999999999")
    cfg = get_settings()
    assert cfg.login_max_failures == 1_000
    assert cfg.login_lockout_seconds == 86_400
    assert cfg.session_ttl_minutes == 43_200


@pytest.mark.parametrize("raw", ["0", "-1", "abc", "", "1.5"])
def test_invalid_env_values_use_defaults(monkeypatch, raw: str) -> None:
    monkeypatch.setenv("TESTPILOT_LOGIN_MAX_FAILURES", raw)
    monkeypatch.setenv("TESTPILOT_SESSION_TTL_MINUTES", raw)
    cfg = get_settings()
    assert (cfg.login_max_failures, cfg.session_ttl_minutes) == (5, 480)


def test_ambient_testpilot_env_is_not_inherited_by_tests() -> None:
    assert [k for k in os.environ if k.startswith("TESTPILOT_")] == []
