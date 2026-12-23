"""Environment-based settings (read on every call so tests can override them)."""
import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    """Runtime configuration."""

    db_path: str
    session_ttl_minutes: int
    cors_origin: str
    login_max_failures: int = 5
    login_ip_max_failures: int = 20
    login_lockout_seconds: int = 30
    login_lockout_max_seconds: int = 900
    login_failure_window_seconds: int = 900

    @property
    def cors_origins(self) -> list[str]:
        """Explicit allowed origins parsed from a comma-separated list; wildcards are rejected."""
        origins = [o.strip().rstrip("/") for o in self.cors_origin.split(",") if o.strip()]
        return [o for o in origins if o != "*" and "*" not in o]


DEFAULT_CORS_ORIGINS = "http://localhost:5173,http://127.0.0.1:5173"
DEFAULT_DB_NAME = "testpilot.db"
BACKEND_DIR = Path(__file__).resolve().parents[1]


def _resolve_db_path(value: str) -> str:
    """Anchor a relative database path to the backend directory, not the process working directory.

    Otherwise launching from the repo root (e.g. ``uvicorn --app-dir backend``) silently opens a
    different, empty database than ``python -m app.cli`` run from ``backend/``.
    """
    path = Path(value)
    return str(path if path.is_absolute() else BACKEND_DIR / path)


def _positive_int(name: str, default: int, maximum: int) -> int:
    """Read a positive integer env var; invalid or non-positive values use the default, huge ones are clamped."""
    try:
        value = int(os.environ.get(name, str(default)))
    except ValueError:
        return default
    if value <= 0:
        return default
    return min(value, maximum)


def get_settings() -> Settings:
    """Load settings from environment variables with safe, non-secret defaults and sane upper bounds."""
    return Settings(
        db_path=_resolve_db_path(os.environ.get("TESTPILOT_DB_PATH", DEFAULT_DB_NAME)),
        session_ttl_minutes=_positive_int("TESTPILOT_SESSION_TTL_MINUTES", 480, 43_200),
        cors_origin=os.environ.get("TESTPILOT_CORS_ORIGIN", DEFAULT_CORS_ORIGINS),
        login_max_failures=_positive_int("TESTPILOT_LOGIN_MAX_FAILURES", 5, 1_000),
        login_ip_max_failures=_positive_int("TESTPILOT_LOGIN_IP_MAX_FAILURES", 20, 100_000),
        login_lockout_seconds=_positive_int("TESTPILOT_LOGIN_LOCKOUT_SECONDS", 30, 86_400),
        login_lockout_max_seconds=_positive_int("TESTPILOT_LOGIN_LOCKOUT_MAX_SECONDS", 900, 86_400),
        login_failure_window_seconds=_positive_int("TESTPILOT_LOGIN_FAILURE_WINDOW_SECONDS", 900, 86_400),
    )
