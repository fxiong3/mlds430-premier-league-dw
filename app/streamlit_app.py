"""Premier League analytics dashboard.

End of the pipeline: reads the dbt marts (fct_matches, fct_team_season) from
Snowflake or the local DuckDB dev warehouse and answers three questions:

  1. How big is home advantage, and did it change (e.g. the 2020-21 no-fans season)?
  2. Which teams beat the bookmakers' expected points?
  3. Which teams are the most clinical finishers (goals per shot on target)?

Run:  streamlit run app/streamlit_app.py
"""
from __future__ import annotations

import sys
from pathlib import Path

import streamlit as st

# Allow "streamlit run app/streamlit_app.py" from the repo root.
sys.path.insert(0, str(Path(__file__).resolve().parent))

import charts  # noqa: E402
from data import backend, load_matches, load_team_season  # noqa: E402

st.set_page_config(page_title="Premier League Data Warehouse", page_icon="⚽", layout="wide")


def main() -> None:
    st.title("⚽ Premier League — Odds, Home Advantage & Finishing")
    st.caption(
        "End-to-end pipeline: football-data.co.uk → Python → Snowflake → dbt → Streamlit. "
        f"Serving from **{backend()}**."
    )

    try:
        matches = load_matches()
        team_season = load_team_season()
    except Exception as error:  # noqa: BLE001 - surface setup problems clearly in the UI
        st.error(str(error))
        st.stop()

    seasons = sorted(team_season["season"].unique())
    default_idx = seasons.index("2024-25") if "2024-25" in seasons else len(seasons) - 1

    with st.sidebar:
        st.header("Filters")
        season = st.selectbox("Season (drives the team charts)", seasons, index=default_idx)
        st.markdown("---")
        st.metric("Seasons in warehouse", len(seasons))
        st.metric("Matches in warehouse", f"{len(matches):,}")

    # ---- KPI row -----------------------------------------------------------
    season_matches = matches[matches["season"] == season]
    home_pct = 100 * (season_matches["result"] == "H").mean()
    season_teams = team_season[team_season["season"] == season]
    top_over = season_teams.sort_values("points_vs_expected", ascending=False).iloc[0]
    best_finish = season_teams.sort_values("goals_per_shot_on_target", ascending=False).iloc[0]

    c1, c2, c3, c4 = st.columns(4)
    c1.metric(f"Home win % ({season})", f"{home_pct:.1f}%")
    c2.metric("Matches played", f"{len(season_matches):,}")
    c3.metric("Beat the odds most", top_over["team"], f"+{top_over['points_vs_expected']:.1f} pts")
    c4.metric("Best finisher", best_finish["team"], f"{best_finish['goals_per_shot_on_target']:.3f} G/SoT")

    st.markdown("---")

    # ---- Chart 1: home advantage over time ---------------------------------
    st.subheader("1 · Home advantage over time")
    st.markdown(
        "Share of home / draw / away results per season. **2020-21** is the clear "
        "outlier — the only season where away wins outnumber home wins."
    )
    st.plotly_chart(charts.win_rate_by_season(matches, season), use_container_width=True)

    # ---- Charts 2 & 3 ------------------------------------------------------
    left, right = st.columns(2)
    with left:
        st.subheader(f"2 · Who beat the bookmakers — {season}")
        st.markdown("Teams **above** the dashed line earned more points than their odds implied.")
        st.plotly_chart(charts.expected_vs_actual(team_season, season), use_container_width=True)
    with right:
        st.subheader(f"3 · Finishing efficiency — {season}")
        st.markdown("Goals scored per shot on target.")
        st.plotly_chart(charts.goals_per_shot(team_season, season), use_container_width=True)

    # ---- Supporting table --------------------------------------------------
    with st.expander(f"Season table — {season}"):
        table = season_teams.sort_values("points", ascending=False)[
            [
                "team", "matches_played", "wins", "draws", "losses",
                "goals_for", "goals_against", "goal_difference", "points",
                "expected_points", "points_vs_expected", "goals_per_shot_on_target",
            ]
        ].reset_index(drop=True)
        st.dataframe(table, use_container_width=True, hide_index=True)


if __name__ == "__main__":
    main()
