"""Integration checks on the built DuckDB marts.

Complements the dbt schema tests with analytical invariants. Skipped
automatically if the dev warehouse has not been built yet.
"""
from __future__ import annotations

from pathlib import Path

import pytest

duckdb = pytest.importorskip("duckdb")

DB_PATH = Path(__file__).resolve().parents[1] / "data" / "dev.duckdb"
pytestmark = pytest.mark.skipif(
    not DB_PATH.exists(),
    reason="dev.duckdb not built; run extract + load_duckdb + dbt build first.",
)


@pytest.fixture(scope="module")
def con():
    connection = duckdb.connect(str(DB_PATH), read_only=True)
    yield connection
    connection.close()


def test_fct_matches_grain_is_unique(con):
    total, distinct = con.execute(
        "SELECT count(*), count(distinct match_id) FROM main.fct_matches"
    ).fetchone()
    assert total == distinct > 0


def test_implied_probabilities_sum_to_one(con):
    worst = con.execute(
        """
        SELECT max(abs(prob_home_win + prob_draw + prob_away_win - 1))
        FROM main.fct_matches
        """
    ).fetchone()[0]
    assert worst < 1e-9


def test_points_vs_expected_is_consistent(con):
    # points_with_odds - expected_points should equal points_vs_expected (both
    # measured over the matches that had odds) per team-season.
    bad = con.execute(
        """
        SELECT count(*) FROM main.fct_team_season
        WHERE abs((points_with_odds - expected_points) - points_vs_expected) > 1e-6
        """
    ).fetchone()[0]
    assert bad == 0


def test_each_team_plays_38_in_completed_seasons(con):
    # Completed EPL seasons have 20 teams * 38 games. The current (partial)
    # season is excluded by the HAVING clause.
    offenders = con.execute(
        """
        WITH per_team AS (
            SELECT season, team, matches_played FROM main.fct_team_season
        ),
        season_totals AS (
            SELECT season, sum(matches_played) AS games FROM per_team GROUP BY season
        )
        SELECT count(*) FROM per_team p
        JOIN season_totals s USING (season)
        WHERE s.games = 760          -- 20*38 full season
          AND p.matches_played <> 38
        """
    ).fetchone()[0]
    assert offenders == 0
