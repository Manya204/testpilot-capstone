"""Management commands: `python -m app.cli init-db` and `python -m app.cli create-admin`."""
import argparse
import os
import sys

from app import security
from app.db import connect, init_db, transaction, utc_now
from app.repositories import users as users_repo


def cmd_init_db() -> int:
    """Create the schema if the database is new."""
    applied = init_db()
    print("Schema applied." if applied else "Database already initialised; nothing to do.")
    return 0


def cmd_create_admin() -> int:
    """Create the bootstrap Admin from environment variables (no defaults)."""
    username = os.environ.get("TESTPILOT_ADMIN_USERNAME", "").strip()
    password = os.environ.get("TESTPILOT_ADMIN_PASSWORD", "")
    if not username or not password:
        print("TESTPILOT_ADMIN_USERNAME and TESTPILOT_ADMIN_PASSWORD must be set.", file=sys.stderr)
        return 1
    if not 3 <= len(username) <= 50 or len(password) < 12:
        print("Username must be 3-50 chars and password at least 12 chars.", file=sys.stderr)
        return 1
    init_db()
    conn = connect()
    try:
        if users_repo.get_by_username(conn, username):
            print("User already exists; nothing to do.", file=sys.stderr)
            return 1
        with transaction(conn):
            users_repo.insert(
                conn, username, f"{username}@testpilot.invalid", security.hash_password(password), "Admin", utc_now()
            )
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
