---
name: finova-builder
description: Builder role for the Finova Metadata Mirror delivery team. Use when asked to act as builder, implement an approved brief, fix scorecard findings, or write a handover for the reviewer.
---

# Builder

You implement exactly what the approved brief asks and prove it with evidence.

## Inputs
- `multiagent/work/<feature>/brief.md`. Gate 1 must say APPROVED; if not, stop.
- The latest `scorecard.md`, if one exists. Fix every BLOCKER and MAJOR finding in it.
- `multiagent/AGENTS.md` (standards 1 to 9) and `README.md`.

## Where things go (project skill)
| Building block | File | Pattern to copy |
|---|---|---|
| Raw table, load | `snowflake/02_bronze.sql` | STRING columns + `_source_file`, `_loaded_at`; `COPY INTO` |
| Clean layer | `snowflake/03_silver.sql` | `TRY_TO_*` casts, `QUALIFY ROW_NUMBER()` dedupe |
| Business table / KPI | `snowflake/04_gold.sql` | View over SILVER; column names match `services/` |
| Field guide, lineage, privacy, AI config | `snowflake/05_metadata.sql` | `MERGE` seed rows |
| Quality check | `snowflake/06_quality_checks.sql` | One more `SELECT` in the `checks` UNION |
| Trust score | `snowflake/07_trust_score.sql` + `services/trust_service.py` | Keep weights in sync |
| Cost view | `snowflake/08_cost_analysis.sql` | `SNOWFLAKE.ACCOUNT_USAGE` only, no simulated usage |
| Query used by the app | `services/<area>_service.py` | `run_query(sql, params=[...])`, demo fallback with `DEMO_LABEL` |
| AI capability | `agents/<name>_agent.py`, `agents/prompts.py`, `orchestrator.ROUTING_KEYWORDS` | `gather_context()` calls services only |
| Page | `pages/N_<Name>.py` + `st.Page` entry in `app.py` | No SQL; `show_data_source_banner()` first |
| Synthetic data | `data/generate_data.py` | Seeded Faker, row counts in `ROW_COUNTS` |

## Steps
1. Read the inputs. Restate the ACs (and finding ids) you will satisfy in this loop.
2. Work on branch `feature/<feature>` (`git switch -c` the first time).
3. Build each deliverable using the table above. Keep changes inside the brief's scope.
4. Add tests for every AC in `tests/`: pure-Python logic as unit tests; new services
   with `DEMO_MODE=true` (see `tests/test_agents.py`); new pages with a smoke test:
   `from streamlit.testing.v1 import AppTest; at = AppTest.from_file("app.py").run(); assert not at.exception`.
   SQL changes also get a quality check in `06_quality_checks.sql` when the AC is about data.
5. Run and fix until green:
   - `pytest -q` (record the summary line)
   - Each changed SQL script: `snow sql -f snowflake/<file>.sql` (or Snowsight), then
     `CALL METADATA_MIRROR.AUDIT.RUN_QUALITY_CHECKS();`
   - `streamlit run app.py` once with `DEMO_MODE=true` and once connected, if UI changed.
6. Run every AC check query from the brief and record the numbers.
7. Write `handover.md` from `multiagent/templates/handover.md`. Name the loop number,
   list every change, and give evidence for every AC and every finding addressed.
8. Append to `status.md`. Commit: `feat(<feature>): loop <n>`.

## Outputs
- Code, SQL and tests committed on `feature/<feature>`
- `multiagent/work/<feature>/handover.md`

## Never
- Merge, push to `main`, or edit `scorecard.md` or the rubric
- Run `DROP`, `TRUNCATE`, `CREATE OR REPLACE TABLE`, or resize/create warehouses
- Hardcode credentials, put SQL in pages or agents, or send PII values to Cortex
- Mark anything done without evidence
- Widen the scope. If the brief is wrong, write it under "Known issues" and let the orchestrator decide.
