"""Shared Snowflake connection helper.

Supports two auth methods, chosen by environment variables:

  * Key-pair (recommended, matches the HW3/HW4 setup): set
    ``SNOWFLAKE_PRIVATE_KEY_PATH`` (and ``SNOWFLAKE_PRIVATE_KEY_PASSPHRASE`` if
    the key is encrypted). The private key file never leaves your machine.
  * Password: set ``SNOWFLAKE_PASSWORD``.

Used by both ``load_snowflake.py`` and ``check_connection.py`` so the auth logic
lives in one place.
"""
from __future__ import annotations

import os
from pathlib import Path

REQUIRED = ("SNOWFLAKE_ACCOUNT", "SNOWFLAKE_USER")


def _private_key_bytes() -> bytes | None:
    """Load the PEM private key and return DER bytes, or None if not configured."""
    key_path = os.environ.get("SNOWFLAKE_PRIVATE_KEY_PATH")
    if not key_path:
        return None

    path = Path(key_path).expanduser()
    if not path.exists():
        raise FileNotFoundError(f"SNOWFLAKE_PRIVATE_KEY_PATH points to a missing file: {path}")

    from cryptography.hazmat.primitives import serialization

    passphrase = os.environ.get("SNOWFLAKE_PRIVATE_KEY_PASSPHRASE")
    private_key = serialization.load_pem_private_key(
        path.read_bytes(),
        password=passphrase.encode() if passphrase else None,
    )
    return private_key.private_bytes(
        encoding=serialization.Encoding.DER,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )


def connection_kwargs() -> dict[str, object]:
    """Build the kwargs for snowflake.connector.connect() from the environment."""
    missing = [key for key in REQUIRED if not os.environ.get(key)]
    if missing:
        raise EnvironmentError(
            "Missing required Snowflake env vars: "
            + ", ".join(missing)
            + ". Copy .env.example to .env and fill it in."
        )

    kwargs: dict[str, object] = {
        "account": os.environ["SNOWFLAKE_ACCOUNT"],
        "user": os.environ["SNOWFLAKE_USER"],
        "role": os.environ.get("SNOWFLAKE_ROLE", "ACCOUNTADMIN"),
        "warehouse": os.environ.get("SNOWFLAKE_WAREHOUSE", "COMPUTE_WH"),
    }

    key_bytes = _private_key_bytes()
    if key_bytes is not None:
        kwargs["private_key"] = key_bytes
    elif os.environ.get("SNOWFLAKE_PASSWORD"):
        kwargs["password"] = os.environ["SNOWFLAKE_PASSWORD"]
    else:
        raise EnvironmentError(
            "No Snowflake auth configured. Set SNOWFLAKE_PRIVATE_KEY_PATH "
            "(key-pair) or SNOWFLAKE_PASSWORD."
        )
    return kwargs


def connect():
    """Return an open Snowflake connection."""
    import snowflake.connector

    return snowflake.connector.connect(**connection_kwargs())
