-- Mart: one row per team per season. Season-level totals including points vs
-- the bookmakers' expectation and finishing efficiency (goals per shot on
-- target). Grain = team-season.
with team_matches as (
    select * from {{ ref('fct_team_match') }}
)

select
    md5(concat_ws('|', season, team))                           as team_season_id,
    season,
    team,
    count(*)                                                    as matches_played,
    sum(case when outcome = 'W' then 1 else 0 end)              as wins,
    sum(case when outcome = 'D' then 1 else 0 end)              as draws,
    sum(case when outcome = 'L' then 1 else 0 end)              as losses,
    sum(goals_for)                                              as goals_for,
    sum(goals_against)                                          as goals_against,
    sum(goals_for) - sum(goals_against)                         as goal_difference,
    sum(points)                                                 as points,
    sum(expected_points)                                        as expected_points,
    sum(points) - sum(expected_points)                          as points_vs_expected,
    sum(shots_target_for)                                       as shots_on_target,
    cast(sum(goals_for) as double)
        / nullif(sum(shots_target_for), 0)                      as goals_per_shot_on_target
from team_matches
group by season, team
