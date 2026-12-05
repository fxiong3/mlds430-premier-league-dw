# ⚽ Premier League Data Warehouse — MLDS 430 Final Project

**Feng Xiong** · End-to-end data pipeline: *extract → load → transform → visualize*

**Demo video:** _link to be added_

A portfolio-grade analytics pipeline over **12 seasons of English Premier League
matches** (2015‑16 to the current season — 11 complete plus the current one in progress). It pulls match-level data directly from
a public source with Python, lands it in **Snowflake**, transforms it with **dbt**
(5 models + 23 tests), and serves an interactive **Streamlit** dashboard. An
optional **Airflow** DAG orchestrates the whole thing weekly.

---

## The questions this answers

1. **How big is home advantage, and did it change?** The 2020‑21 "behind closed
   doors" COVID season is the clear outlier — the only season in the dataset where
   away wins (40.3%) outnumber home wins (37.9%).
2. **Which teams beat the bookmakers?** Converting Bet365 odds to implied
   probabilities gives each team an *expected points* total; e.g. Nott'm Forest
   outperformed its 2024‑25 odds by **+16 points**.
3. **Which teams are the most clinical finishers?** Measured as goals per shot on
   target.

---

## Architecture

```
football-data.co.uk            Python                 Snowflake                dbt                     Streamlit
  (season CSVs, E0)   ──▶  extract/extract.py  ──▶   RAW.MATCHES   ──▶   staging → intermediate → marts  ──▶  dashboard
                          (direct API pull,          (load/              stg_matches                        4 KPIs
                           replaces Fivetran)         load_snowflake.py)   int_team_matches                 3 charts
                                                                          fct_matches                       season filter
                                                                          fct_team_match                    season table
                                                                          fct_team_season
                                                            ▲
                                                            │  Airflow DAG (extra credit) orchestrates
                                                            │  extract ▸ load ▸ dbt build ▸ verify  weekly
```

**Two interchangeable warehouse targets** so the project runs with or without a
live Snowflake account:

| Target | Engine | Used for |
|--------|--------|----------|
| `dev`  | local **DuckDB** file | development, CI, tests, demo/video |
| `prod` | **Snowflake**         | the graded cloud warehouse |

The dbt models and the Streamlit app are identical across both.

---

## Repository layout

```
.
├── extract/
│   └── extract.py              # pull EPL season CSVs → data/raw/matches.csv
├── load/
│   ├── load_snowflake.py       # raw CSV → Snowflake RAW.MATCHES (prod)
│   └── load_duckdb.py          # raw CSV → data/dev.duckdb main.matches (dev)
├── dbt/premier_league/
│   ├── dbt_project.yml
│   ├── profiles.yml            # dev=duckdb, prod=snowflake (secrets via env)
│   └── models/
│       ├── staging/            # stg_matches (+ source + tests)
│       ├── intermediate/       # int_team_matches
│       └── marts/              # fct_matches, fct_team_match, fct_team_season
├── app/
│   ├── streamlit_app.py        # dashboard layout
│   ├── data.py                 # warehouse access (duckdb/snowflake)
│   └── charts.py               # plotly chart builders
├── airflow/dags/
│   └── premier_league_pipeline.py   # extra-credit orchestration
├── tests/
│   ├── test_extract.py         # unit tests (network stubbed)
│   └── test_marts.py           # analytical invariants on built marts
├── requirements.txt
├── .env.example                # Snowflake credentials template
└── docs/PIPELINE.md            # deeper design notes + video script
```

---

## Quickstart — local demo (no Snowflake needed)

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 1. Extract (downloads real data from football-data.co.uk)
python extract/extract.py

# 2. Load into the local DuckDB warehouse
python load/load_duckdb.py

# 3. Transform + test with dbt
cd dbt/premier_league
dbt build --profiles-dir . --target dev
cd ../..

# 4. Launch the dashboard
streamlit run app/streamlit_app.py
```

The dashboard defaults to `DW_BACKEND=duckdb`, so it reads the local warehouse
immediately.

## Running against Snowflake (prod)

```bash
cp .env.example .env         # fill in your Snowflake account details
set -a && source .env && set +a

python extract/extract.py
python load/load_snowflake.py              # creates RAW.MATCHES

cd dbt/premier_league
dbt build --profiles-dir . --target prod   # builds ANALYTICS.* models
cd ../..

DW_BACKEND=snowflake streamlit run app/streamlit_app.py
```

---

## dbt models

| Model | Layer | Grain | What it does |
|-------|-------|-------|--------------|
| `stg_matches`      | staging      | match      | rename football-data columns, cast types, fix dates, drop invalid rows, de-duplicate |
| `int_team_matches` | intermediate | team-match | reshape each match into home + away rows; convert odds → implied probabilities; actual vs expected points |
| `fct_matches`      | mart         | match      | win/draw/loss probabilities and both teams' expected vs actual points |
| `fct_team_match`   | mart         | team-match | running cumulative actual & expected points across the season |
| `fct_team_season`  | mart         | team-season| season totals: points, points-vs-expected, goals per shot on target |

**23 dbt tests**: `unique` / `not_null` on every surrogate key, `accepted_values`
on `result` (H/D/A), `venue` (home/away), `outcome` (W/D/L) and `points` (0/1/3).

*Expected points* = `3 · P(win) + 1 · P(draw)`, where probabilities come from
Bet365 decimal odds normalised to remove the bookmaker's overround.

---

## Dashboard

`streamlit run app/streamlit_app.py` → four KPI tiles, a season filter, and three
interactive Plotly charts:

1. **Home advantage over time** — home/draw/away share per season (2020‑21 called out).
2. **Who beat the bookmakers** — expected vs actual points scatter with a parity line.
3. **Finishing efficiency** — goals per shot on target by team.

Plus an expandable full season table.

---

## Testing

```bash
pytest -q                               # 10 unit + integration tests
cd dbt/premier_league && dbt test --profiles-dir . --target dev   # 23 dbt tests
```

---

## Extra credit — Airflow

`airflow/dags/premier_league_pipeline.py` runs `extract ▸ load_snowflake ▸
dbt build ▸ verify` on a `@weekly` schedule (`catchup=False`). Point
`PL_PROJECT_DIR` at the mounted repo and provide the same `SNOWFLAKE_*`
environment variables. See [docs/PIPELINE.md](docs/PIPELINE.md) for setup.

---

## Data source

Match results, shots, cards and betting odds: **football-data.co.uk** (free
historical CSVs, `E0` = Premier League). The direct Python download replaces the
Fivetran step (explicitly allowed by the assignment: *"connect directly to an API
via Python"*).
