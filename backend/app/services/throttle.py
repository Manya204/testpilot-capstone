"""In-memory login throttling with incremental lockout.

Failures are tracked per submitted username (case-insensitive, whether or not the account exists, so
responses never reveal account existence) and per client IP. Once a key reaches its failure limit it
is locked for ``base * 2**(extra failures)`` seconds, capped at the configured maximum. Attempts made
while locked are rejected without being verified or counted, so a lock cannot be extended by hammering.

State is per process and lost on restart (documented limitation in docs/security-review.md).
"""
import ipaddress
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass

from app.config import get_settings
from app.errors import AppError

_MAX_TRACKED_KEYS = 10_000

_clock: Callable[[], float] = time.monotonic


@dataclass
class _Entry:
    failures: int = 0
    last_failure: float = 0.0
    locked_until: float = 0.0


_lock = threading.Lock()
_entries: dict[str, _Entry] = {}


def reset_all() -> None:
    """Forget all tracked attempts (used by tests)."""
    with _lock:
        _entries.clear()


def _ip_key(client_ip: str) -> str:
    """Normalise a client address: IPv4-mapped IPv6 becomes IPv4; other IPv6 groups by /64.

    A single IPv6 subscriber typically controls a whole /64, so per-address tracking would let one
    attacker rotate through 2**64 addresses and never hit the per-IP limit.
    """
    try:
        addr = ipaddress.ip_address(client_ip.split("%", 1)[0])
    except ValueError:
        return client_ip
    if isinstance(addr, ipaddress.IPv6Address):
        if addr.ipv4_mapped is not None:
            return str(addr.ipv4_mapped)
        return str(ipaddress.ip_network(f"{addr}/64", strict=False))
    return str(addr)


def _keys(username: str, client_ip: str | None) -> list[tuple[str, int]]:
    """Return (key, failure limit) pairs to evaluate for one attempt."""
    cfg = get_settings()
    keys = [(f"u:{username.strip().lower()}", cfg.login_max_failures)]
    if client_ip:
        keys.append((f"ip:{_ip_key(client_ip)}", cfg.login_ip_max_failures))
    return keys


def _prune(now: float, window: float) -> None:
    """Drop stale entries; when over capacity evict the oldest *unlocked* entries first.

    Locked entries are never evicted to make room, so flooding with unique usernames cannot be used
    to erase an active lockout.
    """
    stale = [k for k, e in _entries.items() if e.locked_until <= now and now - e.last_failure > window]
    for key in stale:
        del _entries[key]
    excess = len(_entries) - _MAX_TRACKED_KEYS
    if excess > 0:
        unlocked = [k for k, e in _entries.items() if e.locked_until <= now]
        for key in sorted(unlocked, key=lambda k: _entries[k].last_failure)[:excess]:
            del _entries[key]


def check_allowed(username: str, client_ip: str | None) -> None:
    """Raise a generic 429 with Retry-After if the username or IP is currently locked."""
    now = _clock()
    with _lock:
        remaining = 0.0
        for key, _limit in _keys(username, client_ip):
            entry = _entries.get(key)
            if entry and entry.locked_until > now:
                remaining = max(remaining, entry.locked_until - now)
    if remaining > 0:
        retry_after = max(1, int(remaining + 0.999))
        raise AppError(
            429,
            "too_many_attempts",
            "Too many login attempts. Try again later.",
            headers={"Retry-After": str(retry_after)},
        )


def record_failure(username: str, client_ip: str | None) -> None:
    """Count a failed attempt and apply an incremental lockout when a limit is reached."""
    cfg = get_settings()
    now = _clock()
    with _lock:
        _prune(now, cfg.login_failure_window_seconds)
        for key, limit in _keys(username, client_ip):
            entry = _entries.setdefault(key, _Entry())
            if now - entry.last_failure > cfg.login_failure_window_seconds and entry.locked_until <= now:
                entry.failures = 0
            entry.failures += 1
            entry.last_failure = now
            if entry.failures >= limit:
                extra = min(entry.failures - limit, 30)
                lockout = min(cfg.login_lockout_seconds * (2**extra), cfg.login_lockout_max_seconds)
                entry.locked_until = now + lockout


def record_success(username: str) -> None:
    """Clear the username's failure state after a successful login.

    The IP counter is deliberately kept: resetting it would let an attacker holding one valid account
    clear their own IP's failure history between guesses against other accounts.
    """
    with _lock:
        _entries.pop(f"u:{username.strip().lower()}", None)
