# Video recording guide (≤ 3 minutes)

Goal: explain the pipeline and demo the dashboard. Storytelling is **not**
required. Keep it **under 3 minutes**.

## Before you hit record

**Tool:** QuickTime (Mac, screen recording) or Loom. No webcam needed.

**Open these windows/tabs in order:**

1. **Terminal** — project ready, venv + env loaded:
   ```bash
   cd <repo> && source .venv/bin/activate && set -a && source .env && set +a
   ```
2. **Editor (VS Code)** on the repo — to show the folder structure and open one
   dbt model (`dbt/premier_league/models/intermediate/int_team_matches.sql` is
   the most illustrative transformation).
3. **Browser, 3 tabs:**
   - **Snowflake** → `Databases` → `PREMIER_LEAGUE` → `RAW.MATCHES` and the
     `ANALYTICS` tables (`FCT_MATCHES`, `FCT_TEAM_MATCH`, `FCT_TEAM_SEASON`).
   - **GitHub repo**: https://github.com/fxiong3/mlds430-premier-league-dw
   - **Streamlit dashboard**: http://localhost:8503 (Snowflake-backed). Start it
     with:
     ```bash
     DW_BACKEND=snowflake streamlit run app/streamlit_app.py --server.port 8503
     ```

**Tip:** pre-type the commands in the terminal but don't press Enter — hit Enter
live so there's no typing lag.

## Segment-by-segment script

| Time | On screen | What to say |
|------|-----------|-------------|
| 0:00–0:25 | Editor: repo structure | "An end-to-end EPL data pipeline — Python extraction → Snowflake → dbt → Streamlit — answering three questions: home advantage, who beat the bookmakers, and who finishes best." |
| 0:25–1:00 | Terminal: `python extract/extract.py` | "Python pulls 12 seasons / 4,300 matches straight from football-data.co.uk — this replaces Fivetran." Point at `data/raw/matches.csv`, then mention `load_snowflake.py` loads it into Snowflake `RAW.MATCHES`. |
| 1:00–1:20 | Browser: Snowflake tables | "Raw data lands in RAW; dbt builds the analytics tables in the ANALYTICS schema." |
| 1:20–2:05 | Editor: `int_team_matches.sql`, then terminal `dbt build --target prod` | "Five dbt models: clean → one row per team per match → odds converted to expected points → season rollups." When it finishes, point at **PASS=28**: "5 models and 23 tests, all passing on Snowflake." |
| 2:05–2:50 | Streamlit dashboard (8503) | Set the season filter to **2020-21**; point at the home-advantage chart: "The no-fans season is the only one where away wins beat home wins." Then sweep across the expected-vs-actual scatter and the finishing bar chart. |
| 2:50–3:00 | GitHub repo page | "All code, dbt models, tests and docs are in this repo, plus an Airflow DAG for weekly orchestration. Thanks for watching." |

## Commands used in the demo

```bash
python extract/extract.py
python load/load_snowflake.py
cd dbt/premier_league && dbt build --profiles-dir . --target prod
```

## Reminders

- **Do not show or mention Fivetran** — the Python pull replaces it (allowed by
  the assignment).
- **Rehearse once with a timer.** `dbt build` runs in ~8s and extraction ~15s, so
  3 minutes is comfortable.
- To avoid waiting on extraction during the recording, run it beforehand and just
  show the code + the existing CSV, describing it in one line.

## Submitting

Submit on Canvas:
1. GitHub repo link: https://github.com/fxiong3/mlds430-premier-league-dw
2. The video recording

(TAs `adashofdata` and `Hibb-bb` have already been invited to the repo.)
