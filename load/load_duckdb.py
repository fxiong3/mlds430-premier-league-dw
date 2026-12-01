"""Load the raw match CSV into a local DuckDB warehouse (dev target).

Mirrors ``load_snowflake.py`` so the dbt models run identically on both the
local DuckDB dev target and the Snowflake prod target. Creates ``main.matches``
with UPPERCASE column identifiers to match Snowflake's native folding, so the
dbt SQL is portable across engines.

Run:
    python load/load_duckdb.py
    python load/load_duckdb.py --raw data/raw/matches.csv --db data/dev.duckdb
"""
from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

import duckdb
import pandas as pd

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
logger = logging.getLogger("load_duckdb")


def load(raw_path: Path, db_path: Path) -> int:
    if not raw_path.exists():
        raise FileNotFoundError(
            f"Raw file {raw_path} not found. Run extract/extract.py first."
        )

    frame = pd.read_csv(raw_path)
    frame.columns = [c.upper() for c in frame.columns]

    db_path.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(db_path))
    try:
        con.execute("CREATE SCHEMA IF NOT EXISTS main")
        con.register("raw_frame", frame)
        con.execute("CREATE OR REPLACE TABLE main.matches AS SELECT * FROM raw_frame")
        n_rows = con.execute("SELECT count(*) FROM main.matches").fetchone()[0]
    finally:
        con.close()

    logger.info("Loaded %s rows into %s :: main.matches", n_rows, db_path)
    return int(n_rows)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Load raw CSV into DuckDB.")
    parser.add_argument("--raw", type=Path, default=Path("data/raw/matches.csv"))
    parser.add_argument("--db", type=Path, default=Path("data/dev.duckdb"))
    args = parser.parse_args(argv)
    try:
        load(args.raw, args.db)
    except Exception as error:  # noqa: BLE001 - CLI top-level guard
        logger.error("DuckDB load failed: %s", error)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
