# Handover: w4-metadata-cost, loop 2

- From: Builder
- To: Reviewer (then Release)
- Date: 2026-12-31 18:30 (local, UTC+05:30)
- Brief version read: brief.md, Gate 1 APPROVED 2026-12-31, AC1 to AC8, "Human decisions recorded" D1 to D6
- Scorecard addressed: scorecard.md loop 1 (Gate 2 PASS 8/10, findings F1 to F6)

## Summary
Loop 2 fixes the three MAJOR findings (F1 lineage evidence count, F2 field guide for the 08 cost views, F3 rollback) and MINOR F5 and F6; F4 is accepted in writing (D4). Only the allowed files changed: `snowflake/05_metadata.sql` (seed rows only), `tests/test_metadata_cost.py`, `docs/phase4_handover.md` and this folder's handover and status.
No code, page, service or SQL view changed in loop 2, so the loop 1 AC1 and AC3 to AC8 evidence still holds; AC2 was re-run. Nothing was deployed and no Snowflake write was made.
Offline suite: 205 passed, 6 skipped. Committed locally on `feature/w4-metadata-cost`, including the previously untracked brief.md and scorecard.md (D6); not pushed.

## Changes
Loop 2 only. Loop 1 (458061e draft + e62de05 Builder) is unchanged; see `git diff main...feature/w4-metadata-cost`.

| File or object | Change | Why (AC or finding id) |
|---|---|---|
| snowflake/05_metadata.sql | 32 FIELD_GUIDE MERGE seed rows for every column of AUDIT.V_QUERY_CREDITS_DAILY (5), V_EXPENSIVE_QUERIES (14), V_USAGE_FRESHNESS (3), V_WAREHOUSE_CREDITS_DAILY (7), V_CORTEX_CREDITS_DAILY (3); descriptions from 08, credit columns say consumed / not billing. Not deployed | F2 (D2), AC1 |
| tests/test_metadata_cost.py | 35 tests added: 08 view-column parser (from the SQL itself), one seed-row test per 08 view column (32), parser sanity test, credits-not-billing wording test, 10 = 7 + 3 edge-count test | F1, F2, AC1, AC2, AC8 |
| docs/phase4_handover.md | AC2 wording 10 = 7 VERIFIED + 3 LOAD_EDGE; V_QUERY_CREDITS_DAILY executed (not just compiled); deployment counts incl. 32 field guide rows; new Rollback section; pytest 205 / 6 | F1, F3, F5 |
| multiagent/work/w4-metadata-cost/handover.md | rewritten for loop 2 with Rollback section and findings table | F1, F3, F5 |
| multiagent/work/w4-metadata-cost/status.md | loop 2 lines appended | process |
| multiagent/work/w4-metadata-cost/brief.md, scorecard.md | committed as-is (previously untracked); scorecard.md not edited | F6 (D6) |

## Evidence
Read-only session: `CURRENT_SESSION() = 795007146928542`, SYSADMIN_CHILD, secondary roles `{"roles":"","value":""}`, COMPUTE_WH_XS (already correct at start of loop 2; no USE statement needed). Only SELECTs were run.

| AC or finding | How verified | Result |
|---|---|---|
| AC2 / F1 | `metadata_service.pipeline_edges()` offline; OBJECT_DEPENDENCIES (service filter) LEFT JOIN the 7 object edges of `PIPELINE_LINEAGE`; `test_pipeline_has_seven_object_edges_and_three_load_edges` | Code defines **10 edges = 7 object edges + 3 file edges**. Live: **7 of 7 VERIFIED** (`BY_NAME`), 49 recorded dependencies total; the 3 csv -> Bronze edges are LOAD_EDGE by design. Loop 1's "9 of 9" wrongly counted the 2 lookup edges (RAW_CUSTOMERS -> SILVER.LOANS, RAW_LOANS -> SILVER.PAYMENTS), which are recorded and seeded in 05 but are not in `PIPELINE_LINEAGE` |
| AC1 / F2 | `test_08_views_are_parsed`; `test_every_08_view_column_has_field_guide_seed` (parametrized over every column parsed from `08_cost_analysis.sql`); `test_cost_view_field_guide_credits_are_consumption_not_billing` | 5 views, 32 columns parsed; 32 of 32 have a FIELD_GUIDE seed row; every credit description says consumed / not billing. pytest PASS. Live FIELD_GUIDE rows for AUDIT `V_*` today: 0 (not deployed) |
| F3 | Rollback section below; live baseline SELECTs | New 05 rows absent live: LINEAGE_MAP 0, PRIVACY_CLASSIFICATION (SILVER.CUSTOMERS, BRONZE.RAW_CUSTOMERS) 0, FIELD_GUIDE AUDIT `V_*` 0. No `AUDIT.V_*` view exists (INFORMATION_SCHEMA.TABLES: 0 rows) |
| F5 | `docs/phase4_handover.md` Validation row | Now states all three section 1 bodies, incl. V_QUERY_CREDITS_DAILY, were executed (loop 1 handover AC4 row; scorecard confirmed it runs) |
| AC1, AC3 to AC7 | Unchanged since loop 1 (no service, page, agent or 08 change in loop 2) | See loop 1 evidence: AC1 285 columns / 0 comments / 25 of 25 matched; AC3 0 policies, 15 PII, SYSADMIN_CHILD OWNERSHIP only; AC4 Oct 53.49, Nov 50.90 attributed credits; AC5 metering not authorized; AC6/AC7 tests PASS |
| AC8 | `.venv\Scripts\python.exe -B -m pytest tests -q -p no:cacheprovider`, DEMO_MODE=true | 205 passed, 6 skipped (`tests/test_metadata_cost.py` 96 passed) |

Test run summary: `205 passed, 6 skipped in 8.85s`
Quality checks: not applicable (no Silver, Gold or AUDIT object changed; read-only feature)

## Findings addressed from the previous scorecard
| Finding id | Action taken | Evidence |
|---|---|---|
| F1 (MAJOR, D1) | AC2 evidence corrected to 10 edges = 7 object edges VERIFIED + 3 LOAD_EDGE, in this handover and docs/phase4_handover.md; added an edge-count test | Live re-run: 7 of 7 VERIFIED of 49 recorded; `pipeline_edges()` 10 with 3 csv; test PASS |
| F2 (MAJOR, D2) | 32 FIELD_GUIDE MERGE seed rows in 05 for all 5 AUDIT cost views; test parses 08 and requires a seed row per column. File only, not deployed | 32 of 32 parametrized tests PASS |
| F3 (MAJOR, D3) | Non-destructive Rollback section in this handover and docs/phase4_handover.md: DELETE of the new 05 seed rows by key, restore of 61dc9d6 08 definitions via `git show`, `git revert` of the loop commits | Rollback section; live baseline shows the rows and views to be rolled back do not exist yet |
| F4 (MINOR, D4) | Accepted in writing by the human for this feature; no change | brief.md D4 |
| F5 (MINOR, D5) | docs/phase4_handover.md now agrees that V_QUERY_CREDITS_DAILY was executed | Validation row in docs/phase4_handover.md |
| F6 (MINOR, D6) | brief.md and scorecard.md included in the loop 2 commit unedited | `git show --stat HEAD` |

## Rollback (non-destructive)
No step uses DROP, TRUNCATE or CREATE OR REPLACE TABLE. Each step needs human approval. Live baseline (2026-12-31, read-only): none of the Window 4 05 seed rows and none of the `AUDIT.V_*` cost views exist, from either 61dc9d6 or this branch, so rollback only undoes what T5 deploys.

1. **05 seed rows** (after T5), deleted by key only:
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
   Pre-Window 4 rows are untouched. The app falls back to NAME_RULE for SILVER/BRONZE PII and NOT_DOCUMENTED for cost view columns.
2. **08 views** (after T5): restore the previous definitions with `git show 61dc9d6:snowflake/08_cost_analysis.sql > %TEMP%\08_prev.sql` and run it (all `CREATE OR REPLACE VIEW`). Caveats: 61dc9d6's `V_WAREHOUSE_CREDITS_DAILY` and `V_CORTEX_CREDITS_DAILY` also need metering access and fail without USAGE_VIEWER; 61dc9d6 has no `V_QUERY_CREDITS_DAILY` or `V_USAGE_FRESHNESS`, so they remain. Because no cost view existed before T5, returning to the exact pre-T5 state also needs `DROP VIEW`, which this rollback does not do (AGENTS.md forbids DROP for agents; separate human approval).
3. **Code**: `git revert --no-edit <loop 2 commit> e62de05 458061e` (newest first) on `feature/w4-metadata-cost`, or do not merge the branch. Nothing has been pushed.

## Known issues and open questions
- **05 and 08 not deployed** (T5, human approval). Connected Cost page shows UNAVAILABLE for all cost tables until 08 section 1 is deployed; SILVER/BRONZE PII use NAME_RULE until 05 is deployed.
- **Metered and idle credits UNAVAILABLE** until an admin grants USAGE_VIEWER (T5). 08 section 2 and V_CORTEX_CREDITS_DAILY never executed (no access); their FIELD_GUIDE descriptions come from the 08 SQL and Snowflake docs, not live data.
- **Exact pre-T5 rollback needs DROP VIEW** of the Window 4 views (human only), see Rollback step 2.
- **Privacy access is direct grants only**; no user-level visibility claim. 0 masking policies on 15 PII columns.
- **Services and pages not run against live Snowflake** (Snowpark not in `.venv`); covered by demo and patched AppTests.

## How to verify (for the reviewer)
1. Read first, in this folder: `brief.md` (Gate 1, AC1 to AC8, D1 to D6), `status.md`, `scorecard.md` (loop 1). Then `multiagent/AGENTS.md` and `multiagent/templates/rubric.md`. Score against the brief.
2. `git switch feature/w4-metadata-cost`; `git log --oneline main..HEAD` (458061e, e62de05, loop 2 commit); `git show --stat HEAD` (loop 2 files only: 05, tests, docs/phase4_handover.md, this folder incl. brief.md and scorecard.md).
3. Set `DEMO_MODE=true`; run `.venv\Scripts\python.exe -B -m pytest tests -q -p no:cacheprovider`. Expect 205 passed, 6 skipped; `tests/test_metadata_cost.py` 96 passed.
4. F1: `python -c "from services import metadata_service as m; e=m.pipeline_edges(); print(len(e), sum(s.endswith('.csv') for s,_ in e))"` prints `10 3`; then in one session (SYSADMIN_CHILD, secondary roles NONE, COMPUTE_WH_XS; ask the human before the two USE statements if it opens otherwise) run the `get_object_dependencies` SQL joined to the 7 object edges: expect 7 VERIFIED.
5. F2: open `snowflake/05_metadata.sql` FIELD_GUIDE block; compare with the SELECT lists in `snowflake/08_cost_analysis.sql`; `pytest tests/test_metadata_cost.py -k field_guide_seed -q` expect 32 passed.
6. F3: read the Rollback section; run the three baseline SELECTs (count of the keyed rows in FIELD_GUIDE, LINEAGE_MAP, PRIVACY_CLASSIFICATION; `INFORMATION_SCHEMA.TABLES WHERE table_schema = 'AUDIT' AND table_name LIKE 'V\\_%'`): expect 0 each. Do not run the DELETEs.
7. F5, F6: `docs/phase4_handover.md` Validation row; `git ls-files multiagent/work/w4-metadata-cost` lists brief.md and scorecard.md; `git diff HEAD~1 HEAD -- multiagent/work/w4-metadata-cost/scorecard.md` shows only the file being added.

## Do not touch
- Bronze, Silver, Gold and AUDIT objects; W3 files; `scorecard.md` and the rubric.
- Do not deploy `05_metadata.sql` or `08_cost_analysis.sql`, and do not run the Rollback DELETEs (T5, human approval).
- Do not grant USAGE_VIEWER or change warehouses (admin and human only).
