# Phase 4 Handover: Metadata, Lineage, Privacy and Cost Intelligence

- Date: 2026-12-31
- Branch: `feature/w4-metadata-cost` (from main 61dc9d6), committed locally, not pushed
- Session: role `SYSADMIN_CHILD`, secondary roles NONE, warehouse `COMPUTE_WH_XS` (the session opened with secondary roles ALL and no warehouse; the human authorized `USE SECONDARY ROLES NONE` and `USE WAREHOUSE COMPUTE_WH_XS`)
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
| `tests/test_metadata_cost.py` | New: 53 offline tests (lineage, field guide, privacy, cost rules, fallbacks, 3 AppTests) |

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

## 4. Cost query results (read-only, 2026-12-31)
These numbers are **credits consumed, not billing.** Billing also depends on contract price, storage, data transfer and serverless usage.

| Source | Access | Latest row | Status |
|---|---|---|---|
| QUERY_HISTORY | Readable | 2026-12-31 02:42 -0800 (3 min lag) | AVAILABLE |
| QUERY_ATTRIBUTION_HISTORY | Readable | 2026-12-30 23:47 -0800 (178 min lag; documented up to 8 h) | AVAILABLE |
| WAREHOUSE_METERING_HISTORY | **Not authorized** ("does not exist or not authorized") | n/a | UNAVAILABLE |

- **Daily attributed credits** (all warehouses, last 14 days): 0.51 to 1.21 credits per day, roughly 2,400 to 2,950 attributed queries per day.
- **Monthly attributed credits** for the project warehouse COMPUTE_WH_XS: October 2026 14.36, November 2026 11.21. Account-wide in October, FIVETRAN_WH had the most (29.38).
- **Expensive queries** (7 days): 15,831 attributed queries, 4.57 attributed credits in total. The top query took 0.45 credits (about 27 min on an X-Small). Queries by the SYSTEM user on COMPUTE_WH_XS make up 7 of the top 10, at about 0.2 credits each and 19 to 22 min each. User names are not reproduced in this public repo.
- **Idle consumption: unavailable.** It needs `WAREHOUSE_METERING_HISTORY` (`credits_used_compute - credits_attributed_compute_queries`). Attributed credits exclude idle time by design, so no idle number is shown.
- **Warehouse settings** (`SHOW WAREHOUSES`, 47 visible): COMPUTE_WH_XS is X-Small with auto-suspend 60 s. Some account warehouses use 300 to 600 s. The app only reviews warehouses that had usage in the period.
- **Recommendations** (generated; nothing is changed): review auto-suspend above 300 s; review sizing of Medium-or-larger warehouses with under 1 attributed credit in 30 days; review idle share above 30% (once metering is granted); investigate queries that scan over 80% of 1,000+ partitions or spill to storage; investigate the recurring ~20-minute SYSTEM queries on COMPUTE_WH_XS before changing the warehouse.

## Validation
| Check | Result |
|---|---|
| pytest (DEMO_MODE=true) | `162 passed, 6 skipped` (109 before + 53 new; skips are the opt-in live Snowpark tests) |
| Metadata SQL in services | Executed live: column catalog, field-guide join, dependency query, policy references, table privileges |
| Lineage | 7 of 7 object edges VERIFIED against OBJECT_DEPENDENCIES; 3 file edges LOAD_EDGE |
| Privacy | 15 sensitive columns across 3 objects; 0 masking policies; grants verified for SYSADMIN_CHILD only |
| Cost SQL in `08` section 1 | View bodies executed read-only (`V_EXPENSIVE_QUERIES`, `V_USAGE_FRESHNESS`) or compiled (`V_QUERY_CREDITS_DAILY`) |
| Cost SQL in `08` section 2 | Not executable: no WAREHOUSE_METERING_HISTORY access. Column `credits_attributed_compute_queries` checked against Snowflake docs only |
| Unavailable / delayed | Tests prove a failed query is shown as UNAVAILABLE (never demo or zero), and lag beyond documented latency is shown as DELAYED |

## Deployment (not done; needs human approval)
1. `05_metadata.sql`: MERGE adds 2 lineage edges and 10 privacy rows (idempotent).
2. `08_cost_analysis.sql` section 1 (3 views in AUDIT). Section 2 fails today with an authorization error. Skip it until an admin grants `SNOWFLAKE.USAGE_VIEWER` to SYSADMIN_CHILD, or to a dedicated cost role.
3. Until 08 section 1 is deployed, the connected Cost page shows UNAVAILABLE for every cost table. That is correct behavior, not a defect.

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
6. The repo `git pull` has no upstream on feature branches; the W3 `brief.md` uncommitted edit was stashed as "w3 brief.md uncommitted (preserved)" to switch branches. Restore it with `git stash pop` on `docs/w3-release-notes`.
