"""Management commands: `python -m app.cli init-db` and `python -m app.cli create-admin`."""
import argparse
import os
import sqlite3
import sys

from pydantic import TypeAdapter, ValidationError

from app import security
from app.db import connect, init_db, transaction, utc_now
from app.repositories import users as users_repo
from app.schemas import Email, NewPassword, Username

_USERNAME = TypeAdapter(Username)
_EMAIL = TypeAdapter(Email)
_PASSWORD = TypeAdapter(NewPassword)


def cmd_init_db() -> int:
    """Create the schema if the database is new."""
    applied = init_db()
    print("Schema applied." if applied else "Database already initialised; nothing to do.")
    return 0


def _validate(username: str, email: str, password: str) -> str | None:
    """Validate with the API's own Pydantic types; return a message that never contains the password."""
    for name, adapter, value in (
        ("Username", _USERNAME, username),
        ("Email", _EMAIL, email),
        ("Password", _PASSWORD, password),
    ):
        try:
            adapter.validate_python(value)
        except ValidationError:
            rules = {
                "Username": "3-50 characters of letters, digits, '.', '_' or '-'",
                "Email": "a valid address of at most 254 characters",
                "Password": "12-128 characters",
            }
            return f"{name} is invalid: must be {rules[name]}."
    return None


def cmd_create_admin() -> int:
    """Create the bootstrap Admin from environment variables (no defaults, nothing echoed)."""
    username = os.environ.get("TESTPILOT_ADMIN_USERNAME", "").strip()
    password = os.environ.get("TESTPILOT_ADMIN_PASSWORD", "")
    if not username or not password:
        print("TESTPILOT_ADMIN_USERNAME and TESTPILOT_ADMIN_PASSWORD must be set.", file=sys.stderr)
        return 1
    email = os.environ.get("TESTPILOT_ADMIN_EMAIL", "").strip() or f"{username}@testpilot.invalid"
    problem = _validate(username, email, password)
    if problem:
        print(problem, file=sys.stderr)
        return 1
    init_db()
    conn = connect()
    try:
        if users_repo.get_by_username(conn, username) or users_repo.get_by_email(conn, email):
            print("A user with that username or email already exists; nothing to do.", file=sys.stderr)
            return 1
        try:
            with transaction(conn):
                users_repo.insert(conn, username, email, security.hash_password(password), "Admin", utc_now())
        except sqlite3.IntegrityError:
            print("A user with that username or email already exists; nothing to do.", file=sys.stderr)
            return 1
    finally:
        conn.close()
    print(f"Admin '{username}' created.")
    return 0


def main(argv: list[str] | None = None) -> int:
    """CLI entry point."""
    parser = argparse.ArgumentParser(prog="app.cli")
    parser.add_argument("command", choices=["init-db", "create-admin"])
    args = parser.parse_args(argv)
    return cmd_init_db() if args.command == "init-db" else cmd_create_admin()


if __name__ == "__main__":
    sys.exit(main())
