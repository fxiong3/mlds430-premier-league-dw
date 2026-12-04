-- Staging: one clean, typed row per match.
--   * renames football-data's cryptic columns to readable snake_case
--   * casts numeric and date fields
--   * drops rows without a valid result and de-duplicates on the natural key
with source as (
    select * from {{ source('raw', 'matches') }}
),

renamed as (
    select
        season,
        cast(date as date)                      as match_date,
        hometeam                                as home_team,
        awayteam                                as away_team,
        cast(fthg as integer)                   as home_goals,
        cast(ftag as integer)                   as away_goals,
        ftr                                     as result,            -- H / D / A
        cast(hs  as integer)                    as home_shots,
        cast("AS" as integer)                   as away_shots,        -- "AS" is reserved
        cast(hst as integer)                    as home_shots_target,
        cast(ast as integer)                    as away_shots_target,
        cast(hc  as integer)                    as home_corners,
        cast(ac  as integer)                    as away_corners,
        cast(hy  as integer)                    as home_yellows,
        cast(ay  as integer)                    as away_yellows,
        cast(hr  as integer)                    as home_reds,
        cast(ar  as integer)                    as away_reds,
        cast(b365h as double)                   as odds_home,
        cast(b365d as double)                   as odds_draw,
        cast(b365a as double)                   as odds_away
    from source
    where hometeam is not null
      and ftr in ('H', 'D', 'A')
),

deduped as (
    select
        *,
        row_number() over (
            partition by season, match_date, home_team, away_team
            order by home_goals desc
        ) as _rn
    from renamed
)

select
    -- coalesce the date so the key is NULL-safe and identical on DuckDB and
    -- Snowflake (Snowflake's CONCAT_WS returns NULL if any arg is NULL).
    md5(concat_ws('|', season, coalesce(cast(match_date as varchar), ''), home_team, away_team)) as match_id,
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
    home_corners,
    away_corners,
    home_yellows,
    away_yellows,
    home_reds,
    away_reds,
    odds_home,
    odds_draw,
    odds_away
from deduped
-- keep one row per natural key, and drop rows whose date failed to parse (so
-- downstream grain and the not_null(match_date) test hold on both engines)
where _rn = 1
  and match_date is not null
