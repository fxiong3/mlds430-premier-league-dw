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
from typing import Callable

REQUIRED = ("SNOWFLAKE_ACCOUNT", "SNOWFLAKE_USER")

# A settings getter: (key, default) -> value. Defaults to environment variables,
# but the Streamlit app passes one that also reads st.secrets.
Getter = Callable[..., "str | None"]


def _env_get(key: str, default: str | None = None) -> str | None:
    return os.environ.get(key, default)


def _private_key_bytes(get: Getter) -> bytes | None:
    """Load the PEM private key and return DER bytes, or None if not configured."""
    key_path = get("SNOWFLAKE_PRIVATE_KEY_PATH")
    if not key_path:
        return None

    path = Path(key_path).expanduser()
    if not path.exists():
        raise FileNotFoundError(f"SNOWFLAKE_PRIVATE_KEY_PATH points to a missing file: {path}")

    from cryptography.hazmat.primitives import serialization

    passphrase = get("SNOWFLAKE_PRIVATE_KEY_PASSPHRASE")
    private_key = serialization.load_pem_private_key(
        path.read_bytes(),
        password=passphrase.encode() if passphrase else None,
    )
    return private_key.private_bytes(
        encoding=serialization.Encoding.DER,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )


def connection_kwargs(get: Getter | None = None) -> dict[str, object]:
    """Build the kwargs for snowflake.connector.connect() from settings."""
    get = get or _env_get
    missing = [key for key in REQUIRED if not get(key)]
    if missing:
        raise EnvironmentError(
            "Missing required Snowflake settings: "
            + ", ".join(missing)
            + ". Copy .env.example to .env and fill it in."
        )

    kwargs: dict[str, object] = {
        "account": get("SNOWFLAKE_ACCOUNT"),
        "user": get("SNOWFLAKE_USER"),
        "role": get("SNOWFLAKE_ROLE", "ACCOUNTADMIN"),
        "warehouse": get("SNOWFLAKE_WAREHOUSE", "COMPUTE_WH"),
    }

    key_bytes = _private_key_bytes(get)
    if key_bytes is not None:
        kwargs["private_key"] = key_bytes
    elif get("SNOWFLAKE_PASSWORD"):
        kwargs["password"] = get("SNOWFLAKE_PASSWORD")
    else:
        raise EnvironmentError(
            "No Snowflake auth configured. Set SNOWFLAKE_PRIVATE_KEY_PATH "
            "(key-pair) or SNOWFLAKE_PASSWORD."
        )
    return kwargs


def connect(get: Getter | None = None):
    """Return an open Snowflake connection."""
    import snowflake.connector

    return snowflake.connector.connect(**connection_kwargs(get))
