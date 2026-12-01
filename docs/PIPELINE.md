# Pipeline design notes

Deeper reference for the MLDS 430 final project. For setup and the big picture,
see the top-level [README](../README.md).

## Why a direct Python pull instead of Fivetran

The assignment allows either Fivetran **or** a direct API/Python pull.
football-data.co.uk publishes one stable CSV per season at a predictable URL
(`.../mmz4281/{code}/E0.csv`), so `extract/extract.py` iterates season codes
(`1516`, `1617`, …), skips any season that 404s (e.g. one not yet published),
keeps a consistent column subset, normalises the mixed `DD/MM/YY` / `DD/MM/YYYY`
dates to ISO, and writes a single `data/raw/matches.csv`. This keeps the whole
pipeline reproducible from code with no SaaS/GUI steps.

## Why DuckDB + Snowflake dual targets

Snowflake is the graded warehouse, but a credential-gated pipeline is hard to
develop, test, demo, or grade reproducibly. dbt's profile has two outputs that
run the **same models**:

- `dev` → a local DuckDB file. The loaders create UPPERCASE column identifiers to
  match Snowflake's native identifier folding, so the model SQL is portable.
- `prod` → Snowflake, with all secrets injected via `env_var()`.

## Transformation lineage

```
source raw.matches
      │
      ▼
stg_matches ............ clean match grain (rename, cast, dedup)
      │
      ├────────────▶ fct_matches ......... match grain + win/draw/loss probabilities
      │
      ▼
int_team_matches ....... team-match grain (home/away rows, odds→prob, points)
      │
      ▼
fct_team_match ......... team-match grain + cumulative points
      │
      ▼
fct_team_season ........ team-season totals (points vs expected, finishing)
```

### Odds → probability math

Bet365 decimal odds imply a probability of `1/odds`, but these sum to >1 (the
bookmaker's *overround*). We normalise:

```
p_home = (1/odds_home) / (1/odds_home + 1/odds_draw + 1/odds_away)
```

Expected points for a side = `3·p_win + 1·p_draw`. Summed over a season this is
the points total the odds "expected"; actual minus expected reveals over- and
under-performers. `tests/test_marts.py` asserts the three probabilities sum to 1.

## Verification evidence

- `python extract/extract.py` → 4,300 matches across 12 seasons.
- `dbt build --target dev` → **PASS=28** (5 models + 23 tests, 0 errors).
- `pytest -q` → **10 passed** (unit + mart invariants).

## Airflow setup (extra credit)

Mirrors the HW3/HW4 Airflow environment:

1. Mount this repo into the worker and set `PL_PROJECT_DIR` to its path.
2. Provide the `SNOWFLAKE_*` environment variables to the worker.
3. Ensure `dbt` is installed in the worker image and `profiles.yml` is reachable.
4. Drop `airflow/dags/premier_league_pipeline.py` into the DAGs folder.

Task graph: `extract >> load_snowflake >> dbt_build >> verify`, `@weekly`,
`catchup=False`, one retry after 5 minutes.

---

## Video script (≤ 3 minutes)

> Focus on explaining the pipeline, not storytelling.

1. **(0:00–0:30) What & why.** "An end-to-end EPL analytics pipeline. I pull 11
   seasons of match data, model it in Snowflake with dbt, and serve a Streamlit
   dashboard answering three questions: home advantage, beating the bookmakers,
   and finishing."
2. **(0:30–1:00) Extract + load.** Show `extract/extract.py` running — downloads
   season CSVs directly (replaces Fivetran), writes `data/raw/matches.csv`. Show
   `load_snowflake.py` creating `RAW.MATCHES`.
3. **(1:00–1:50) Transform.** Open the dbt project; walk the lineage
   `stg_matches → int_team_matches → fct_*`. Run `dbt build` and point at the
   green 5 models + 23 tests. Mention the odds→probability + expected-points logic.
4. **(1:50–2:45) Dashboard.** Launch Streamlit. Change the season filter. Call out
   the 2020‑21 home-advantage collapse, the expected-vs-actual scatter, and the
   finishing bar chart.
5. **(2:45–3:00) Wrap.** Mention the Airflow DAG orchestrating it weekly and the
   GitHub repo structure.
