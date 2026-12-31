# Scorecard: w4-metadata-cost, loop 2

- Reviewer: Reviewer agent (read-only session)
- Handover reviewed: loop 2, 2026-12-31 18:30 (multiagent/work/w4-metadata-cost/handover.md)
- Rubric version: multiagent/templates/rubric.md (unchanged)

Session context: CURRENT_ROLE() = SYSADMIN_CHILD, CURRENT_SECONDARY_ROLES() = {"roles":"","value":""} (NONE), CURRENT_WAREHOUSE() = COMPUTE_WH_XS, session 795007146988494; already correct at start, so no USE statement was run in loop 2. SELECT only; no deploy, MERGE, CREATE, CALL, grant, ALTER WAREHOUSE or rollback DELETE. One WAREHOUSE_METERING_HISTORY probe, not worked around.

Review target: `git diff main...feature/w4-metadata-cost` = 458061e + e62de05 + 1ef4a3f. Loop 2 commit 1ef4a3f changes only: `snowflake/05_metadata.sql` (FIELD_GUIDE seed rows plus one trailing comma, nothing else), `tests/test_metadata_cost.py`, `docs/phase4_handover.md`, and this folder (brief.md, handover.md, scorecard.md, status.md). The committed loop 1 scorecard.md matches the reviewer's file (`git diff 1ef4a3f -- scorecard.md` empty). The loop 1 scorecard is kept below.

## Scores
| Criterion | Score (0 to 2) | Reason, with evidence |
|---|---|---|
| C1 Correctness | 2 | AC2 re-run live: 7 of 7 object edges VERIFIED of 49 recorded; `pipeline_edges()` prints `10 3`; the 2 lookup edges (RAW_CUSTOMERS -> SILVER.LOANS, RAW_LOANS -> SILVER.PAYMENTS) are recorded, which explains loop 1's miscount. Handover and `docs/phase4_handover.md:90` now say 10 = 7 VERIFIED + 3 LOAD_EDGE. Regression: AC1 285 columns / 0 comments; AC3 0 policies, SYSADMIN_CHILD OWNERSHIP only; Silver reconciliation total_disbursed = SUM(SILVER.LOANS.principal_amount) = 6,271,809,840.00. |
| C2 Tests and data quality | 2 | `205 passed, 6 skipped in 7.95s`; `tests/test_metadata_cost.py` `96 passed in 3.86s`; `-k field_guide_seed` `32 passed, 64 deselected`. The seed test parses the 08 SELECT lists, so a new view column without a field guide row fails. New edge-count test. No new data rule needing a 06 check. |
| C3 Standards | 2 | F2 fixed: 32 FIELD_GUIDE MERGE rows cover every column of the 5 AUDIT cost views (`snowflake/05_metadata.sql` loop 2 diff); credit columns say consumed, not billing. F4 accepted in writing (brief D4). No SQL in pages or agents; no other file changed in loop 2. |
| C4 Security and governance | 2 | Loop 2 adds no code path. Seeds mark USER_NAME and QUERY_PREVIEW as not sent to the AI assistant, which matches `agents/cost_agent.py` (dropped from context). No secrets or destructive statements in the loop 2 diff; the rollback uses DELETE by key, never DROP or TRUNCATE. |
| C5 Cost and operability | 2 | F3 fixed: rollback section in `handover.md:51-67` and `docs/phase4_handover.md:102-` covers 05 seed rows (keyed DELETEs), 08 views (restore from 61dc9d6) and code (`git revert`). Reviewer baseline SELECTs: FIELD_GUIDE AUDIT V_* 0, LINEAGE_MAP lookup edges 0, PRIVACY_CLASSIFICATION SILVER/BRONZE 0, AUDIT V_* views 0, so the rollback only has to undo T5. Pages and services unchanged since loop 1 (demo and connected-error AppTests pass). |
| **Total** | **10/10** | |

## Findings
Loop 1 findings: F1 FIXED, F2 FIXED, F3 FIXED, F4 ACCEPTED (D4), F5 FIXED (`docs/phase4_handover.md:92`), F6 FIXED (`git ls-files` lists brief.md and scorecard.md). None reopened.

| Id | Severity | Criterion | Finding | Evidence | Required action |
|---|---|---|---|---|---|
| F7 | MINOR | C5 | Returning to the exact pre-T5 state needs `DROP VIEW` of the Window 4 AUDIT cost views, which the rollback correctly leaves to the human (AGENTS.md forbids DROP for agents). | `handover.md:66,72` | Human: decide at T5 whether DROP VIEW is acceptable as a manual rollback step. |
| F8 | MINOR | C3 | Field guide rows for 08 section 2 (`V_WAREHOUSE_CREDITS_DAILY`, `V_CORTEX_CREDITS_DAILY`) are based on SQL and docs only (never executed; no metering access); `V_CORTEX_CREDITS_DAILY.SERVICE_TYPE` says "Cortex values to be confirmed". | `snowflake/05_metadata.sql` loop 2 rows; `handover.md:71` | After the USAGE_VIEWER grant (T5), verify the section 2 columns and update the descriptions. |

## Independent checks run
Checks the reviewer ran itself, not copied from the handover.
| Check | Query or command | Result |
|---|---|---|
| pytest | `.venv\Scripts\python.exe -B -m pytest tests -q -p no:cacheprovider` (DEMO_MODE=true) | `205 passed, 6 skipped in 7.95s` |
| W4 tests incl. AppTests pages 2 and 4 | `pytest tests/test_metadata_cost.py -q` | `96 passed in 3.86s` |
| F2 seed tests (step 5) | `pytest tests/test_metadata_cost.py -k field_guide_seed -q` | `32 passed, 64 deselected in 1.25s` |
| Session | `SELECT CURRENT_ROLE(), CURRENT_SECONDARY_ROLES(), CURRENT_WAREHOUSE(), CURRENT_SESSION()` | SYSADMIN_CHILD, NONE, COMPUTE_WH_XS, 795007146988494 |
| Scope (step 2) | `git log --oneline main..HEAD`; `git show --stat 1ef4a3f`; `git diff e62de05 1ef4a3f -- snowflake/05_metadata.sql` | 3 commits; 7 files in loop 2, all allowed; 05 change = seed rows + 1 comma |
| F1 offline (step 4) | `pipeline_edges()` | `10 3` |
| AC2 live (step 4) | OBJECT_DEPENDENCIES (service filter) LEFT JOIN the 7 object edges | 7 edges, 7 VERIFIED, 49 recorded, 2 lookup edges present |
| F3 baselines (step 6) | Keyed counts in FIELD_GUIDE, LINEAGE_MAP, PRIVACY_CLASSIFICATION; INFORMATION_SCHEMA.TABLES AUDIT `V\_%` | 0, 0, 0, 0 (FIELD_GUIDE total 25). DELETEs not run |
| F5, F6 (step 7) | `docs/phase4_handover.md:90,92`; `git ls-files multiagent/work/w4-metadata-cost`; `git diff 1ef4a3f -- scorecard.md` | Docs agree; brief.md and scorecard.md tracked; scorecard unchanged |
| AC1, AC3 regression | INFORMATION_SCHEMA.COLUMNS; POLICY_REFERENCES; TABLE_PRIVILEGES | 285 columns, 0 comments; 0 policies; SYSADMIN_CHILD OWNERSHIP only |
| AC4 regression | QUERY_ATTRIBUTION_HISTORY by calendar month | Nov 50.90, Dec 18.26; Oct is 56.47 by calendar month (the view body's 90-day window cuts October; it gave 53.49 in loop 1) |
| AC5 | One WAREHOUSE_METERING_HISTORY probe | "does not exist or not authorized". Not worked around |
| Reconciliation | FINANCIAL_KPIS.total_disbursed vs SUM(SILVER.LOANS.principal_amount) | MATCH 6,271,809,840.00 |

### AC mapping
| AC | Result | Note |
|---|---|---|
| AC1 | PASS | Live columns re-checked; all 08 view columns now have field guide seeds (file, not deployed) |
| AC2 | PASS | 7 VERIFIED + 3 LOAD_EDGE, evidence corrected; edge-count test |
| AC3 | PASS | Unchanged code; live 0 policies, direct grants only |
| AC4 | PASS | Unchanged code; live attributed credits readable and labeled consumption |
| AC5 | PASS | Probe not authorized; UNAVAILABLE / DELAYED tests green |
| AC6 | PASS | Scan tests green; no new code |
| AC7 | PASS | Demo and connected-error AppTests green |
| AC8 | PASS | 205 passed, 6 skipped |

## Gate decision
- Rule: total at least 8 and no BLOCKER
- Decision: PASS (10/10, no BLOCKER; no open MAJOR)
- Next: Release (route via the Orchestrator). Gate 3 (PR review and merge) and T5 (deploy 05/08 section 1, USAGE_VIEWER grant) stay with the human. F7 and F8 are MINOR.

---

# Scorecard: w4-metadata-cost, loop 1

- Reviewer: Reviewer agent (read-only session)
- Handover reviewed: loop 1, 2026-12-31 17:30 (multiagent/work/w4-metadata-cost/handover.md)
- Rubric version: multiagent/templates/rubric.md (unchanged)

Session context: opened SYSADMIN_CHILD, secondary roles ALL, no warehouse. The human approved, and the reviewer ran, only `USE SECONDARY ROLES NONE` and `USE WAREHOUSE COMPUTE_WH_XS`. Verified: CURRENT_ROLE() = SYSADMIN_CHILD, CURRENT_SECONDARY_ROLES() = {"roles":"","value":""}, CURRENT_WAREHOUSE() = COMPUTE_WH_XS, session 795007146988494. All other statements were SELECT or LIST-free reads; no CREATE, MERGE, CALL, deploy, grant or ALTER WAREHOUSE.

Review target: `git diff main...feature/w4-metadata-cost` = 458061e (Orchestrator draft) + e62de05 (Builder loop 1); 11 files, 1154 insertions, 110 deletions. `brief.md` is untracked (not in the diff). No previous scorecard.

## Scores
| Criterion | Score (0 to 2) | Reason, with evidence |
|---|---|---|
| C1 Correctness | 2 | Every AC1 to AC5 claim re-run live and matches the code's output: 285 columns / 33 objects, 0 comments, 0 missing type or nullability, FIELD_GUIDE 25 of 25 matched; all 7 object edges in `PIPELINE_LINEAGE` VERIFIED (BY_NAME) of 49 recorded; FACT_LOANS / FACT_PAYMENTS / FACT_REVENUE absent, real names present; 0 policies, 15 PII columns, only SYSADMIN_CHILD OWNERSHIP (BRONZE 5, SILVER 5, GOLD 9); attributed credits Oct 53.49, Nov 50.90, Dec 18.26 (moving), top 5 warehouses and top query 0.449 match; metering probe not authorized. Silver reconciliation: FINANCIAL_KPIS.total_disbursed 6,271,809,840.00 = SUM(SILVER.LOANS.principal_amount). The handover miscounts the lineage edges (F1); the code and data are correct. |
| C2 Tests and data quality | 2 | `170 passed, 6 skipped in 7.27s`; `tests/test_metadata_cost.py` `61 passed in 4.52s`. Each AC has tests (`tests/test_metadata_cost.py:31-296`), including NOT_FOUND edge, empty inputs, failed policy lookup = Unknown, DELAYED/UNAVAILABLE status, non-integer input rejection, AppTests for pages 2 and 4 in demo and connected-error modes. No new data rule, so no new 06 check is required. |
| C3 Standards | 1 | No SQL in pages or agent (scan of `pages/2_Data_Explorer.py`, `pages/4_Cost_Intelligence.py`, `agents/cost_agent.py`); views in `snowflake/08_cost_analysis.sql`, runtime SQL in `services/`. But the new AUDIT cost views' columns (V_QUERY_CREDITS_DAILY, V_EXPENSIVE_QUERIES, V_USAGE_FRESHNESS) are not in the 05 field guide (F2), and window/LIMIT values are formatted into SQL as validated ints rather than bound (`services/cost_service.py:37-40,63,99,139`; F4). |
| C4 Security and governance | 2 | No secrets in the diff; no DROP, TRUNCATE, GRANT, REVOKE or ALTER WAREHOUSE added. String inputs bound (`services/metadata_service.py:73,88,137`); ints clamped by `_bounded` and injection test present (`tests/test_metadata_cost.py:216`). Cost agent drops USER_NAME and QUERY_PREVIEW before the Cortex context (`agents/cost_agent.py` diff); no customer PII in agent context. 05 adds PII classification for SILVER.CUSTOMERS and BRONZE.RAW_CUSTOMERS (closes W3 F11 in file). Demo frames carry DEMO_LABEL; connected errors give UNAVAILABLE. |
| C5 Cost and operability | 1 | Queries bounded (date windows, clamped LIMITs); pages render in demo mode and connected-error mode (AppTests pass); no warehouses, tasks or schedules. No rollback is described in either handover for the 05 seed rows or the 08 views once T5 deploys them (F3). |
| **Total** | **8/10** | |

## Findings
| Id | Severity | Criterion | Finding | Evidence | Required action |
|---|---|---|---|---|---|
| F1 | MAJOR | C1 | Handover AC2 evidence is wrong: "9 of 9 VERIFIED ... 3 file edges are LOAD_EDGE". The code defines 10 edges = 7 object edges (all VERIFIED live) + 3 LOAD_EDGE. The Orchestrator draft had it right ("7 of 7 ... 3 file edges LOAD_EDGE", `git show 458061e:docs/phase4_handover.md`); the Builder's rewrite introduced the error, which weakens the claim that the draft was genuinely re-verified. | `metadata_service.pipeline_edges()` -> 10 edges, 3 csv; reviewer OBJECT_DEPENDENCIES query: 7 VERIFIED of 49; `handover.md:36` | Correct AC2 evidence in handover.md (and status line) to 7 VERIFIED + 3 LOAD_EDGE, from a re-run query. |
| F2 | MAJOR | C3 | New AUDIT cost view columns (V_QUERY_CREDITS_DAILY, V_EXPENSIVE_QUERIES, V_USAGE_FRESHNESS; section 2 views) are not documented in the `05_metadata.sql` field guide. | grep of `snowflake/05_metadata.sql` for these views: no match; rubric C3 level 2 | Add FIELD_GUIDE rows (MERGE) for the new view columns, at least those the Cost page shows. |
| F3 | MAJOR | C5 | No rollback described. Nothing is deployed yet, but T5 will deploy 05 seeds and 08 views; the handover must say how to undo them non-destructively (e.g. DELETE specific seed rows, restore previous view definitions, git revert). | `handover.md` and `docs/phase4_handover.md`: no rollback section | Add a rollback section covering 05 seed rows, 08 views and the code commits. |
| F4 | MINOR | C3 | Standard 4 says user input reaches SQL only via `params=[...]`; window sizes and LIMITs are formatted as `int`-validated, clamped values. Safe (non-integer input raises; test exists) and consistent with existing W3 `LIMIT {limit}`, but a literal deviation. | `services/cost_service.py:37-40`; `tests/test_metadata_cost.py:216-229` | Human accepts the pattern in writing, or record it as an approved exception in AGENTS.md (human only). |
| F5 | MINOR | C1 | `docs/phase4_handover.md:92` says V_QUERY_CREDITS_DAILY was only compiled; `handover.md:38` says the view bodies were run. Reviewer ran it and it works. | file lines cited | Make the two documents agree. |
| F6 | MINOR | Process | `multiagent/work/w4-metadata-cost/brief.md` (Gate 1 APPROVED) is untracked, so the approved brief is not part of the branch. | `git status --short`: `?? multiagent/work/w4-metadata-cost/brief.md` | Orchestrator or human commits brief.md on the feature branch. |

## Independent checks run
Checks the reviewer ran itself, not copied from the handover.
| Check | Query or command | Result |
|---|---|---|
| pytest | `.venv\Scripts\python.exe -B -m pytest tests -q -p no:cacheprovider` (DEMO_MODE=true) | `170 passed, 6 skipped in 7.27s` |
| W4 tests incl. AppTests pages 2 and 4 | `pytest tests/test_metadata_cost.py -q` | `61 passed in 4.52s` |
| Session | `SELECT CURRENT_ROLE(), CURRENT_SECONDARY_ROLES(), CURRENT_WAREHOUSE(), CURRENT_SESSION()` | SYSADMIN_CHILD, NONE, COMPUTE_WH_XS, 795007146988494 (after the two approved USE statements) |
| AC1 (step 4) | INFORMATION_SCHEMA.COLUMNS LEFT JOIN GOVERNANCE.FIELD_GUIDE, 6 schemas | 285 columns, 33 objects, 0 comments, 0 missing type/nullability, 25 of 25 FIELD_GUIDE rows matched |
| AC2 (step 5) | OBJECT_DEPENDENCIES (service SQL filter) LEFT JOIN 7 expected object edges | 7 VERIFIED (BY_NAME), 49 recorded total; `pipeline_edges()` = 10 incl. 3 LOAD_EDGE |
| AC2 names | INFORMATION_SCHEMA.TABLES GOLD | DIM_CUSTOMER, FACT_LOAN, FACT_PAYMENT, MONTHLY_REVENUE exist; FACT_LOANS, FACT_PAYMENTS, FACT_REVENUE absent |
| AC3 (step 6) | POLICY_REFERENCES count; TABLE_PRIVILEGES grouped; PII columns | 0 policies; SYSADMIN_CHILD OWNERSHIP only (GOLD 9, SILVER 5, BRONZE 5); 15 PII columns |
| AC4 (step 7) | V_QUERY_CREDITS_DAILY body as SELECT, monthly; top warehouses 30 d; top query 7 d | Oct 53.49 (XS 14.36), Nov 50.90 (11.21), Dec 18.26 (10.30); COMPUTE_WH_XS 10.30, SIGMA_SVC_WH 5.10, STREAMLIT_XS 1.44, COMPUTE_WH 1.17, DBT_TEST 0.19; top query 0.449 |
| AC5 (step 8) | One probe of WAREHOUSE_METERING_HISTORY | "does not exist or not authorized ... SYSADMIN_CHILD must have at least one privilege". Not worked around |
| AC5 freshness | MAX(start_time) lag | QUERY_ATTRIBUTION_HISTORY 198 min (limit 480), QUERY_HISTORY 3 min (limit 45): AVAILABLE |
| Reconciliation | FINANCIAL_KPIS.total_disbursed vs SUM(SILVER.LOANS.principal_amount) WHERE is_valid | 6,271,809,840.00 = 6,271,809,840.00 |
| Governance | `git diff` scan for secrets, DROP/TRUNCATE/GRANT/REVOKE/ALTER WAREHOUSE; pages/agent scan for SQL; agent context | None found; no SQL in pages/agent; USER_NAME and QUERY_PREVIEW dropped from AI context |
| Draft re-verification | `git show --stat e62de05`; `git show 458061e:docs/phase4_handover.md` | Builder changed cost_service (binds -> clamped ints), tests (+4), docs; kept 6 draft files unchanged. Draft lineage count was correct; handover count is not (F1) |
| How to verify 1 to 8 | Followed cold | 1 to 8 completed; step 5 result differs from the handover's stated count (F1) |

### AC mapping
| AC | Result | Note |
|---|---|---|
| AC1 | PASS | Live counts match; FIELD_GUIDE / COLUMN_COMMENT / NOT_DOCUMENTED test green |
| AC2 | PASS | 7 object edges VERIFIED, 3 LOAD_EDGE, names mapped, object level only; handover count wrong (F1) |
| AC3 | PASS | 0 policies, direct grants only, Unknown on failed lookup (test + AppTest) |
| AC4 | PASS | Live attributed credits match; CREDITS_NOTE labels consumption, not billing |
| AC5 | PASS | Probe not authorized; UNAVAILABLE / DELAYED logic tested; never demo or zero when connected |
| AC6 | PASS | Scan tests over 08, services, pages, agent; hints start with Review or Investigate |
| AC7 | PASS | Demo label when not connected; UNAVAILABLE on connected error; AppTests pages 2 and 4 |
| AC8 | PASS | 170 passed, 6 skipped |

## Gate decision
- Rule: total at least 8 and no BLOCKER
- Decision: PASS (8/10, no BLOCKER)
- Next: Release, subject to the rubric's MAJOR rule: F1, F2 and F3 must be fixed by the Builder or accepted in writing by the human before release. F4 to F6 are MINOR. Deployment of 05/08 and the USAGE_VIEWER grant remain T5 (human). Route via the Orchestrator.
