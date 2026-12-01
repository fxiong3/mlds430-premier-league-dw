"""Data access layer for the Streamlit dashboard.

Reads the dbt marts from whichever warehouse is configured:

    DW_BACKEND=duckdb   -> local data/dev.duckdb      (default, zero-config demo)
    DW_BACKEND=snowflake-> Snowflake, using SNOWFLAKE_* env vars / st.secrets

Keeping this behind a thin module lets the app query ``SELECT * FROM <table>``
and do light aggregation in pandas, so the same code runs on both engines.
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

MARTS = ("fct_matches", "fct_team_season")
_DEFAULT_DUCKDB = Path(__file__).resolve().parents[1] / "data" / "dev.duckdb"


def _secret(key: str, default: str | None = None) -> str | None:
    """Read from env first, then Streamlit secrets, then default."""
    if key in os.environ:
        return os.environ[key]
    try:
        if key in st.secrets:
            return st.secrets[key]
    except Exception:  # noqa: BLE001 - secrets file is optional
        pass
    return default


def backend() -> str:
    return (_secret("DW_BACKEND", "duckdb") or "duckdb").lower()


def _read_duckdb(table: str) -> pd.DataFrame:
    import duckdb

    db_path = Path(_secret("DUCKDB_PATH", str(_DEFAULT_DUCKDB)))
    if not db_path.exists():
        raise FileNotFoundError(
            f"DuckDB file {db_path} not found. Run the pipeline first:\n"
            "  python extract/extract.py && python load/load_duckdb.py\n"
            "  cd dbt/premier_league && dbt build --profiles-dir . --target dev"
        )
    con = duckdb.connect(str(db_path), read_only=True)
    try:
        df = con.execute(f"SELECT * FROM main.{table}").df()
    finally:
        con.close()
    df.columns = [c.lower() for c in df.columns]
    return df


def _read_snowflake(table: str) -> pd.DataFrame:
    # Reuse the shared connection helper (key-pair or password auth), passing a
    # getter that reads env first, then st.secrets.
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "load"))
    from snowflake_conn import connect  # noqa: PLC0415

    database = _secret("SNOWFLAKE_DATABASE", "PREMIER_LEAGUE")
    schema = _secret("SNOWFLAKE_SCHEMA", "ANALYTICS")
    conn = connect(get=_secret)
    try:
        df = conn.cursor().execute(
            f"SELECT * FROM {database}.{schema}.{table}"
        ).fetch_pandas_all()
    finally:
        conn.close()
    # Snowflake returns UPPERCASE column names; normalise to lower for the app.
    df.columns = [c.lower() for c in df.columns]
    return df


@st.cache_data(ttl=600, show_spinner="Loading warehouse data...")
def load_table(table: str) -> pd.DataFrame:
    """Load one mart table as a DataFrame (cached for 10 minutes)."""
    if table not in MARTS:
        raise ValueError(f"Unknown table {table!r}; expected one of {MARTS}.")
    if backend() == "snowflake":
        return _read_snowflake(table)
    return _read_duckdb(table)


def load_matches() -> pd.DataFrame:
    return load_table("fct_matches")


def load_team_season() -> pd.DataFrame:
    return load_table("fct_team_season")
