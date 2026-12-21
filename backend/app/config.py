"""Environment-based settings (read on every call so tests can override them)."""
import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    """Runtime configuration."""

    db_path: str
    session_ttl_minutes: int
    cors_origin: str


def get_settings() -> Settings:
    """Load settings from environment variables with safe, non-secret defaults."""
    try:
        ttl = int(os.environ.get("TESTPILOT_SESSION_TTL_MINUTES", "480"))
    except ValueError:
        ttl = 480
    return Settings(
        db_path=os.environ.get("TESTPILOT_DB_PATH", "testpilot.db"),
        session_ttl_minutes=ttl if ttl > 0 else 480,
        cors_origin=os.environ.get("TESTPILOT_CORS_ORIGIN", "http://localhost:5173"),
    )
