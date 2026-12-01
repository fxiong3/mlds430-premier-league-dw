"""Load the raw match CSV into Snowflake ``RAW.MATCHES`` (prod target).

Reads Snowflake credentials from environment variables (see ``.env.example``),
creates the database / RAW schema if needed, and (re)creates ``RAW.MATCHES``
from the extracted CSV. Column identifiers are UPPERCASE so the dbt models are
portable between Snowflake and the local DuckDB dev target.

Environment variables:
    SNOWFLAKE_ACCOUNT, SNOWFLAKE_USER, SNOWFLAKE_PASSWORD,
    SNOWFLAKE_ROLE, SNOWFLAKE_WAREHOUSE, SNOWFLAKE_DATABASE, SNOWFLAKE_SCHEMA

Run:
    python load/load_snowflake.py
"""
from __future__ import annotations

import argparse
import logging
import os
import sys
from pathlib import Path

import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger("load_snowflake")

RAW_SCHEMA = "RAW"
RAW_TABLE = "MATCHES"

REQUIRED_ENV = ("SNOWFLAKE_ACCOUNT", "SNOWFLAKE_USER", "SNOWFLAKE_PASSWORD")


def _config() -> dict[str, str]:
    missing = [key for key in REQUIRED_ENV if not os.environ.get(key)]
    if missing:
        raise EnvironmentError(
            "Missing required Snowflake env vars: "
            + ", ".join(missing)
            + ". Copy .env.example to .env and fill it in."
        )
    return {
        "account": os.environ["SNOWFLAKE_ACCOUNT"],
        "user": os.environ["SNOWFLAKE_USER"],
        "password": os.environ["SNOWFLAKE_PASSWORD"],
        "role": os.environ.get("SNOWFLAKE_ROLE", "ACCOUNTADMIN"),
        "warehouse": os.environ.get("SNOWFLAKE_WAREHOUSE", "COMPUTE_WH"),
        "database": os.environ.get("SNOWFLAKE_DATABASE", "PREMIER_LEAGUE"),
    }


def load(raw_path: Path) -> int:
    # Imported lazily so the rest of the repo (extract, dbt, tests) does not
    # require the Snowflake driver to be installed.
    import snowflake.connector
    from snowflake.connector.pandas_tools import write_pandas

    if not raw_path.exists():
        raise FileNotFoundError(
            f"Raw file {raw_path} not found. Run extract/extract.py first."
        )

    cfg = _config()
    frame = pd.read_csv(raw_path)
    frame.columns = [c.upper() for c in frame.columns]

    conn = snowflake.connector.connect(
        account=cfg["account"],
        user=cfg["user"],
        password=cfg["password"],
        role=cfg["role"],
        warehouse=cfg["warehouse"],
    )
    try:
        cur = conn.cursor()
        cur.execute(f"CREATE DATABASE IF NOT EXISTS {cfg['database']}")
        cur.execute(f"USE DATABASE {cfg['database']}")
        cur.execute(f"CREATE SCHEMA IF NOT EXISTS {RAW_SCHEMA}")
        cur.execute(f"USE SCHEMA {RAW_SCHEMA}")

        success, _, n_rows, _ = write_pandas(
            conn,
            frame,
            table_name=RAW_TABLE,
            database=cfg["database"],
            schema=RAW_SCHEMA,
            auto_create_table=True,
            overwrite=True,
            quote_identifiers=True,
        )
        if not success:
            raise RuntimeError("write_pandas reported failure loading Snowflake.")
    finally:
        conn.close()

    logger.info(
        "Loaded %s rows into %s.%s.%s",
        n_rows,
        cfg["database"],
        RAW_SCHEMA,
        RAW_TABLE,
    )
    return int(n_rows)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Load raw CSV into Snowflake.")
    parser.add_argument("--raw", type=Path, default=Path("data/raw/matches.csv"))
    args = parser.parse_args(argv)
    try:
        load(args.raw)
    except Exception as error:  # noqa: BLE001 - CLI top-level guard
        logger.error("Snowflake load failed: %s", error)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
