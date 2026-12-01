-- Mart: one row per team per match, enriched with running (cumulative) actual
-- and expected points across the season. Grain = team-match. Powers the
-- "who beat the bookmakers" and form analyses.
with team_matches as (
    select * from {{ ref('int_team_matches') }}
)

select
    team_match_id,
    match_id,
    season,
    match_date,
    team,
    opponent,
    venue,
    goals_for,
    goals_against,
    shots_for,
    shots_against,
    shots_target_for,
    shots_target_against,
    outcome,
    points,
    win_prob,
    draw_prob,
    expected_points,
    row_number() over (
        partition by season, team
        order by match_date, match_id
    ) as matchday,
    sum(points) over (
        partition by season, team
        order by match_date, match_id
        rows between unbounded preceding and current row
    ) as cumulative_points,
    sum(expected_points) over (
        partition by season, team
        order by match_date, match_id
        rows between unbounded preceding and current row
    ) as cumulative_expected_points
from team_matches
