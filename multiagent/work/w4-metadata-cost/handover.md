# Handover: w4-metadata-cost, loop 1

- From: Builder
- To: Reviewer (then Release)
- Date: 2026-12-31 17:30 (local, UTC+05:30)
- Brief version read: brief.md, Gate 1 APPROVED by Ranjeet 2026-12-31, AC1 to AC8
- Scorecard addressed: none (first loop)

## Summary
The Orchestrator's unreviewed draft commit 458061e was re-verified file by file against AC1 to AC8 and is now owned by the Builder. It was kept, with one rework (cost SQL used a negated bind and `LIMIT ?`; now clamped integers) and new tests for AC6 and AC7.
All live evidence below is read-only, from one session. Nothing was deployed: 05 and 08 stay undeployed until the human approves (T5), so the connected Cost page shows UNAVAILABLE for every cost table. That is correct behavior.
Offline suite: 170 passed, 6 skipped. Committed locally on `feature/w4-metadata-cost`; not pushed.

## Changes
Draft 458061e (kept after review) plus Builder loop 1 rework. Branch diff: `git diff main...feature/w4-metadata-cost`.

| File or object | Change | Why (AC or finding id) |
|---|---|---|
| services/metadata_service.py | draft kept: column catalog, `build_field_guide` (FIELD_GUIDE / COLUMN_COMMENT / NOT_DOCUMENTED), `get_object_dependencies`, `PIPELINE_LINEAGE` with real names, `verify_lineage`, policy references, table privileges, `build_privacy_sheet` (Unknown on failed lookup) | AC1, AC2, AC3, AC7 |
| services/cost_service.py | draft kept, **reworked**: `_bounded()` clamps windows and LIMITs to validated ints formatted into SQL; removes `DATEADD('day', -?, ...)` and `LIMIT ?` | AC4, AC5, AC6, AC7 |
| snowflake/08_cost_analysis.sql | draft kept: section 1 attribution views (`V_QUERY_CREDITS_DAILY`, `V_EXPENSIVE_QUERIES`, `V_USAGE_FRESHNESS`); section 2 metering/idle views isolated (need USAGE_VIEWER). Not deployed | AC4, AC5, AC6 |
| snowflake/05_metadata.sql | draft kept (seed rows only): 2 lineage edges, 10 PII rows for SILVER.CUSTOMERS and BRONZE.RAW_CUSTOMERS. Not deployed | AC2, AC3 |
| pages/2_Data_Explorer.py | draft kept after review: field guide with source, verified lineage graph, privacy sheet, visible data labels | AC1 to AC3, AC7 |
| pages/4_Cost_Intelligence.py | draft kept after review: availability table, attributed vs metered separate, Unavailable idle section, review-only hints | AC4 to AC7 |
| agents/cost_agent.py | draft kept after review: hints get settings, usage and expensive queries; user names and query text dropped from AI context | AC4, AC6 |
| tests/test_metadata_cost.py | draft kept; **Builder added** validated-LIMIT test (replaces bind test), non-integer rejection, no-negated-bind scan, AC6 scan of services/pages/agent (5 files), page 2 connected-error AppTest. 61 tests | AC6, AC7, AC8 |
| docs/phase4_handover.md | updated: Builder ownership, rework note, re-run live cost numbers, 170 passed | T3 |
| multiagent/work/w4-metadata-cost/handover.md, status.md | this handover; status lines | T3 |

## Evidence
All Snowflake evidence ran in ONE read-only session: `CURRENT_SESSION() = 795007146928542`. It opened as SYSADMIN_CHILD with secondary roles `ALL` and no warehouse; the Builder stopped and the human approved `USE SECONDARY ROLES NONE` and `USE WAREHOUSE COMPUTE_WH_XS`. Verified after: SYSADMIN_CHILD, `{"roles":"","value":""}`, COMPUTE_WH_XS. No CREATE, MERGE, deploy, grant or ALTER WAREHOUSE was run.

| AC or finding | How verified | Result |
|---|---|---|
| AC1 | `INFORMATION_SCHEMA.COLUMNS` LEFT JOIN `GOVERNANCE.FIELD_GUIDE`, by schema with ROLLUP; FIELD_GUIDE orphan check; `test_field_guide_marks_source_and_never_invents` | 285 columns in 33 objects; 0 missing data type or nullability; 0 column comments; FIELD_GUIDE 25 rows, 25 matched, 0 orphans. Per schema matched: GOLD 18, AUDIT 4, SILVER 3, others 0. Other 260 columns show NOT_DOCUMENTED. pytest PASS |
| AC2 | Service query on `ACCOUNT_USAGE.OBJECT_DEPENDENCIES` joined to the 9 expected object edges; `INFORMATION_SCHEMA.TABLES` name check; lineage tests | 9 of 9 VERIFIED (`BY_NAME`), 49 recorded dependencies total; 3 file edges are LOAD_EDGE by design. `FACT_LOANS`, `FACT_PAYMENTS`, `FACT_REVENUE` do not exist; `FACT_LOAN`, `FACT_PAYMENT`, `MONTHLY_REVENUE`, `DIM_CUSTOMER` do. No column-grain field in output. pytest PASS |
| AC3 | Service policy query on `ACCOUNT_USAGE.POLICY_REFERENCES`; classification join for 5 sensitive columns in BRONZE/SILVER/GOLD; `INFORMATION_SCHEMA.TABLE_PRIVILEGES` grouped; privacy tests | 0 policies; 15 sensitive columns (GOLD.DIM_CUSTOMER 5 from PRIVACY_CLASSIFICATION; SILVER.CUSTOMERS and BRONZE.RAW_CUSTOMERS 5 each by NAME_RULE until 05 is deployed); only grantee SYSADMIN_CHILD OWNERSHIP (BRONZE 5, SILVER 5, GOLD 9 objects). Failed lookup = "Unknown" (`test_failed_policy_lookup_is_unknown_not_none`, page 2 AppTest). pytest PASS |
| AC4 | 08 section 1 view bodies run as read-only SELECTs over `QUERY_ATTRIBUTION_HISTORY` and `QUERY_HISTORY`; `test_credits_are_not_presented_as_billing` | Monthly attributed credits: Oct 53.49, Nov 50.90, Dec to date 18.08 (COMPUTE_WH_XS 14.36 / 11.21 / 10.30). Top 5 (30 d): COMPUTE_WH_XS 10.30, SIGMA_SVC_WH 4.92, STREAMLIT_XS 1.44, COMPUTE_WH 1.17, DBT_TEST 0.19. Top query 7 d: 0.449 credits. Labeled "Credits consumed, not a bill". pytest PASS |
| AC5 | Probe `SELECT MAX(start_time) FROM SNOWFLAKE.ACCOUNT_USAGE.WAREHOUSE_METERING_HISTORY ...`; freshness body; `test_source_status_available_delayed_unavailable`, `test_connected_but_metering_denied_reports_unavailable`, cost page AppTest | Probe: "does not exist or not authorized. Your primary role SYSADMIN_CHILD must have at least one privilege granted". Not worked around. Freshness: QUERY_ATTRIBUTION_HISTORY 227 min (limit 480) AVAILABLE; QUERY_HISTORY 3 min (limit 45) AVAILABLE. Over-latency = DELAYED, error = UNAVAILABLE, never demo or zero. pytest PASS |
| AC6 | `test_cost_sql_never_changes_warehouses_or_grants` (08); `test_services_pages_and_agent_never_alter_warehouses_or_grants` (5 files); `test_hints_recommend_review_only` | No ALTER/CREATE WAREHOUSE, GRANT ... ON, REVOKE, ALTER USER/ROLE in 08, services, pages or agent; every hint starts with Review or Investigate. pytest PASS |
| AC7 | `test_cost_query_error_is_unavailable` (5 fns), `test_metadata_query_error_is_unavailable` (4 fns), `test_not_connected_cost_data_is_labeled_demo`, AppTests: both pages in demo mode, cost page and **Data Explorer page** with connected query errors | Not connected: DEMO label; connected error: empty frame labeled UNAVAILABLE, no DEMO label on either page; privacy sheet shows no "None applied" on failed lookups. pytest PASS |
| AC8 | `.venv\Scripts\python.exe -B -m pytest tests -q -p no:cacheprovider`, DEMO_MODE=true | 170 passed, 6 skipped (skips: W3 opt-in live Snowpark tests) |

Test run summary: `170 passed, 6 skipped in 5.60s`
Quality checks: not applicable (no Silver, Gold or AUDIT object changed; Window 4 is read-only)

## Findings addressed from the previous scorecard
| Finding id | Action taken | Evidence |
|---|---|---|
| None | First loop | n/a |

Draft re-verification (brief "Process deviation"): every file in 458061e was read and checked against AC1 to AC8 above. Kept: all 9 files. Reworked: `services/cost_service.py` (binds) and `tests/test_metadata_cost.py` (4 tests added, 1 replaced). Updated: `docs/phase4_handover.md`.

## Known issues and open questions
- **05 and 08 are not deployed** (brief: read-only; T5 human approval). Until 08 section 1 is deployed, the connected Cost page shows UNAVAILABLE for all cost tables; SILVER and BRONZE PII are classified by name rule, not PRIVACY_CLASSIFICATION, until 05 is deployed.
- **Metered and idle credits are UNAVAILABLE**: WAREHOUSE_METERING_HISTORY needs the USAGE_VIEWER database role (admin grant, T5). Not worked around.
- **08 section 2 and `V_CORTEX_CREDITS_DAILY` were never executed** (no access). Column `credits_attributed_compute_queries` checked against Snowflake docs only; `V_CORTEX_CREDITS_DAILY` service_type values are a TODO.
- **Privacy access is direct grants only.** Role hierarchy and users holding SYSADMIN_CHILD were not inspected; the sheet says so and makes no user-level claim. 0 masking policies on 15 PII columns.
- **Field guide covers 25 of 285 columns**; the rest are NOT_DOCUMENTED by design.
- **Services and pages not run against live Snowflake** (Snowpark not in `.venv`); covered by demo and patched AppTests. The live evidence used the services' SQL directly in the approved session.
- **Process:** the draft was written by the Orchestrator without a brief (recorded in brief.md). Pages and agent are Dev 3 owned; changed here in scope by human request.

## How to verify (for the reviewer)
1. Read first, in this folder: `brief.md` (Gate 1, AC1 to AC8, constraints) and `status.md`. Then `multiagent/AGENTS.md` and `multiagent/templates/rubric.md`. Score against the brief.
2. `git switch feature/w4-metadata-cost`; `git log --oneline main..HEAD` (draft 458061e plus the Builder commit); `git diff main...feature/w4-metadata-cost --stat`.
3. Set `DEMO_MODE=true`; run `.venv\Scripts\python.exe -B -m pytest tests -q -p no:cacheprovider`. Expect 170 passed, 6 skipped; `tests/test_metadata_cost.py` alone 61 passed.
4. One session as SYSADMIN_CHILD, secondary roles NONE, COMPUTE_WH_XS (ask the human before the two USE statements if it opens otherwise). AC1: `SELECT COUNT(*), COUNT_IF(NULLIF(TRIM(comment),'') IS NOT NULL) FROM METADATA_MIRROR.INFORMATION_SCHEMA.COLUMNS WHERE table_schema IN ('BRONZE','SILVER','GOLD','GOVERNANCE','AI','AUDIT');` expect 285, 0.
5. AC2: run the `get_object_dependencies` SQL from `services/metadata_service.py` and confirm the 9 edges in the AC2 row are present.
6. AC3: `SELECT COUNT(*) FROM SNOWFLAKE.ACCOUNT_USAGE.POLICY_REFERENCES WHERE ref_database_name = 'METADATA_MIRROR';` expect 0; `TABLE_PRIVILEGES` for BRONZE/SILVER/GOLD expect only SYSADMIN_CHILD OWNERSHIP.
7. AC4: run the `V_QUERY_CREDITS_DAILY` body from `snowflake/08_cost_analysis.sql` as a SELECT; monthly totals should be close to the AC4 row (numbers move as new queries run).
8. AC5: one probe of `WAREHOUSE_METERING_HISTORY`; expect "not authorized". Do not work around it.

## Do not touch
- Bronze, Silver, Gold and AUDIT objects; W3 files; `scorecard.md` and the rubric.
- Do not deploy `05_metadata.sql` or `08_cost_analysis.sql` (T5, human approval).
- Do not grant USAGE_VIEWER or change warehouses (admin and human only).
