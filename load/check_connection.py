"""Quick Snowflake connectivity check.

Verifies your .env / key-pair setup before running the full load. Prints the
connected account, user, role and warehouse, or a clear error.

Run:
    python load/check_connection.py
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from snowflake_conn import connect  # noqa: E402


def main() -> int:
    try:
        conn = connect()
    except Exception as error:  # noqa: BLE001
        print(f"❌ Could not connect: {error}")
        return 1
    try:
        row = conn.cursor().execute(
            "SELECT current_account(), current_user(), current_role(), "
            "current_warehouse(), current_version()"
        ).fetchone()
    finally:
        conn.close()
    account, user, role, warehouse, version = row
    print("✅ Connected to Snowflake")
    print(f"   account   : {account}")
    print(f"   user      : {user}")
    print(f"   role      : {role}")
    print(f"   warehouse : {warehouse or '(none set — set SNOWFLAKE_WAREHOUSE)'}")
    print(f"   version   : {version}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
