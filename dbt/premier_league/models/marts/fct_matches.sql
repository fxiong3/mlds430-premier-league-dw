-- Mart: one row per match with odds converted to win/draw/loss probabilities
-- and both teams' actual vs expected points. Grain = match.
with matches as (
    select * from {{ ref('stg_matches') }}
),

with_probs as (
    select
        *,
        1.0 / nullif(odds_home, 0) as inv_home,
        1.0 / nullif(odds_draw, 0) as inv_draw,
        1.0 / nullif(odds_away, 0) as inv_away
    from matches
),

normalised as (
    select
        *,
        inv_home / (inv_home + inv_draw + inv_away) as prob_home_win,
        inv_draw / (inv_home + inv_draw + inv_away) as prob_draw,
        inv_away / (inv_home + inv_draw + inv_away) as prob_away_win
    from with_probs
)

select
    match_id,
    season,
    match_date,
    home_team,
    away_team,
    home_goals,
    away_goals,
    result,
    home_shots,
    away_shots,
    home_shots_target,
    away_shots_target,
    odds_home,
    odds_draw,
    odds_away,
    prob_home_win,
    prob_draw,
    prob_away_win,
    3 * prob_home_win + 1 * prob_draw                       as home_expected_points,
    3 * prob_away_win + 1 * prob_draw                       as away_expected_points,
    case result when 'H' then 3 when 'D' then 1 else 0 end  as home_actual_points,
    case result when 'A' then 3 when 'D' then 1 else 0 end  as away_actual_points
from normalised
