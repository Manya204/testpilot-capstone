"""Password hashing (Argon2id) and opaque session token helpers."""
import hashlib
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError

_hasher = PasswordHasher()
_dummy_hash: str | None = None


def hash_password(password: str) -> str:
    """Return an Argon2id encoded hash."""
    return _hasher.hash(password)


def verify_password(encoded_hash: str, password: str) -> bool:
    """Constant-time verification; never raises for mismatches."""
    try:
        return _hasher.verify(encoded_hash, password)
    except (VerificationError, InvalidHashError):
        return False


def needs_rehash(encoded_hash: str) -> bool:
    """True when the stored hash uses outdated parameters."""
    return _hasher.check_needs_rehash(encoded_hash)


def dummy_verify(password: str) -> None:
    """Burn comparable time for unknown users to equalise login timing."""
    global _dummy_hash
    if _dummy_hash is None:
        _dummy_hash = _hasher.hash(secrets.token_urlsafe(16))
    verify_password(_dummy_hash, password)


def new_token() -> str:
    """Generate an opaque, URL-safe session token."""
    return secrets.token_urlsafe(32)


def hash_token(token: str) -> str:
    """SHA-256 hex digest; only this value is persisted."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()
