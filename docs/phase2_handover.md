# Phase 2 Handover: Snowflake Setup and Bronze Load

- Date: 2026-12-21
- Scope: `01_setup.sql`, `02_bronze.sql`, load and validate Bronze
- Not in scope: Silver, Gold, governance seed, quality checks, cost views (scripts 03 to 08 not run), GitHub push

## Connection used (no secrets)
| Setting | Value |
|---|---|
| Account | Team's shared Snowflake account (identifier kept out of this public repo), region AWS_US_EAST_2 |
| User | The developer's own Snowflake user |
| Authentication | Cortex Code's active Snowflake connection (existing login, nothing stored in the project) |
| Role | `SYSADMIN_CHILD` (has `CREATE DATABASE` on the account) |
| Warehouse | `COMPUTE_WH_XS`, existing X-Small (no warehouse created) |
| Database | `METADATA_MIRROR` (owner `SYSADMIN_CHILD`) |

### What the Streamlit app still needs to connect
The app reads `.env`, which does not exist yet. Copy `.env.example` to `.env` and set:
`SNOWFLAKE_ACCOUNT=<org-account identifier>`, `SNOWFLAKE_USER=<your user>`,
`SNOWFLAKE_AUTHENTICATOR=externalbrowser` (SSO, no password stored),
`SNOWFLAKE_ROLE=SYSADMIN_CHILD`, `SNOWFLAKE_WAREHOUSE=COMPUTE_WH_XS`,
`SNOWFLAKE_DATABASE=METADATA_MIRROR`, `SNOWFLAKE_SCHEMA=GOLD`.
The app also needs Snowpark (Phase 1 blocker B1, still open). Nothing in this
phase used the app's connection code.

## Snowflake objects created
| Object | Type |
|---|---|
| `METADATA_MIRROR` | Database |
| `BRONZE`, `SILVER`, `GOLD`, `GOVERNANCE`, `AI`, `AUDIT` | Schemas (SILVER, GOLD, GOVERNANCE, AI are empty) |
| `BRONZE.CSV_FORMAT` | File format (CSV, header skipped, quoted fields, empty = NULL) |
| `BRONZE.RAW_STAGE` | Internal stage, holds the 5 gzipped CSVs |
| `BRONZE.RAW_CUSTOMERS`, `RAW_LOANS`, `RAW_PAYMENTS`, `RAW_EXPENSES`, `RAW_BUDGETS` | Tables, all business columns STRING + `_SOURCE_FILE`, `_LOADED_AT` |
| `AUDIT.PIPELINE_RUNS` | Table, 1 row logged for this load |

## SQL executed
1. `snowflake/01_setup.sql` as written (all `IF NOT EXISTS`; no DROP, no warehouse).
2. `snowflake/02_bronze.sql` table DDL and the five `COPY INTO` statements, one per table.
3. Files uploaded with `PUT 'file://.../data/raw/<name>.csv' @METADATA_MIRROR.BRONZE.RAW_STAGE AUTO_COMPRESS=TRUE OVERWRITE=TRUE`.
4. The script's final generic `INSERT` into `PIPELINE_RUNS` was replaced by one with the real row counts.
5. Read-only validation queries (below).

## Bronze record counts
| Table | Rows loaded | Expected | Errors | Result |
|---|---|---|---|---|
| RAW_CUSTOMERS | 1,000 | 1,000 | 0 | PASS |
| RAW_LOANS | 2,000 | 2,000 | 0 | PASS |
| RAW_PAYMENTS | 10,000 | 10,000 | 0 | PASS |
| RAW_EXPENSES | 500 | 500 | 0 | PASS |
| RAW_BUDGETS | 120 | 120 | 0 | PASS |

Source: `COUNT(*)` on each table, matched by `COPY_HISTORY` (status Loaded, error_count 0).

## Validation results
| Check | Result |
|---|---|
| Table structures | 13 / 10 / 9 / 8 / 6 columns; column order matches the CSV headers |
| Data types | Business columns TEXT by design; `_LOADED_AT` TIMESTAMP_LTZ |
| Null keys | 0 in every table |
| Duplicate ids | 0 in every table |
| Foreign keys | 0 loans without a customer; 0 payments without a loan |
| Cast check (no shifted columns) | 0 values fail `TRY_TO_NUMBER` / `TRY_TO_DATE` |
| Reconciliation with CSV | Principal 6,271,809,840.00; paid 1,214,338,277.63; expenses 124,166,316.31; budgets 179,538,294.64: identical in Snowflake and pandas |
| Load errors | None |
| Rerun safety | Second `COPY` of payments returned `LOAD_SKIPPED: File was loaded before`; count stayed 10,000 |

**No deliberately invalid records exist** (see Phase 1 remaining issue R1), so
there were none to preserve. Bronze keeps every value as STRING, so if bad
rows are added later they will still load and Silver can flag them.

## Errors and fixes
| Issue | Fix |
|---|---|
| Scripts named Bronze tables `CUSTOMERS`, ... but the target is `RAW_CUSTOMERS`, ... | Renamed in `02_bronze.sql` and every reference: `03_silver.sql`, `05_metadata.sql` (lineage seed), `06_quality_checks.sql`, `services/metadata_service.py`, `services/trust_service.py` (demo labels) |
| The freshness check in `06_quality_checks.sql` built Silver names from Bronze names, which would give `SILVER.RAW_CUSTOMERS` | Now strips the `RAW_` prefix |
| `02_bronze.sql` logs SUCCEEDED unconditionally | Not changed in the script; logged real counts manually. Make the log conditional in a later phase. |

## Rerun notes
- `PUT ... OVERWRITE=TRUE` then `COPY` is safe: COPY load metadata (kept 64 days) skips files already loaded with the same content.
- If the CSVs are regenerated with different content, COPY will load them as new files and **append** rows. To reload, the stage files and the table rows must be replaced deliberately; do not do that without a decision.

## Files changed
| File | Change |
|---|---|
| `snowflake/02_bronze.sql` | Tables and COPY targets renamed to `RAW_*` |
| `snowflake/03_silver.sql` | Reads from `BRONZE.RAW_*` |
| `snowflake/05_metadata.sql` | Lineage seed uses `BRONZE.RAW_*` |
| `snowflake/06_quality_checks.sql` | Reads `BRONZE.RAW_*`; freshness name mapping fixed |
| `services/metadata_service.py`, `services/trust_service.py` | Demo labels use `RAW_*` |
| `docs/phase2_handover.md` | New |

Local only, not committed or pushed.

## Next steps
1. Phase 3: run `03_silver.sql`, then `04_gold.sql` and validate against these Bronze totals.
2. Decide Phase 1 R1 (add deliberate bad rows) before quality checks, so the Data Trust page has failures to show.
3. Resolve Phase 1 B1 (Python 3.12/3.13 for Snowpark) and create `.env` so the app can connect.
4. Commit Phase 1 and 2 changes on a branch.
