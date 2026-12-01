-- Intermediate: reshape to one row per TEAM per match (long format).
-- Each match becomes a home row and an away row (UNION ALL). Bet365 odds are
-- converted to overround-adjusted implied probabilities, and each team row
-- carries its actual points (3/1/0) alongside its odds-implied expected points.
with matches as (
    select * from {{ ref('stg_matches') }}
),

with_inverse as (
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
        inv_home / (inv_home + inv_draw + inv_away) as prob_home,
        inv_draw / (inv_home + inv_draw + inv_away) as prob_draw,
        inv_away / (inv_home + inv_draw + inv_away) as prob_away
    from with_inverse
),

home_rows as (
    select
        match_id,
        season,
        match_date,
        home_team                                   as team,
        away_team                                   as opponent,
        'home'                                      as venue,
        home_goals                                  as goals_for,
        away_goals                                  as goals_against,
        home_shots                                  as shots_for,
        away_shots                                  as shots_against,
        home_shots_target                           as shots_target_for,
        away_shots_target                           as shots_target_against,
        case result when 'H' then 'W' when 'D' then 'D' else 'L' end as outcome,
        case result when 'H' then 3  when 'D' then 1  else 0   end as points,
        prob_home                                   as win_prob,
        prob_draw                                   as draw_prob,
        3 * prob_home + 1 * prob_draw               as expected_points
    from normalised
),

away_rows as (
    select
        match_id,
        season,
        match_date,
        away_team                                   as team,
        home_team                                   as opponent,
        'away'                                      as venue,
        away_goals                                  as goals_for,
        home_goals                                  as goals_against,
        away_shots                                  as shots_for,
        home_shots                                  as shots_against,
        away_shots_target                           as shots_target_for,
        home_shots_target                           as shots_target_against,
        case result when 'A' then 'W' when 'D' then 'D' else 'L' end as outcome,
        case result when 'A' then 3  when 'D' then 1  else 0   end as points,
        prob_away                                   as win_prob,
        prob_draw                                   as draw_prob,
        3 * prob_away + 1 * prob_draw               as expected_points
    from normalised
),

unioned as (
    select * from home_rows
    union all
    select * from away_rows
)

select
    md5(concat_ws('|', match_id, venue)) as team_match_id,
    *
from unioned
