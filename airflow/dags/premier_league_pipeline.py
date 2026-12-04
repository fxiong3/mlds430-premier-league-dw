"""Airflow DAG orchestrating the Premier League pipeline (extra credit).

Runs the full flow on a weekly schedule so new match results flow through
automatically:

    extract  -> download the latest season CSVs from football-data.co.uk
    load     -> load the raw CSV into Snowflake RAW.MATCHES
    dbt_build-> run + test all dbt models (staging, intermediate, marts)
    verify   -> assert the mart is non-empty

Deployment notes
----------------
* Set ``PROJECT_DIR`` (env var ``PL_PROJECT_DIR``) to the repo path that is
  mounted into the Airflow worker.
* Snowflake credentials come from the same ``SNOWFLAKE_*`` environment
  variables used everywhere else (configure them on the worker / in the
  Airflow environment, mirroring the HW3/HW4 setup).
* ``catchup=False`` so missed weeks are not back-filled.
"""
from __future__ import annotations

import os
from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.bash import BashOperator
from airflow.operators.python import PythonOperator

PROJECT_DIR = os.environ.get("PL_PROJECT_DIR", "/opt/airflow/project")
DBT_DIR = f"{PROJECT_DIR}/dbt/premier_league"

default_args = {
    "owner": "feng_xiong",
    "retries": 1,
    "retry_delay": timedelta(minutes=5),
}


def _extract() -> None:
    """Download the latest season CSVs to data/raw/matches.csv."""
    import sys

    sys.path.insert(0, PROJECT_DIR)
    from extract.extract import extract  # noqa: PLC0415

    from pathlib import Path

    extract(2015, datetime.now().year, Path(PROJECT_DIR) / "data" / "raw" / "matches.csv")


def _load() -> None:
    """Load the raw CSV into Snowflake RAW.MATCHES."""
    import sys

    sys.path.insert(0, PROJECT_DIR)
    from load.load_snowflake import load  # noqa: PLC0415

    from pathlib import Path

    load(Path(PROJECT_DIR) / "data" / "raw" / "matches.csv")


def _verify() -> None:
    """Fail the run if the headline mart is empty."""
    import sys

    sys.path.insert(0, PROJECT_DIR)
    # Reuse the shared helper so verify uses the SAME auth (key-pair by
    # default) as load_snowflake and dbt --target prod. Hard-coding password
    # auth here made the DAG fail under the project's recommended key-pair setup.
    from load.snowflake_conn import connect  # noqa: PLC0415

    database = os.environ.get("SNOWFLAKE_DATABASE", "PREMIER_LEAGUE")
    schema = os.environ.get("SNOWFLAKE_SCHEMA", "ANALYTICS")
    conn = connect()
    try:
        # Coverage check: every season except the most recent (which may be in
        # progress) must have 20 teams that each played 38 games. This catches a
        # silently dropped or partial season that a plain count(*) would miss.
        coverage = conn.cursor().execute(
            f"""
            SELECT season, count(*) AS teams, min(matches_played) AS min_gp
            FROM {database}.{schema}.FCT_TEAM_SEASON
            GROUP BY season ORDER BY season
            """
        ).fetchall()
    finally:
        conn.close()

    if not coverage:
        raise ValueError("fct_team_season is empty - pipeline produced no data.")

    latest = coverage[-1][0]
    incomplete = [
        (season, teams, min_gp)
        for season, teams, min_gp in coverage
        if season != latest and (teams != 20 or min_gp != 38)
    ]
    if incomplete:
        raise ValueError(
            "fct_team_season has incomplete non-latest seasons "
            f"(expected 20 teams x 38 games): {incomplete}"
        )
    print(f"Verification OK: {len(coverage)} seasons, latest in progress = {latest}.")


with DAG(
    dag_id="premier_league_pipeline",
    description="EPL end-to-end pipeline: extract -> Snowflake -> dbt -> verify",
    default_args=default_args,
    start_date=datetime(2026, 11, 1),
    schedule="@weekly",
    catchup=False,
    tags=["mlds430", "dbt", "snowflake"],
) as dag:
    extract_task = PythonOperator(task_id="extract", python_callable=_extract)
    load_task = PythonOperator(task_id="load_snowflake", python_callable=_load)
    dbt_build = BashOperator(
        task_id="dbt_build",
        bash_command=f"cd {DBT_DIR} && dbt build --profiles-dir . --target prod",
    )
    verify_task = PythonOperator(task_id="verify", python_callable=_verify)

    extract_task >> load_task >> dbt_build >> verify_task
