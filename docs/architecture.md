# Architecture

## Data flow

```
data/generate_data.py  ->  data/raw/*.csv  ->  @BRONZE.RAW_STAGE
                                                    |
                                          BRONZE (raw STRING tables)       02_bronze.sql
                                                    |
                                          SILVER (typed, validated views)  03_silver.sql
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
| Services | `services/` | All Snowflake reads. Not connected: labeled demo data. Connected but the query failed: empty result labeled UNAVAILABLE, never demo numbers. |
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

## Financial metrics

- Revenue = successful (`payment_status = 'SUCCESS'`) `interest_paid + late_fee_paid`. Principal is never revenue.
- Collections = `amount_paid` of SUCCESS payments only, by receipt month. `amount_paid` on
  FAILED / REVERSED rows is the attempted amount and is never counted as received.
- Amount due is reported by due month. Gold reads Silver rows with `is_valid` only.

## Trust score

`trust_score = 100 * (0.25 freshness + 0.25 completeness + 0.20 validity + 0.20 reconciliation + 0.10 duplicates)`,
each the pass rate of that table's required checks (`AUDIT.EXPECTED_QUALITY_CHECKS`) in the
latest COMPLETED run. Defined in `07_trust_score.sql` and mirrored in `services/trust_service.py`.

- Any required check missing, duplicated or NOT_EVALUATED makes the table **Not evaluated**:
  score and band are NULL and the reasons are named. Missing checks are never scored as 0 or as a pass.
- Bands from the unrounded score: Green 95 to 100, Amber 80 to below 95, Red below 80.
- Critical failures (principal, collections, revenue reconciliation) are counted and named
  separately and are always shown, whatever the score, band or evaluation state.
- Freshness passes when the latest Bronze `_loaded_at` is at or after `AI.AI_CONFIG.snapshot_as_of`.
  If that key is missing, freshness is NOT_EVALUATED. The real load age is still shown.
- Reconciliation: Bronze to Silver row counts match exactly; Silver to Gold money matches per
  month (or department + month) within INR 1.00, so offsetting errors cannot hide in a total.

## Demo views

The Developer / Analyst / CFO selector only changes what the UI shows. It is
not authentication or authorization; Snowflake role privileges are the only
access control.
