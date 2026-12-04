"""Plotly chart builders for the Premier League dashboard.

Pure functions: DataFrame in, Figure out. Kept separate from the Streamlit
layout so each visual can be reasoned about and tested independently.
"""
from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

HOME, DRAW, AWAY = "#2563eb", "#9ca3af", "#dc2626"


def win_rate_by_season(
    matches: pd.DataFrame,
    highlight_season: str | None = None,
    complete: set[str] | None = None,
) -> go.Figure:
    """Line chart: home / draw / away win share per season (home-advantage trend).

    ``complete`` is the set of fully-played seasons; any season not in it is an
    in-progress one and is drawn with an open marker + "in progress" note so a
    partial data point isn't read as a full season.
    """
    grp = matches.groupby("season")["result"].value_counts(normalize=True).unstack(fill_value=0)
    grp = (grp * 100).reset_index().sort_values("season")
    season_list = list(grp["season"])
    complete = set(complete) if complete is not None else set(season_list)
    symbols = ["circle" if s in complete else "circle-open" for s in season_list]
    sizes = [7 if s in complete else 11 for s in season_list]

    fig = go.Figure()
    for code, name, color in [("H", "Home win", HOME), ("D", "Draw", DRAW), ("A", "Away win", AWAY)]:
        if code in grp.columns:
            fig.add_trace(
                go.Scatter(
                    x=grp["season"], y=grp[code], name=name, mode="lines+markers",
                    line=dict(color=color, width=3),
                    marker=dict(size=sizes, symbol=symbols, line=dict(width=1.5, color=color)),
                )
            )
    for s in season_list:
        if s not in complete:
            fig.add_annotation(
                x=s, yref="paper", y=1.0, yshift=-2, text="in progress",
                showarrow=False, font=dict(size=10, color="#b45309"),
            )
    # Call out the 2020-21 "no fans" season if present.
    if "2020-21" in set(grp["season"]):
        fig.add_vline(x="2020-21", line_dash="dot", line_color="#6b7280")
        fig.add_annotation(
            x="2020-21", y=grp["H"].max(), yshift=14,
            text="2020-21: matches behind closed doors", showarrow=False,
            font=dict(size=11, color="#6b7280"),
        )
    # A zero-width vrect is invisible on a categorical axis, so mark the selected
    # season with a thick translucent vertical line instead.
    if highlight_season and highlight_season in set(grp["season"]):
        fig.add_vline(
            x=highlight_season, line_width=16, line_color="#fbbf24", opacity=0.30,
        )
    fig.update_layout(
        yaxis_title="Share of matches (%)", xaxis_title="Season",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
        margin=dict(t=40, b=10, l=10, r=10), height=380,
        hovermode="x unified",
    )
    fig.update_yaxes(ticksuffix="%")
    return fig


def expected_vs_actual(team_season: pd.DataFrame, season: str) -> go.Figure:
    """Scatter: odds-implied expected points vs actual points for one season."""
    df = team_season[team_season["season"] == season].copy()

    # Tight, square axes so the 45-degree "met expectation" line is a true
    # diagonal and the points fill the plot instead of hugging a corner.
    both = pd.concat([df["points"], df["expected_points"]])
    lo, hi = both.min() - 5, both.max() + 5

    # Label only the 3 biggest over- and under-performers; the rest stay on
    # hover so the mid-table doesn't collapse into an unreadable pile of names.
    ranked = df.sort_values("points_vs_expected")
    label_teams = set(ranked.head(3)["team"]) | set(ranked.tail(3)["team"])
    df["label"] = df["team"].where(df["team"].isin(label_teams), "")

    fig = px.scatter(
        df, x="expected_points", y="points", text="label",
        color="points_vs_expected", color_continuous_scale="RdBu",
        color_continuous_midpoint=0, custom_data=["team", "points_vs_expected"],
        labels={
            "expected_points": "Expected points (from bookmaker odds)",
            "points": "Actual points",
            "points_vs_expected": "Pts vs odds",
        },
    )
    fig.update_traces(
        textposition="top center",
        marker=dict(size=12, line=dict(width=1, color="#374151")),
        hovertemplate=(
            "<b>%{customdata[0]}</b><br>Expected %{x:.1f} pts · "
            "Actual %{y:.0f} pts<br>%{customdata[1]:+.1f} vs odds<extra></extra>"
        ),
        selector=dict(mode="markers+text"),
    )
    fig.add_trace(
        go.Scatter(
            x=[lo, hi], y=[lo, hi], mode="lines", name="Met expectation",
            line=dict(color="#9ca3af", dash="dash"), hoverinfo="skip", showlegend=False,
        )
    )
    fig.add_annotation(
        x=hi, y=hi, text="met expectation", showarrow=False,
        xanchor="right", yanchor="bottom", font=dict(size=11, color="#6b7280"),
    )
    fig.update_layout(
        margin=dict(t=30, b=10, l=10, r=10), height=460,
        xaxis_range=[lo, hi], yaxis_range=[lo, hi], coloraxis_showscale=False,
    )
    fig.update_yaxes(scaleanchor="x", scaleratio=1)
    return fig


def goals_per_shot(team_season: pd.DataFrame, season: str) -> go.Figure:
    """Bar chart: finishing efficiency (goals per shot on target) by team."""
    df = team_season[team_season["season"] == season].copy()
    df = df.sort_values("goals_per_shot_on_target", ascending=True)
    fig = px.bar(
        df, x="goals_per_shot_on_target", y="team", orientation="h",
        color="goals_per_shot_on_target", color_continuous_scale="Blues",
        labels={"goals_per_shot_on_target": "Goals per shot on target", "team": ""},
    )
    fig.update_layout(
        margin=dict(t=30, b=10, l=10, r=10), height=520,
        coloraxis_showscale=False,
    )
    return fig
