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
    serving = (
        "Snowflake · PREMIER_LEAGUE.ANALYTICS"
        if backend() == "snowflake"
        else "local DuckDB dev copy"
    )
    st.caption(
        "End-to-end pipeline: football-data.co.uk → Python → Snowflake → dbt → Streamlit. "
        f"Serving live from **{serving}**."
    )

    try:
        matches = load_matches()
        team_season = load_team_season()
    except Exception as error:  # noqa: BLE001 - surface setup problems clearly in the UI
        st.error(str(error))
        st.stop()

    # A season is "complete" once all 20 teams have played their 38 games; the
    # current season is still in progress, so default to the latest full one.
    games_played = team_season.groupby("season")["matches_played"].min()
    complete = {s for s, m in games_played.items() if m >= 38}
    seasons = sorted(team_season["season"].unique())
    complete_seasons = [s for s in seasons if s in complete]
    default_season = complete_seasons[-1] if complete_seasons else seasons[-1]

    def season_label(s: str) -> str:
        return s if s in complete else f"{s} (in progress, {int(games_played[s])}/38)"

    with st.sidebar:
        st.header("Filters")
        season = st.selectbox(
            "Season (drives the team charts)", seasons,
            index=seasons.index(default_season), format_func=season_label,
        )
        if season not in complete:
            st.warning(f"{season} is still in progress — team totals are partial.")
        st.markdown("---")
        st.metric("Seasons in warehouse", len(seasons))
        st.metric("Matches in warehouse", f"{len(matches):,}")

    # ---- Headline + KPI row ------------------------------------------------
    # Home-win share per season drives the fixed 2020-21 headline (the no-fans
    # season); it stays put regardless of the season filter so the key finding
    # is always on screen.
    home_share = 100 * matches.assign(_h=matches["result"] == "H").groupby("season")["_h"].mean()
    season_matches = matches[matches["season"] == season]
    home_pct = 100 * (season_matches["result"] == "H").mean()
    season_teams = team_season[team_season["season"] == season]
    top_over = season_teams.sort_values("points_vs_expected", ascending=False).iloc[0]
    best_finish = season_teams.sort_values("goals_per_shot_on_target", ascending=False).iloc[0]

    # Baseline = average home-win % across complete seasons other than 2020-21.
    other_complete = [s for s in home_share.index if s in complete and s != "2020-21"]
    baseline = home_share[other_complete].mean() if other_complete else None

    c1, c2, c3, c4 = st.columns(4)
    if "2020-21" in home_share.index:
        delta = (
            f"{home_share['2020-21'] - baseline:+.1f} pp vs other seasons"
            if baseline is not None
            else None
        )
        c1.metric(
            "Home win % — 2020-21 (no fans)", f"{home_share['2020-21']:.1f}%",
            delta=delta, delta_color="off",
        )
    else:
        # No 2020-21 in the warehouse — fall back to the long-run average.
        complete_avg = home_share[[s for s in home_share.index if s in complete]].mean()
        c1.metric("Home win % — complete-season avg", f"{complete_avg:.1f}%")
    sel_delta = f"{home_pct - baseline:+.1f} pp vs avg" if baseline is not None else None
    c2.metric(f"Home win % — {season}", f"{home_pct:.1f}%", delta=sel_delta, delta_color="off")
    c3.metric(
        "Beat the odds most", top_over["team"],
        f"{top_over['points_vs_expected']:+.1f} pts vs odds", delta_color="off",
    )
    c4.metric(
        "Best finisher", best_finish["team"],
        f"{best_finish['goals_per_shot_on_target']:.3f} G/SoT", delta_color="off",
    )

    st.markdown("---")

    # ---- Chart 1: home advantage over time ---------------------------------
    st.subheader("1 · How big is home advantage — and did it vanish without fans?")
    # Derive the headline claim from the data (don't hard-code it): which
    # complete seasons actually had more away wins than home wins?
    res_share = matches.groupby(["season", "result"]).size().unstack(fill_value=0)
    away_ahead = sorted(
        s for s in res_share.index
        if s in complete and res_share.loc[s].get("A", 0) > res_share.loc[s].get("H", 0)
    )
    if len(away_ahead) == 1:
        claim = f"**{away_ahead[0]}** is the only complete season where away wins outnumber home wins."
    elif away_ahead:
        claim = f"Away wins outnumber home wins in **{', '.join(away_ahead)}**."
    else:
        claim = "Home wins outnumber away wins in every complete season."
    st.markdown("Share of home / draw / away results per season. " + claim)
    st.plotly_chart(
        charts.win_rate_by_season(matches, season, complete=complete),
        use_container_width=True,
    )

    # ---- Charts 2 & 3 ------------------------------------------------------
    left, right = st.columns(2)
    with left:
        st.subheader(f"2 · Who beat the bookmakers? — {season}")
        st.markdown("Teams **above** the dashed line earned more points than their odds implied.")
        st.plotly_chart(charts.expected_vs_actual(team_season, season), use_container_width=True)
    with right:
        st.subheader(f"3 · Who finishes most clinically? — {season}")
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
