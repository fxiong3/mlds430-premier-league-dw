"""Plotly chart builders for the Premier League dashboard.

Pure functions: DataFrame in, Figure out. Kept separate from the Streamlit
layout so each visual can be reasoned about and tested independently.
"""
from __future__ import annotations

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

HOME, DRAW, AWAY = "#2563eb", "#9ca3af", "#dc2626"


def win_rate_by_season(matches: pd.DataFrame, highlight_season: str | None = None) -> go.Figure:
    """Line chart: home / draw / away win share per season (home-advantage trend)."""
    grp = matches.groupby("season")["result"].value_counts(normalize=True).unstack(fill_value=0)
    grp = (grp * 100).reset_index().sort_values("season")

    fig = go.Figure()
    for code, name, color in [("H", "Home win", HOME), ("D", "Draw", DRAW), ("A", "Away win", AWAY)]:
        if code in grp.columns:
            fig.add_trace(
                go.Scatter(
                    x=grp["season"], y=grp[code], name=name, mode="lines+markers",
                    line=dict(color=color, width=3), marker=dict(size=7),
                )
            )
    # Call out the 2020-21 "no fans" season if present.
    if "2020-21" in set(grp["season"]):
        fig.add_vline(x="2020-21", line_dash="dot", line_color="#6b7280")
        fig.add_annotation(
            x="2020-21", y=grp["H"].max(), yshift=14,
            text="2020-21: matches behind closed doors", showarrow=False,
            font=dict(size=11, color="#6b7280"),
        )
    if highlight_season and highlight_season in set(grp["season"]):
        fig.add_vrect(
            x0=highlight_season, x1=highlight_season, line_width=0,
            fillcolor="#fbbf24", opacity=0.25,
        )
    fig.update_layout(
        yaxis_title="Share of matches (%)", xaxis_title="Season",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, x=0),
        margin=dict(t=40, b=10, l=10, r=10), height=380,
    )
    return fig


def expected_vs_actual(team_season: pd.DataFrame, season: str) -> go.Figure:
    """Scatter: odds-implied expected points vs actual points for one season."""
    df = team_season[team_season["season"] == season].copy()
    lim = max(df["points"].max(), df["expected_points"].max()) + 6

    fig = px.scatter(
        df, x="expected_points", y="points", text="team",
        color="points_vs_expected", color_continuous_scale="RdBu",
        color_continuous_midpoint=0,
        labels={
            "expected_points": "Expected points (from bookmaker odds)",
            "points": "Actual points",
            "points_vs_expected": "Pts vs odds",
        },
    )
    fig.add_trace(
        go.Scatter(
            x=[0, lim], y=[0, lim], mode="lines", name="Met expectation",
            line=dict(color="#9ca3af", dash="dash"), hoverinfo="skip", showlegend=False,
        )
    )
    fig.update_traces(textposition="top center", marker=dict(size=11), selector=dict(mode="markers+text"))
    fig.update_layout(
        margin=dict(t=30, b=10, l=10, r=10), height=460,
        xaxis_range=[0, lim], yaxis_range=[0, lim],
    )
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
