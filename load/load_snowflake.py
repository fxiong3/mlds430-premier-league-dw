"""Load the raw match CSV into Snowflake ``RAW.MATCHES`` (prod target).

Reads connection settings from environment variables (see ``.env.example``) and
connects via ``load/snowflake_conn.py`` (key-pair or password auth). Creates the
database / RAW schema if needed and (re)creates ``RAW.MATCHES`` from the
extracted CSV. Column identifiers are UPPERCASE so the dbt models are portable
between Snowflake and the local DuckDB dev target.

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

sys.path.insert(0, str(Path(__file__).resolve().parent))
from snowflake_conn import connect  # noqa: E402

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger("load_snowflake")

RAW_SCHEMA = "RAW"
RAW_TABLE = "MATCHES"


def load(raw_path: Path) -> int:
    # Imported lazily so the rest of the repo (extract, dbt, tests) does not
    # require the Snowflake driver to be installed.
    from snowflake.connector.pandas_tools import write_pandas

    if not raw_path.exists():
        raise FileNotFoundError(
            f"Raw file {raw_path} not found. Run extract/extract.py first."
        )

    database = os.environ.get("SNOWFLAKE_DATABASE", "PREMIER_LEAGUE")
    frame = pd.read_csv(raw_path)
    frame.columns = [c.upper() for c in frame.columns]

    conn = connect()
    try:
        cur = conn.cursor()
        cur.execute(f"CREATE DATABASE IF NOT EXISTS {database}")
        cur.execute(f"USE DATABASE {database}")
        cur.execute(f"CREATE SCHEMA IF NOT EXISTS {RAW_SCHEMA}")
        cur.execute(f"USE SCHEMA {RAW_SCHEMA}")

        success, _, n_rows, _ = write_pandas(
            conn,
            frame,
            table_name=RAW_TABLE,
            database=database,
            schema=RAW_SCHEMA,
            auto_create_table=True,
            overwrite=True,
            quote_identifiers=True,
        )
        if not success:
            raise RuntimeError("write_pandas reported failure loading Snowflake.")
    finally:
        conn.close()

    logger.info("Loaded %s rows into %s.%s.%s", n_rows, database, RAW_SCHEMA, RAW_TABLE)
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
