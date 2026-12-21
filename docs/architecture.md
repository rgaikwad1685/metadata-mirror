# Architecture

## Data flow

```
data/generate_data.py  ->  data/raw/*.csv  ->  @BRONZE.RAW_STAGE
                                                    |
                                          BRONZE (raw STRING tables)       02_bronze.sql
                                                    |
                                          SILVER (typed, deduped views)    03_silver.sql
                                                    |
                                          GOLD (facts, dims, KPIs)         04_gold.sql

GOVERNANCE  field guide, lineage, privacy           05_metadata.sql
AI          model config, semantic definitions      05_metadata.sql
AUDIT       pipeline runs, quality results,         01, 06, 07, 08
            trust scores, cost views (ACCOUNT_USAGE)
```

## Application layers

| Layer | Folder | Rule |
| --- | --- | --- |
| UI | `app.py`, `pages/` | Streamlit only. No SQL in pages. |
| Services | `services/` | All Snowflake reads. Each function falls back to labeled demo data when not connected. |
| AI | `agents/` | One orchestrator, three capabilities. Agents call service functions only. |
| Helpers | `utils/` | Formatting, demo mode, demo views. |

## Connection

`services/snowflake_connection.get_session()` tries, in order:

1. `get_active_session()` when running in Streamlit in Snowflake.
2. `st.connection("snowflake")` locally, using `.env` values or `.streamlit/secrets.toml`.
3. `None`, so pages show labeled synthetic sample values instead of failing.

## AI assistant

```
question -> orchestrator.route() -> metadata | trust | cost agent
         -> agent.gather_context()   (approved read-only service functions)
         -> SNOWFLAKE.CORTEX.COMPLETE(model, prompt with question + results)
         -> answer + the data used
```

- The model never writes SQL. It only sees results from the approved queries in `services/`.
- Prompts live in `agents/prompts.py`; model name in `CORTEX_MODEL` (and `AI.AI_CONFIG`).
- Routing is keyword-based for v1 (`orchestrator.route`).

## Trust score

`trust_score = 100 * (0.30 completeness + 0.30 validity + 0.20 uniqueness + 0.20 freshness)`,
each the pass rate of that dimension's checks in the latest run. Defined in
`07_trust_score.sql` and mirrored in `services/trust_service.py`.

## Demo views

The Developer / Analyst / CFO selector only changes what the UI shows. It is
not authentication or authorization; Snowflake role privileges are the only
access control.
