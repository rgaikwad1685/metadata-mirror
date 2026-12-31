# Phase 4 Handover: Metadata, Lineage, Privacy and Cost Intelligence

- Date: 2026-12-31 (draft by Orchestrator, commit 458061e; re-verified and reworked by Builder, loop 1)
- Branch: `feature/w4-metadata-cost` (from main 61dc9d6), committed locally, not pushed
- Session: role `SYSADMIN_CHILD`, secondary roles NONE, warehouse `COMPUTE_WH_XS`. Builder session 795007146928542 opened with secondary roles ALL and no warehouse; the human approved `USE SECONDARY ROLES NONE` and `USE WAREHOUSE COMPUTE_WH_XS` before any other statement
- Snowflake writes in this phase: **none**. All live work was read-only. Deploying the changed `05` and `08` scripts is waiting for human approval (see "Deployment").
- Inputs: `docs/phase2_handover.md`. **`docs/phase3_handover.md` does not exist.** The Window 3 handover is `multiagent/work/w3-silver-gold-trust/handover.md`, and it was used instead.

## Files changed
| File | Change |
|---|---|
| `services/metadata_service.py` | Live column catalog (`INFORMATION_SCHEMA.COLUMNS`), `build_field_guide`, `get_object_dependencies` (`ACCOUNT_USAGE.OBJECT_DEPENDENCIES`), `PIPELINE_LINEAGE` + `verify_lineage`, policy references, object privileges, `build_privacy_sheet`; demo vs UNAVAILABLE fallbacks |
| `services/cost_service.py` | Attributed daily/monthly credits, metered and idle credits, expensive queries, `SHOW WAREHOUSES` settings, source availability/latency status, review-only recommendations |
| `snowflake/08_cost_analysis.sql` | Section 1: `V_QUERY_CREDITS_DAILY`, `V_EXPENSIVE_QUERIES` (attribution-based), `V_USAGE_FRESHNESS`. Section 2 (needs USAGE_VIEWER): `V_WAREHOUSE_CREDITS_DAILY` with idle credits, `V_CORTEX_CREDITS_DAILY` |
| `snowflake/05_metadata.sql` | 2 lineage edges found in recorded dependencies; 10 PII classification rows for SILVER.CUSTOMERS and BRONZE.RAW_CUSTOMERS (closes W3 F11 in the file) |
| `pages/2_Data_Explorer.py` | Field guide with description source, verified lineage graph per pipeline, privacy sheet with policy and grant columns, visible data labels |
| `pages/4_Cost_Intelligence.py` | Availability table, attributed vs metered credits kept separate, monthly view, idle section, recommendations, "not a bill" note |
| `agents/cost_agent.py` | Passes settings/usage/expensive queries to hints; drops user names and query text from AI context |
| `tests/test_metadata_cost.py` | 61 offline tests (lineage, field guide, privacy, cost rules, fallbacks, AppTests for pages 2 and 4) |

Builder rework of the draft (loop 1): cost windows and LIMITs are now clamped integers formatted into SQL (`_bounded`) instead of a negated bind (`-?`) and `LIMIT ?`; added tests for that, for non-integer input, for a connected query error on the Data Explorer page (AC7), and a scan of services, pages and the agent for warehouse or grant changes (AC6).

Ownership note: pages and `agents/` belong to Dev 3 (README). They were changed here at the human's request; a Dev 3 review is advised.

## 1. Metadata objects (live, read-only)
| Schema | Tables / views | Columns | Column comments | Field guide descriptions |
|---|---|---|---|---|
| BRONZE | 5 | 50 | 0 | 0 |
| SILVER | 5 | 71 | 0 | 3 |
| GOLD | 9 | 68 | 0 | 18 |
| AUDIT | 9 | 71 | 0 | 4 |
| GOVERNANCE | 3 | 17 | 0 | 0 |
| AI | 2 | 8 | 0 | 0 |

- Sources: `METADATA_MIRROR.INFORMATION_SCHEMA.TABLES / COLUMNS / VIEWS` (database, schema, table, column, data type, nullability, comment). All 25 FIELD_GUIDE rows match a real column (0 orphans).
- **Field guide coverage is 25 of 285 columns.** The page shows every other column as `NOT_DOCUMENTED`; no description is invented. No object has a column comment.
- Object dependencies: `ACCOUNT_USAGE.OBJECT_DEPENDENCIES` returned 49 rows for METADATA_MIRROR (20 Bronze/Silver/Gold edges, the rest AUDIT). `SNOWFLAKE.CORE.GET_LINEAGE` also works and adds stage -> Bronze edges.
- Access policies: `ACCOUNT_USAGE.POLICY_REFERENCES` returns **0** masking or row access policies in METADATA_MIRROR. `INFORMATION_SCHEMA.POLICY_REFERENCES` for GOLD.DIM_CUSTOMER also returned 0.

## 2. Lineage results
Requested names vs real objects: `GOLD.FACT_LOANS` is `GOLD.FACT_LOAN` and `GOLD.FACT_PAYMENTS` is `GOLD.FACT_PAYMENT`. **`GOLD.FACT_REVENUE` does not exist**; revenue is `GOLD.MONTHLY_REVENUE` (and `FINANCIAL_KPIS.TOTAL_REVENUE`). The code maps to the real objects and creates nothing new.

| Edge | Status | Evidence |
|---|---|---|
| customers.csv -> BRONZE.RAW_CUSTOMERS | LOAD_EDGE | COPY INTO in `02_bronze.sql`; GET_LINEAGE shows RAW_STAGE -> RAW_CUSTOMERS |
| BRONZE.RAW_CUSTOMERS -> SILVER.CUSTOMERS | VERIFIED | OBJECT_DEPENDENCIES, GET_LINEAGE |
| SILVER.CUSTOMERS -> GOLD.DIM_CUSTOMER | VERIFIED | OBJECT_DEPENDENCIES, GET_LINEAGE |
| loans.csv -> BRONZE.RAW_LOANS | LOAD_EDGE | COPY INTO; GET_LINEAGE stage edge |
| BRONZE.RAW_LOANS -> SILVER.LOANS | VERIFIED | OBJECT_DEPENDENCIES |
| SILVER.LOANS -> GOLD.FACT_LOAN | VERIFIED | OBJECT_DEPENDENCIES, GET_LINEAGE |
| payments.csv -> BRONZE.RAW_PAYMENTS | LOAD_EDGE | COPY INTO; GET_LINEAGE stage edge |
| BRONZE.RAW_PAYMENTS -> SILVER.PAYMENTS | VERIFIED | OBJECT_DEPENDENCIES |
| SILVER.PAYMENTS -> GOLD.FACT_PAYMENT | VERIFIED | OBJECT_DEPENDENCIES |
| GOLD.FACT_PAYMENT -> GOLD.MONTHLY_REVENUE | VERIFIED | OBJECT_DEPENDENCIES, GET_LINEAGE |

The recorded dependencies have extra edges that the old `LINEAGE_MAP` seed was missing: RAW_CUSTOMERS -> SILVER.LOANS and RAW_LOANS -> SILVER.PAYMENTS (lookups for the orphan rules). Both are now in `05_metadata.sql`, not yet deployed. Lineage is **object level only**. Column-level lineage is not claimed, because OBJECT_DEPENDENCIES has no column grain.

## 3. Privacy information
| Layer.Object | Sensitive columns | Classification (live) | Masking policy | Roles with direct read access |
|---|---|---|---|---|
| GOLD.DIM_CUSTOMER | FULL_NAME, EMAIL, PHONE, PAN_NUMBER, DATE_OF_BIRTH | PII (PRIVACY_CLASSIFICATION) | None applied | SYSADMIN_CHILD (OWNERSHIP) |
| SILVER.CUSTOMERS | same 5 | PII by name rule live; seed rows added in 05 (not deployed) | None applied | SYSADMIN_CHILD (OWNERSHIP) |
| BRONZE.RAW_CUSTOMERS | same 5 | PII by name rule live; seed rows added in 05 (not deployed) | None applied | SYSADMIN_CHILD (OWNERSHIP) |

- "CUSTOMER_NAME" in the request is `FULL_NAME` in this project.
- `ACCOUNT_USAGE.GRANTS_TO_ROLES`: the only grantee on any METADATA_MIRROR object is SYSADMIN_CHILD, as owner of 44 objects (1 database, 7 schemas, 14 tables, 19 views, stage, file format, procedure).
- **Not verified:** which users hold SYSADMIN_CHILD, and which roles inherit it through the role hierarchy (the brief's E04 recorded broad inheritance). The sheet does **not** claim any user can or cannot see these columns. Because no masking policy exists, any holder of SYSADMIN_CHILD, or of a role above it, sees raw PII.
- If the policy or grant lookup fails, the sheet shows "Unknown (lookup unavailable)". It never shows "None applied" in that case.

## 4. Cost query results (read-only, re-run by Builder 2026-12-31)
These numbers are **credits consumed, not billing.** Billing also depends on contract price, storage, data transfer and serverless usage. The 08 views are not deployed, so their bodies were run as read-only SELECTs.

| Source | Access | Latest row | Status |
|---|---|---|---|
| QUERY_HISTORY | Readable | 2026-12-31 03:31 -0800 (3 min lag; documented up to 45) | AVAILABLE |
| QUERY_ATTRIBUTION_HISTORY | Readable | 2026-12-30 23:47 -0800 (227 min lag; documented up to 480) | AVAILABLE |
| WAREHOUSE_METERING_HISTORY | **Not authorized** ("does not exist or not authorized ... primary role SYSADMIN_CHILD must have at least one privilege") | n/a | UNAVAILABLE |

- **Monthly attributed credits** (all warehouses): October 2026 53.49 (COMPUTE_WH_XS 14.36), November 2026 50.90 (11.21), December 2026 to date 18.08 (10.30).
- **Top warehouses** (30 days, attributed): COMPUTE_WH_XS 10.30, SIGMA_SVC_WH 4.92, STREAMLIT_XS 1.44, COMPUTE_WH 1.17, DBT_TEST 0.19.
- **Expensive queries** (7 days): top query 0.449 attributed credits (STREAMLIT_XS, X-Small, 1,630 s, 215,807 bytes spilled); three recurring COMPUTE_WH_XS queries at 16:00 daily use 0.22 to 0.25 credits and about 20 minutes each. User names and query text are not reproduced here.
- **Idle consumption: unavailable.** It needs `WAREHOUSE_METERING_HISTORY` (`credits_used_compute - credits_attributed_compute_queries`). Attributed credits exclude idle time by design, so no idle number is shown.
- **Warehouse settings** (`SHOW WAREHOUSES`, 47 visible): COMPUTE_WH_XS is X-Small with auto-suspend 60 s. Some account warehouses use 300 to 600 s. The app only reviews warehouses that had usage in the period.
- **Recommendations** (generated; nothing is changed): review auto-suspend above 300 s; review sizing of Medium-or-larger warehouses with under 1 attributed credit in 30 days; review idle share above 30% (once metering is granted); investigate queries that scan over 80% of 1,000+ partitions or spill to storage; investigate the recurring ~20-minute SYSTEM queries on COMPUTE_WH_XS before changing the warehouse.

## Validation
| Check | Result |
|---|---|
| pytest (DEMO_MODE=true) | `205 passed, 6 skipped` (96 Window 4 tests; skips are the opt-in live Snowpark tests) |
| Metadata SQL in services | Executed live: column catalog, field-guide join, dependency query, policy references, table privileges |
| Lineage | 10 pipeline edges = 7 object edges VERIFIED against OBJECT_DEPENDENCIES (`BY_NAME`, of 49 recorded) + 3 file edges LOAD_EDGE (re-run by Builder, loop 2) |
| Privacy | 15 sensitive columns across 3 objects; 0 masking policies; grants verified for SYSADMIN_CHILD only |
| Cost SQL in `08` section 1 | All three view bodies executed read-only as SELECTs: `V_QUERY_CREDITS_DAILY` (monthly totals in section 4), `V_EXPENSIVE_QUERIES`, `V_USAGE_FRESHNESS` |
| Cost SQL in `08` section 2 | Not executable: no WAREHOUSE_METERING_HISTORY access. Column `credits_attributed_compute_queries` checked against Snowflake docs only |
| Unavailable / delayed | Tests prove a failed query is shown as UNAVAILABLE (never demo or zero), and lag beyond documented latency is shown as DELAYED |

## Deployment (not done; needs human approval)
1. `05_metadata.sql`: MERGE adds 2 lineage edges, 10 privacy rows and 32 field guide rows for the 5 AUDIT cost views (idempotent).
2. `08_cost_analysis.sql` section 1 (3 views in AUDIT). Section 2 fails today with an authorization error. Skip it until an admin grants `SNOWFLAKE.USAGE_VIEWER` to SYSADMIN_CHILD, or to a dedicated cost role.
3. Until 08 section 1 is deployed, the connected Cost page shows UNAVAILABLE for every cost table. That is correct behavior, not a defect.

## Rollback (non-destructive)
No step uses DROP, TRUNCATE or CREATE OR REPLACE TABLE. Each step needs human approval. Baseline checked read-only on 2026-12-31: the new 05 seed rows below are **absent** live (LINEAGE_MAP 0, PRIVACY_CLASSIFICATION 0, FIELD_GUIDE for AUDIT `V_*` 0), and **no** `AUDIT.V_*` cost view exists, from either 61dc9d6 or this branch. So rollback only has to undo what T5 deploys.

1. **05 seed rows** (after T5). Delete only the Window 4 rows by key:
   ```sql
   DELETE FROM METADATA_MIRROR.GOVERNANCE.FIELD_GUIDE
   WHERE schema_name = 'AUDIT' AND table_name IN ('V_QUERY_CREDITS_DAILY','V_EXPENSIVE_QUERIES','V_USAGE_FRESHNESS',
                                                 'V_WAREHOUSE_CREDITS_DAILY','V_CORTEX_CREDITS_DAILY');   -- 32 rows
   DELETE FROM METADATA_MIRROR.GOVERNANCE.LINEAGE_MAP
   WHERE (source_object, target_object) IN (('BRONZE.RAW_CUSTOMERS','SILVER.LOANS'), ('BRONZE.RAW_LOANS','SILVER.PAYMENTS'));  -- 2 rows
   DELETE FROM METADATA_MIRROR.GOVERNANCE.PRIVACY_CLASSIFICATION
   WHERE (schema_name, table_name) IN (('SILVER','CUSTOMERS'), ('BRONZE','RAW_CUSTOMERS'))
     AND column_name IN ('FULL_NAME','EMAIL','PHONE','PAN_NUMBER','DATE_OF_BIRTH');                       -- 10 rows
   ```
   Rows seeded before Window 4 are untouched. The Data Explorer then falls back to NAME_RULE for SILVER/BRONZE PII and NOT_DOCUMENTED for the cost views.
2. **08 views** (after T5). Views are `CREATE OR REPLACE VIEW`, so the previous definitions can be restored from git: `git show 61dc9d6:snowflake/08_cost_analysis.sql > %TEMP%\08_prev.sql`, then run it as SYSADMIN_CHILD / COMPUTE_WH_XS. Caveats: 61dc9d6's `V_WAREHOUSE_CREDITS_DAILY` and `V_CORTEX_CREDITS_DAILY` also need metering access and will fail to create without USAGE_VIEWER; and 61dc9d6 has no `V_QUERY_CREDITS_DAILY` or `V_USAGE_FRESHNESS`, so restoring it leaves those two in place. Since none of these views existed before T5, the exact pre-T5 state also requires `DROP VIEW` of the Window 4 views, which this rollback does not do; that needs separate human approval (AGENTS.md forbids DROP for agents).
3. **Code.** On `feature/w4-metadata-cost`: `git revert --no-edit <loop 2 commit> e62de05 458061e` (newest first), or simply do not merge the branch. Nothing has been pushed.

## Unsupported features
- Idle warehouse consumption and metered warehouse credits (no WAREHOUSE_METERING_HISTORY access).
- Cortex / serverless credits (`METERING_DAILY_HISTORY` is not granted; not probed further).
- Column-level lineage (not available from the views used; not invented).
- "Who can see PII" at user level (role hierarchy and user grants not inspected; only direct object grants are verified).
- Masking: no policies exist. Creating them needs CREATE MASKING POLICY and was not attempted.
- Billing in currency.

## Remaining issues
1. Grant `USAGE_VIEWER` (admin action) to enable metered credits, idle time and section 2 of 08.
2. Deploy 05 and 08 section 1 (human approval).
3. Field guide covers 25 of 285 columns. Add descriptions, or `COMMENT ON COLUMN`, for the remaining Gold and Silver columns.
4. No masking policies on 15 PII columns; decide on a masking design and role (W3 D1 follow-up: MM_DEVELOPER / MM_READER).
5. Pages and agents not run against live Snowflake (Snowpark not in `.venv`); covered by demo and patched AppTests only.
6. The W3 `brief.md` uncommitted edit was stashed by the Orchestrator as "w3 brief.md uncommitted (preserved)". The Builder did not touch it; restore it with `git stash pop` on `docs/w3-release-notes` if still needed.
