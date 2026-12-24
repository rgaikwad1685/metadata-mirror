# Scorecard: w3-silver-gold-trust, loop 2

- Reviewer: Reviewer agent (read-only session)
- Handover reviewed: loop 2, 2026-12-24 12:35 (C:\Users\RanjeetGaikwad\Downloads\finova\metadata-mirror\multiagent\work\w3-silver-gold-trust\handover.md)
- Rubric version: multiagent/templates/rubric.md (unchanged since loop 1)

Session context: CURRENT_ROLE() = SYSADMIN_CHILD, CURRENT_SECONDARY_ROLES() = {"roles":"","value":""} (NONE), CURRENT_WAREHOUSE() = COMPUTE_WH_XS, session 795007146482038. No role, warehouse or connection change in this review; no `snow sql`.

Prechecks: `git pull` reports no upstream (consistent with D10: local commit, no push). Handover is loop 2, addresses scorecard loop 1 (F1 to F8), read brief with Gate 1 APPROVED and D1 to D12. No loop 2 scorecard existed. The loop 1 scorecard is kept below this one (it is untracked, so overwriting it would lose it).

Diff reviewed: `git diff main...feature/w3-silver-gold-trust` (committed), 21 files, 2112 insertions, 310 deletions; `git diff --check` clean.

## Scores
| Criterion | Score (0 to 2) | Reason, with evidence |
|---|---|---|
| C1 Correctness | 2 | Reviewer recompute from SILVER matches Gold: revenue 302,522,694.96 = FINANCIAL_KPIS.total_revenue; collections 1,310,999,782.20; principal 6,271,809,840.00; 0 months outside INR 1.00 for revenue, collections and principal. Bronze = Silver counts on all 5 tables. FAILED 677 / REVERSED 305 carry 0.00 components; late fee 500 only on late SUCCESS. EMI 5-row sample (P000001, P000500, P002500, P005000, P009999) within INR 0.01. Live TRUST_SCORES now EVALUATED for all 5 tables in one run; budgets 75.0 RED arithmetic verified (100 x (0 + 0.25 + 0.20 + 0.20 + 0.10)). AC1 profiles now in handover. |
| C2 Tests and data quality | 2 | `109 passed, 6 skipped in 7.03s`; AppTests `2 passed, 2 deselected in 3.22s` (Not evaluated + critical warning, empty history). Reviewer ran the customer, expense and payment fixture SELECTs (rendered from `snowflake/03_silver.sql` via `tests/test_silver_rules.py:15-16`) in this session: 6/6, 6/6 and 12/12 match the expected rule and disposition. 31 checks in manifest across 5 dimensions; run 20261223225031015 COMPLETED 31/31. The 6 skips are opt-in Snowpark tests whose SQL the reviewer executed directly. |
| C3 Standards | 2 | Weights `snowflake/07_trust_score.sql:62-63` equal `TRUST_WEIGHTS` `services/trust_service.py:19-25`; no SQL in pages or agents; 05 deployed: GOVERNANCE.FIELD_GUIDE 25 rows incl. 13 Window 3 columns. The one-off TRUNCATE is accepted in writing (brief D9); scripts contain none (`test_sql_has_no_destructive_table_operations` PASS). Work committed (D10). |
| C4 Security and governance | 2 | AUDIT.QUALITY_FAILED_RECORDS has no PII column; GOVERNANCE.PRIVACY_CLASSIFICATION classifies FULL_NAME, EMAIL, PHONE, PAN_NUMBER, DATE_OF_BIRTH as PII and the failed-record columns as INTERNAL; AI_CONFIG `pii_to_model = false`; no PII column names in `agents/` or the new service queries. Filters bound and LIMIT clamped (`services/trust_service.py:169-178`); demo frames carry DEMO_LABEL. |
| C5 Cost and operability | 2 | Rollback section present and non-destructive (`handover.md:104-125`); reviewer confirmed Time Travel recovery source: `BEFORE (STATEMENT => '01c9472a-...')` = 10,000 rows, 1,214,338,277.63. Queries bounded; page passes demo AppTests; no tasks, schedules, grants or warehouses. Stage cleanup verified: 5 files, no payments.csv.gz. |
| **Total** | **10/10** | |

## Findings
| Id | Severity | Criterion | Finding | Evidence | Required action |
|---|---|---|---|---|---|
| F9 | MINOR | C1 | SILVER.BUDGETS is RED 75.0 only because RAW_BUDGETS loaded 6.5 s before the human-confirmed `snapshot_as_of` (05:29:53.454 vs 05:30:00 -0800). The result is correct under D6/D11, but probably not the intent. | `AUDIT.QUALITY_CHECK_RESULTS`: only `budgets_fresh_for_snapshot` FAIL `LOADED_BEFORE_SNAPSHOT_AS_OF`; `MAX(_loaded_at)` RAW_BUDGETS 2026-12-21 05:29:53.454 -0800 | Human: keep, or set `snapshot_as_of` earlier (e.g. 05:29:00 -0800) and re-run 06. Not a Builder fix. |
| F10 | MINOR | C5 | Time Travel recovery for pre-reload RAW_PAYMENTS expires about 2026-12-24 21:30 -0800 (retention 1 day). | `handover.md:109,129`; reviewer Time Travel query succeeded | Human: decide on any rollback before the window closes. |
| F11 | MINOR | C4 | PII is classified on GOLD.DIM_CUSTOMER only; SILVER.CUSTOMERS / BRONZE.RAW_CUSTOMERS PII columns have no PRIVACY_CLASSIFICATION rows (pre-existing pattern, not introduced here). | GOVERNANCE.PRIVACY_CLASSIFICATION: 10 rows, GOLD and AUDIT only | Optional, future window. |

## Independent checks run
Checks the reviewer ran itself, not copied from the handover.
| Check | Query or command | Result |
|---|---|---|
| pytest | `.venv\Scripts\python.exe -B -m pytest tests -q -p no:cacheprovider` (DEMO_MODE=true) | `109 passed, 6 skipped in 7.03s` |
| AppTest T8 | `pytest tests/test_data_trust_page.py -k "not_evaluated_and_critical or empty_history"` | `2 passed, 2 deselected in 3.22s` |
| Session | `SELECT CURRENT_ROLE(), CURRENT_SECONDARY_ROLES(), CURRENT_WAREHOUSE(), CURRENT_SESSION()` | SYSADMIN_CHILD, NONE, COMPUTE_WH_XS, 795007146482038 |
| Scope | `git diff main...feature/w3-silver-gold-trust --name-only`; `git diff --check` | 21 files, all on the brief's allowed list plus work-folder files; whitespace clean |
| Bronze vs Silver counts | COUNT(*) per table, LIMIT 5 | 1000/1000, 2000/2000, 10000/10000, 500/500, 120/120 |
| Revenue, collections, principal per month | Silver SUCCESS + is_valid vs GOLD.MONTHLY_REVENUE, MONTHLY_COLLECTIONS, FACT_LOAN, FULL JOIN by month | 0 / 0 / 0 months outside INR 1.00; totals 302,522,694.96; 1,310,999,782.20; 6,271,809,840.00 both sides |
| Status and fee edge cases | Silver PAYMENTS by payment_status | FAILED, REVERSED components 0.00; fee on time 0; late SUCCESS without 500 fee 0; other fee values 0 |
| EMI 5-row sample | D2a formula vs amount_due for 5 named payment ids | Diffs 0.01, 0.01, 0.00, 0.00, 0.01 (within the documented INR 0.02) |
| Silver fixtures (handover step 6) | Customer, expense, payment fixture SELECTs run in this session | Customers 6/6, expenses 6/6, payments 12/12 match expected (blank key, duplicate SUPERSEDED, orphan, invalid date, status, components, on-time fee; early payment ACCEPTED) |
| Trust scores | AUDIT.TRUST_SCORES | 5 EVALUATED, run 20261223225031015, snapshot 2026-12-21 05:30:00 -0800; 4 GREEN 100.0, BUDGETS RED 75.0, 0 critical |
| Non-pass checks | QUALITY_CHECK_RESULTS latest COMPLETED run, status <> PASS | Only `budgets_fresh_for_snapshot` FAIL `LOADED_BEFORE_SNAPSHOT_AS_OF` |
| Reconciliation groups | RECONCILIATION_GROUPS out of tolerance | 0 of 312 |
| Trust code (SQL vs Python) | `07_trust_score.sql:62-76`; `trust_service.py:19-52`; band tests `tests/test_financial_metrics.py:62-73` | 25/25/20/20/10 both; GREEN >= 95, AMBER >= 80 unrounded; boundaries 0/79.9/80/94.9/95/100 tested; missing check gives NULL score (`:85-90`); critical with GREEN (`:117-125`); zero-row TABLE_EMPTY to NOT_EVALUATED (`06_quality_checks.sql:224,253`) |
| Governance | INFORMATION_SCHEMA.COLUMNS on QUALITY_FAILED_RECORDS (loop 1, unchanged); PRIVACY_CLASSIFICATION; AI_CONFIG | No PII columns; 5 PII columns classified; `pii_to_model = false` |
| Field guide | GOVERNANCE.FIELD_GUIDE | 25 rows, 13 Window 3 columns |
| Time Travel (step 7) | `BEFORE (STATEMENT => '01c9472a-030a-a4f1-0002-d30e110524c2')` | 10,000 rows, 1,214,338,277.63 |
| Stage (step 8) | `LIST @METADATA_MIRROR.BRONZE.RAW_STAGE` | 5 files, payments.csv.gz absent |
| How to verify 1 to 8 | Followed cold | All passed; step 6 run via the reviewer's own session (no second connection) |
| Previous findings | F1 to F8 from loop 1 | F1 FIXED (rollback section, Time Travel verified); F2 FIXED (profiles and samples in handover); F3 FIXED (reviewer executed all fixture sets); F4 CLOSED by D9; F5 FIXED (committed diff reviewable); F6 FIXED (05 deployed, EVALUATED run); F7 FIXED (data dictionary + test, sample within 0.02); F8 FIXED (stage listing) |

### AC mapping
| AC | Result | Note |
|---|---|---|
| AC1 | PASS | Session verified; profiles and non-PII samples in handover; counts re-run by reviewer |
| AC2 | PASS | Fixtures executed by reviewer; live Silver all rows flagged with disposition |
| AC3 | PASS | Duplicate SUPERSEDED with reason; budget grain rule in fixtures and checks |
| AC4 | PASS | Revenue = successful interest + fees; FAILED/REVERSED 0 |
| AC5 | PASS | Counts exact; per-month money within INR 1.00; 0 of 312 groups out of tolerance |
| AC6 | PASS | 31 checks, 0 failed records live; grain tested |
| AC7 | PASS | Weights equal SQL and Python |
| AC8 | PASS | Boundary tests green; unrounded classification |
| AC9 | PASS | Not evaluated tests green; loop 1 live NOT_EVALUATED and loop 2 EVALUATED both observed |
| AC10 | PASS | Critical visibility tests green; 0 live critical |
| AC11 | PASS | One run, rule W3-QC-1, snapshot as-of; freshness FAIL honest (F9) |
| AC12 | PASS | Join and empty-input tests green; FACT_PAYMENT = valid Silver |
| AC13 | PASS | Error vs demo tests green; bound and capped filters |
| AC14 | PASS | 05 deployed; field guide and privacy rows present |
| AC15 | PASS | 109 passed, 6 skipped |
| AC16 | PASS | Scripts non-destructive; rollback documented; TRUNCATE accepted under D9 |
| AC17 | PASS | AppTests green in demo/patched mode; not run connected |

## Gate decision
- Rule: total at least 8 and no BLOCKER
- Decision: PASS (10/10, no BLOCKER)
- Next: Release (Gate 3 remains a human PR review and merge). F9 to F11 are MINOR, for human attention.

---

# Scorecard: w3-silver-gold-trust, loop 1

- Reviewer: Reviewer agent (read-only session)
- Handover reviewed: loop 1, 2026-12-24 13:50 (C:\Users\RanjeetGaikwad\Downloads\finova\metadata-mirror\multiagent\work\w3-silver-gold-trust\handover.md)
- Rubric version: multiagent/templates/rubric.md 2026-12-24 (as found in working tree)

Session context: CURRENT_ROLE() = SYSADMIN_CHILD, CURRENT_SECONDARY_ROLES() = {"roles":"","value":""} (NONE), CURRENT_WAREHOUSE() = COMPUTE_WH_XS. On entry the session had secondary roles ALL and no warehouse; the human authorized only `USE SECONDARY ROLES NONE` and `USE WAREHOUSE COMPUTE_WH_XS`, which were run. No other session, role or connection change.

Diff reviewed: `git diff main...feature/w3-silver-gold-trust` is EMPTY (branch tip = main = 2ac6b1d). All loop 1 work is uncommitted in the working tree, so the review used `git diff main` plus the 4 untracked files (see F5). `git pull` failed: branch has no upstream; `git fetch origin` used instead.

## Scores
| Criterion | Score (0 to 2) | Reason, with evidence |
|---|---|---|
| C1 Correctness | 1 | Reviewer recompute from SILVER matches Gold exactly: revenue 302,522,694.96 (Silver) = MONTHLY_REVENUE = FINANCIAL_KPIS.total_revenue; collections 1,310,999,782.20; principal 6,271,809,840.00; 36 months each, 0 months outside INR 1.00. Bronze = Silver counts on all 5 tables. Edge cases checked live (FAILED/REVERSED zero components, fee 500 only when late, EMI to within INR 0.02). But AC1 is not met (no five-row samples or current key/null/duplicate profiles, F2) and the evaluated trust path is not exercised live because freshness is NOT_EVALUATED everywhere (F6), so not 2. |
| C2 Tests and data quality | 1 | pytest green: `107 passed, 4 skipped in 4.19s`; Data Trust AppTests `4 passed in 3.42s`. 31 expected checks across 5 dimensions in `snowflake/06_quality_checks.sql:63`; run COMPLETED 31/31. But the 4 live Silver fixture tests are skipped (no Snowpark), customer and expense rules are static-tested only, and handover step 6 needs a separate `snow sql` connection (F3). |
| C3 Standards | 1 | Layers, SQL location and sync points hold: weights 0.25/0.25/0.20/0.20/0.10 in `snowflake/07_trust_score.sql:62-63` equal `TRUST_WEIGHTS` in `services/trust_service.py:19-25`; no SQL in pages or agents; new columns documented in `snowflake/05_metadata.sql` field guide (file only). Deviations: TRUNCATE executed on BRONZE.RAW_PAYMENTS against standard 3 (F4); work not committed so the branch diff is empty (F5); 05 not deployed (F6). |
| C4 Security and governance | 2 | Live AUDIT.QUALITY_FAILED_RECORDS columns = RUN_ID, RUN_AT, CHECK_NAME, TABLE_NAME, BUSINESS_KEY, SOURCE_FILE, REASON, OCCURRENCE_COUNT, no PII. `get_failed_records` binds filters and clamps LIMIT to 500 (`services/trust_service.py:169-178`); `preview_table` uses an allow-list (`services/finance_service.py:106-111`). TRUST_PROMPT (`agents/prompts.py`) has no PII. Demo frames carry DEMO_LABEL; query error returns empty UNAVAILABLE, not demo (`services/trust_service.py:91-96`). The one TRUNCATE is the single approved RAW_PAYMENTS reload, exempted in the review instructions; it is tracked under C3 (F4), not here. |
| C5 Cost and operability | 1 | Service queries bounded (LIMIT 1, capped LIMIT, latest-run filters); page renders in demo mode (AppTests pass); no tasks, warehouses, grants or schedules found in `snowflake/02` to `07`. The handover has no rollback section for the new SILVER, GOLD and AUDIT objects or the Bronze reload (AC16 requires it), so not 2 (F1). |
| **Total** | **6/10** | Below 8: Gate 2 FAIL |

## Findings
| Id | Severity | Criterion | Finding | Evidence | Required action |
|---|---|---|---|---|---|
| F1 | MAJOR | C5 | No rollback described in the handover. AC16 requires a non-destructive rollback description; only a Time Travel remark about Bronze exists. | `handover.md`: no rollback section; only line 67 mentions Time Travel | Add a rollback section: how to restore previous 03/04/06/07 view and procedure definitions from git, how to recover RAW_PAYMENTS (Time Travel window and statement), and what to do with the new AUDIT tables. |
| F2 | MAJOR | C1 | AC1 incomplete: five-row non-PII source samples and current key-null / duplicate profiles were never collected. | `handover.md:40,75` | Collect bounded profiles (LIMIT 5, non-PII columns) per Bronze table under the D1 session and record them in the handover. |
| F3 | MAJOR | C2 | Live Silver fixture tests skipped (4 skipped); customer and expense rules never executed; verification step 6 depends on `snow sql -f` (a second connection). Reviewer did not run it; rule logic was read only. | pytest `107 passed, 4 skipped`; `handover.md:69,83` | Provide executed evidence for all five Silver rule sets (e.g. run fixtures in-session and paste the results), or add offline fixture tests for customers and expenses. |
| F4 | MAJOR | C3 | TRUNCATE executed on BRONZE.RAW_PAYMENTS. Standard 3 forbids TRUNCATE; the brief approved the reload but not the method. Scripts contain no TRUNCATE (`test_sql_has_no_destructive_table_operations` passes). | `status.md:40`; `handover.md:67`; `multiagent/AGENTS.md:31` | Human to accept this one-off in writing (in brief or status) or the Builder documents a compliant reload pattern. No second reload. |
| F5 | MAJOR | C3 | Work is uncommitted; `git diff main...feature/w3-silver-gold-trust` is empty, so the reviewed diff is not a stable artifact. | `git rev-parse main` = branch tip = 2ac6b1d; `git status --short` lists 17 M and 4 ?? files | Human to decide: authorize a commit on the feature branch so the next review targets a fixed diff, or record that the working tree is the review target. |
| F6 | MAJOR | C1 | Freshness NOT_EVALUATED for all 5 tables; no EVALUATED score, band or critical path is demonstrated live. 05 (GOVERNANCE, AI writes) is outside the approved Snowflake writes, and `snapshot_as_of = 2026-12-21 05:30:00 -0800` is a Builder assumption. Reviewer recommendation (not an approval): the human confirms the snapshot value and authorizes 05 deployment, then 06 is re-run and TRUST_SCORES re-checked. | `AUDIT.TRUST_SCORES`: 5 rows NOT_EVALUATED, NULL score/band, reason `*_fresh_for_snapshot: NOT_EVALUATED (SNAPSHOT_AS_OF_NOT_CONFIGURED)`; SHOW OBJECTS: no GOVERNANCE or AI objects | Human decision on 05 and snapshot_as_of; then the Builder re-runs and evidences one evaluated run. |
| F7 | MINOR | C1 | Silver amount_due differs from the D2a EMI recomputed in Snowflake by INR 0.01 to 0.02 on 2,454 of 10,000 rows (floating precision between Python rounding and Snowflake POWER). No row exceeds INR 0.02. | Reviewer EMI query: buckets match 7,546, <=1 2,454 (min -0.02, max 0.02), >1 0 | Optional: note the precision tolerance in the data dictionary or tests. |
| F8 | MINOR | C5 | Stale `payments.csv.gz` (old 7-column file) remains on RAW_STAGE. | `handover.md:72` | Optional: human decides whether to remove it. |

## Independent checks run
Checks the reviewer ran itself, not copied from the handover.
| Check | Query or command | Result |
|---|---|---|
| pytest | `.venv\Scripts\python.exe -B -m pytest tests -q -p no:cacheprovider` (DEMO_MODE=true) | `107 passed, 4 skipped in 4.19s` |
| AppTest T8 | `pytest tests/test_data_trust_page.py -q` (DEMO_MODE=true) | `4 passed in 3.42s` (incl. `test_data_trust_not_evaluated_and_critical_warning`, `test_data_trust_empty_history_not_claimed_healthy`) |
| Session | `SELECT CURRENT_ROLE(), CURRENT_SECONDARY_ROLES(), CURRENT_WAREHOUSE()` | SYSADMIN_CHILD, NONE, COMPUTE_WH_XS |
| Bronze vs Silver counts | COUNT(*) per table, LIMIT 5 | 1000/1000, 2000/2000, 10000/10000, 500/500, 120/120 |
| Revenue and collections per receipt month | Silver `SUM(interest_paid+late_fee_paid)`, `SUM(amount_paid)` WHERE is_valid AND SUCCESS vs GOLD.MONTHLY_REVENUE / MONTHLY_COLLECTIONS, FULL OUTER JOIN by month | 36 months, 0 revenue and 0 collection months outside INR 1.00; 302,522,694.96 and 1,310,999,782.20 both sides; KPI total_revenue 302,522,694.96 |
| Loan principal per month | SILVER.LOANS vs GOLD.FACT_LOAN by start month | 36 months, 0 outside INR 1.00; 6,271,809,840.00 = KPI total_disbursed |
| Status edge cases | Silver PAYMENTS grouped by payment_status | FAILED 677 and REVERSED 305: interest, fee, principal all 0.00; SUCCESS 9,018. Fee on time 0, late SUCCESS without 500 fee 0, fee not in (0,500) 0 |
| EMI (D2a) | Recompute `P*r*(1+r)^n/((1+r)^n-1)` vs amount_due over all valid rows (5-row SAMPLE syntax failed; full population used instead) | 10,000 rows, max abs diff INR 0.02 (F7) |
| Silver disposition | record_disposition / is_valid / invalid_reason per table | All rows ACCEPTED, 0 invalid, 0 invalid without reason. Invalid, orphan, duplicate flagging verified by reading the rule SQL (`tests/test_silver_rules.payment_fixture_sql`), not executed (F3) |
| Reconciliation groups | `AUDIT.RECONCILIATION_GROUPS WHERE ABS(expected-actual) > tolerance` | 0 of 312 rows |
| Trust state | AUDIT.TRUST_SCORES, AUDIT.QUALITY_RUNS | 5 tables NOT_EVALUATED, NULL score and band, 0 critical; run COMPLETED 31/31 |
| Trust SQL vs Python | `GET_DDL('VIEW','METADATA_MIRROR.AUDIT.TRUST_SCORES')`; `services/trust_service.py:19-52` | Same 25/25/20/20/10; GREEN >= 95, AMBER >= 80 on unrounded score; NULL score when any check missing or dimension absent. Boundaries 0/79.9/80/94.9/95/100 tested in `tests/test_financial_metrics.py:62-66` |
| Zero-row table | `snowflake/06_quality_checks.sql:224,253` | TABLE_EMPTY reason maps to NOT_EVALUATED (static, no live empty table) |
| PII in failed records | INFORMATION_SCHEMA.COLUMNS for AUDIT.QUALITY_FAILED_RECORDS | No name, email, phone, PAN or date of birth column |
| Destructive SQL and scope | grep `DROP`, `TRUNCATE`, `CREATE OR REPLACE TABLE`, `GRANT`, task/warehouse/alert in `snowflake/`; `git status --short` | None in scripts; all 21 changed files are on the brief's allowed list; no Window 4 files |
| How to verify 1 to 5 | Followed | 1 done; 2 pytest matches (107/4); 3 matches; 4 matches; 5 returns 0 rows |
| How to verify 6 | `snow sql -f` of fixture SQL | NOT RUN: requires a second connection, outside the review's allowed session (F3) |
| Previous scorecard | n/a | First loop, none to confirm |

### AC mapping
| AC | Result | Note |
|---|---|---|
| AC1 | FAIL | Session verified; samples and profiles not collected (F2) |
| AC2 | UNVERIFIED | Rule SQL read and live Silver all ACCEPTED; fixtures not executed by reviewer (F3) |
| AC3 | UNVERIFIED | Same as AC2 |
| AC4 | PASS | Revenue recompute matches; FAILED/REVERSED contribute 0 |
| AC5 | PASS | Counts exact; per-month money within INR 1.00; 0 of 312 groups out of tolerance |
| AC6 | PASS | 31 checks in manifest and run; failed-record grain tested offline |
| AC7 | PASS | Weights equal in SQL and Python; tests green |
| AC8 | PASS | Boundary tests green; unrounded classification in SQL and Python |
| AC9 | PASS | Not evaluated tests green; live 5 tables NOT_EVALUATED with named reason |
| AC10 | PASS | Critical-with-Green and with-missing-check tests green; live 0 critical |
| AC11 | PASS | Single COMPLETED run feeds scores; freshness semantics coded. Evaluated live path pending F6 |
| AC12 | PASS | FACT_PAYMENT = 10,000 valid rows; join and empty-input tests green |
| AC13 | PASS | Error vs demo tests green; filters bound and capped |
| AC14 | PASS | File-level sync tests green; 05 not deployed (F6) |
| AC15 | PASS | 107 passed, 4 skipped |
| AC16 | FAIL | Scripts clean, but no rollback described (F1); TRUNCATE executed (F4) |
| AC17 | PASS | AppTests green in demo/patched mode; not run connected |

## Gate decision
- Rule: total at least 8 and no BLOCKER
- Decision: FAIL (6/10, no BLOCKER)
- Next: back to Builder with F1, F2, F3 (Builder) and F4, F5, F6 (human decisions first); F7, F8 optional. Loop 2 of 3.
