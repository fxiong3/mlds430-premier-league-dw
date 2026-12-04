"""Extract English Premier League match data from football-data.co.uk.

This replaces the Fivetran step in the pipeline with a direct Python API pull
(explicitly allowed by the assignment). For every season from 2015-16 onward it
downloads the season CSV, keeps a consistent subset of columns under their
*original* football-data names (renaming is left to the dbt staging model),
enriches each row with a ``season`` label and load metadata, normalises the
mixed-format match date to ISO ``YYYY-MM-DD``, and writes a single tidy raw CSV.

The output file is the hand-off point to the warehouse:
    - ``load/load_snowflake.py`` loads it into Snowflake ``RAW.MATCHES`` (prod)
    - ``load/load_duckdb.py`` loads it into the local DuckDB dev warehouse (dev)

Run:
    python extract/extract.py                 # 2015-16 -> current season
    python extract/extract.py --start 2018    # from 2018-19 onward
    python extract/extract.py --out data/raw/matches.csv
"""
from __future__ import annotations

import argparse
import io
import logging
import sys
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import requests

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s"
)
logger = logging.getLogger("extract")

# football-data.co.uk Premier League ("E0") season archive.
BASE_URL = "https://www.football-data.co.uk/mmz4281/{code}/E0.csv"
REQUEST_TIMEOUT = 30  # seconds

# Original football-data columns we keep. Renaming/typing happens in dbt staging;
# we only select a stable subset so the schema is identical across seasons.
SOURCE_COLUMNS = [
    "Date",
    "HomeTeam",
    "AwayTeam",
    "FTHG",  # full-time home goals
    "FTAG",  # full-time away goals
    "FTR",   # full-time result: H / D / A
    "HS",    # home shots
    "AS",    # away shots  (SQL reserved word -> quoted in staging)
    "HST",   # home shots on target
    "AST",   # away shots on target
    "HC",    # home corners
    "AC",    # away corners
    "HY",    # home yellow cards
    "AY",    # away yellow cards
    "HR",    # home red cards
    "AR",    # away red cards
    "B365H", # Bet365 home win odds (decimal)
    "B365D", # Bet365 draw odds
    "B365A", # Bet365 away win odds
]

DEFAULT_OUT = Path("data/raw/matches.csv")


def season_catalog(start_year: int, end_year: int) -> list[tuple[str, str]]:
    """Return ``[(code, label), ...]`` e.g. ``[("1516", "2015-16"), ...]``."""
    catalog = []
    for year in range(start_year, end_year + 1):
        code = f"{year % 100:02d}{(year + 1) % 100:02d}"
        label = f"{year}-{(year + 1) % 100:02d}"
        catalog.append((code, label))
    return catalog


def fetch_season(code: str, label: str) -> pd.DataFrame | None:
    """Download and shape one season. Returns ``None`` if the season is absent."""
    url = BASE_URL.format(code=code)
    try:
        resp = requests.get(url, timeout=REQUEST_TIMEOUT)
    except requests.RequestException as error:
        # Fail loud: a transient network error must NOT silently drop a season
        # (that would leave the warehouse missing a year with a green run).
        # Raising lets the caller / Airflow retry handle it.
        raise RuntimeError(
            f"Season {label}: download failed ({error}). Aborting instead of "
            "dropping the season."
        ) from error

    if resp.status_code == 404:
        # Only a genuine 404 is skippable: the newest season may not be
        # published yet. Everything else is a real failure.
        logger.info("Season %s: not published yet (404) - skipping", label)
        return None
    if not resp.ok:
        raise RuntimeError(
            f"Season {label}: HTTP {resp.status_code} from {url}. Aborting "
            "instead of dropping the season."
        )

    # football-data files are latin-1 and occasionally have trailing blank rows.
    raw = pd.read_csv(
        io.BytesIO(resp.content), encoding="latin-1", on_bad_lines="skip"
    )
    raw = raw.dropna(how="all")
    raw = raw[raw["HomeTeam"].notna()] if "HomeTeam" in raw.columns else raw

    missing = [c for c in SOURCE_COLUMNS if c not in raw.columns]
    if missing:
        logger.warning("Season %s: missing columns %s", label, missing)
    keep = [c for c in SOURCE_COLUMNS if c in raw.columns]
    frame = raw[keep].copy()

    # The one normalisation done at extract time: dates arrive as DD/MM/YY in
    # older files and DD/MM/YYYY in newer ones. Normalise to ISO so the staging
    # model can cast portably on both Snowflake and DuckDB.
    frame["Date"] = pd.to_datetime(
        frame["Date"], dayfirst=True, format="mixed", errors="coerce"
    ).dt.strftime("%Y-%m-%d")

    # Provenance / enrichment columns.
    frame.insert(0, "season", label)
    frame["source_file"] = url
    frame["load_ts"] = datetime.now(timezone.utc).isoformat()

    n_bad_date = int(frame["Date"].isna().sum())
    if n_bad_date:
        logger.warning("Season %s: %s rows with unparseable date", label, n_bad_date)
    logger.info("Season %s: %s matches", label, len(frame))
    return frame


def extract(start_year: int, end_year: int, out_path: Path) -> pd.DataFrame:
    """Download every available season and write the combined raw CSV."""
    frames: list[pd.DataFrame] = []
    for code, label in season_catalog(start_year, end_year):
        season_df = fetch_season(code, label)
        if season_df is not None and not season_df.empty:
            frames.append(season_df)

    if not frames:
        raise RuntimeError(
            "No seasons were downloaded. Check your network connection or the "
            "football-data.co.uk availability."
        )

    combined = pd.concat(frames, ignore_index=True)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    combined.to_csv(out_path, index=False)
    logger.info(
        "Wrote %s matches across %s seasons -> %s",
        len(combined),
        combined["season"].nunique(),
        out_path,
    )
    return combined


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Extract EPL match data.")
    parser.add_argument(
        "--start", type=int, default=2015, help="First season start year (default 2015)."
    )
    parser.add_argument(
        "--end",
        type=int,
        default=datetime.now().year,
        help="Last season start year (default: current calendar year).",
    )
    parser.add_argument(
        "--out", type=Path, default=DEFAULT_OUT, help=f"Output CSV (default {DEFAULT_OUT})."
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        extract(args.start, args.end, args.out)
    except Exception as error:  # noqa: BLE001 - top-level guard for a CLI entrypoint
        logger.error("Extraction failed: %s", error)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
