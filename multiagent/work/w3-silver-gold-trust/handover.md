# Handover: w3-silver-gold-trust, loop 2

- From: Builder
- To: Reviewer (then Release)
- Date: 2026-12-24 12:35 (local, UTC+05:30)
- Brief version read: brief.md with Gate 1 APPROVED and D1 to D12 (D9 to D12 added for loop 2)
- Scorecard addressed: scorecard.md loop 1 (6/10, Gate 2 FAIL), findings F1 to F8

## Summary
Loop 2 fixes all eight loop 1 findings. 05_metadata.sql is deployed (D11) and the re-run quality procedure gives the first EVALUATED trust run: customers, expenses, loans and payments GREEN 100.0; budgets RED 75.0 (freshness FAIL, loaded 7 seconds before the confirmed snapshot); 0 critical failures.
All five Silver rule sets were executed in one Snowflake session (no second connection); AC1 samples and profiles were collected; rollback is documented below; stale payments.csv.gz removed (D12).
Offline suite: 109 passed, 6 skipped. Work committed locally on `feature/w3-silver-gold-trust` (D10); not pushed.

## Changes
Loop 1 was never committed, so the loop 2 commit contains loop 1 and loop 2 together. Loop 1 changes (unchanged in loop 2):
`data/generate_data.py`, `snowflake/02_bronze.sql` to `07_trust_score.sql`, `services/finance_service.py`, `services/trust_service.py`, `pages/3_Data_Trust.py`, `agents/prompts.py`, `docs/data_dictionary.md`, `docs/architecture.md`, `tests/test_data_quality.py`, `tests/test_financial_metrics.py`, and new `tests/test_silver_rules.py`, `tests/test_gold_contract.py`, `tests/test_data_trust_page.py`; Snowflake: RAW_PAYMENTS columns and one reload, 5 SILVER views, 9 GOLD views, AUDIT tables, views and procedure. Loop 2 changes:

| File or object | Change | Why (AC or finding id) |
|---|---|---|
| multiagent/work/w3-silver-gold-trust/handover.md | rewritten for loop 2; Rollback and AC1 evidence sections added | F1, F2 |
| tests/test_silver_rules.py | added customer and expense fixtures, expected dispositions, 1 offline render test and 2 opt-in live tests | F3, AC2, AC3 |
| tests/test_data_quality.py | added `test_amount_due_within_documented_emi_tolerance` (INR 0.02) | F7 |
| docs/data_dictionary.md | EMI precision tolerance paragraph with live numbers | F7 |
| snowflake/02_bronze.sql | comment only: payments.csv.gz removed; compliant DELETE + COPY FORCE reload pattern | F4, F8 |
| snowflake/05_metadata.sql | comment only: snapshot_as_of now confirmed (D11) | F6 |
| GOVERNANCE.FIELD_GUIDE, LINEAGE_MAP, PRIVACY_CLASSIFICATION; AI.AI_CONFIG, SEMANTIC_DEFINITIONS | created (IF NOT EXISTS) and seeded by MERGE: 25, 26, 10, 4, 6 rows | F6, AC14 |
| AUDIT run 20261223225031015 | new quality run (CALL RUN_QUALITY_CHECKS) | F6, AC9 to AC11 |
| @BRONZE.RAW_STAGE/payments.csv.gz | removed (only this file) | F8 |

## Evidence
All Snowflake evidence below ran in ONE session: `CURRENT_SESSION() = 795007146457582`, `CURRENT_ROLE() = SYSADMIN_CHILD`, `CURRENT_SECONDARY_ROLES() = {"roles":"","value":""}`, `CURRENT_WAREHOUSE() = COMPUTE_WH_XS`. No `snow sql` or second connection was used in loop 2.

| AC or finding | How verified | Result |
|---|---|---|
| AC1 / F2 | Key-null / duplicate profile query (below) and `LIMIT 5` non-PII samples per Bronze table | 0 null keys, 0 duplicate keys, 0 null FKs on all 5 tables; budgets 0 duplicate department+month; samples recorded below |
| AC2, AC3 / F3 | Customer, expense, payment, budget and loan fixture SQL (rendered from `tests/test_silver_rules.py`) executed in-session | 29 of 29 fixture rows match the expected rule and disposition (table below) |
| AC9 to AC11 / F6 | `CALL METADATA_MIRROR.AUDIT.RUN_QUALITY_CHECKS()` then `SELECT ... FROM AUDIT.TRUST_SCORES` | `Ran 31 of 31 checks, run_id 20261223225031015`; 5 tables EVALUATED (table below), one run_id, rule W3-QC-1, snapshot 2026-12-21 05:30:00 -0800 |
| AC14 / F6 | MERGE results for 05 | FIELD_GUIDE 25, LINEAGE_MAP 26, PRIVACY_CLASSIFICATION 10, AI_CONFIG 4, SEMANTIC_DEFINITIONS 6 rows inserted |
| AC16 / F1, F4 | Rollback section below; Time Travel read of pre-TRUNCATE rows | `BEFORE (STATEMENT => '01c9472a-030a-a4f1-0002-d30e110524c2')` returns 10,000 rows, 10,000 ids, amount_paid 1,214,338,277.63 (= Phase 2 control), source payments.csv.gz |
| F7 | EMI recompute in Snowflake vs amount_due; new pytest | 10,000 rows, 6,595 exact, max abs diff after rounding 0.02; pytest PASS |
| F8 | `LIST` before, `LIST .../payments.csv.gz` preview (1 file), `REMOVE`, `LIST` after | 6 files before, `raw_stage/payments.csv.gz removed`, 5 after (payments.csv kept) |
| AC4, AC5 | Unchanged from loop 1 (no Silver, Gold or Bronze change in loop 2) | Reconciliation 11 of 11 PASS in run 20261223225031015 |
| AC15 | `.venv\Scripts\python.exe -B -m pytest tests -q -p no:cacheprovider`, DEMO_MODE=true | 109 passed, 6 skipped |

Test run summary: `109 passed, 6 skipped in 8.77s` (the 6 skips are opt-in live tests that need Snowpark; their SQL was executed in-session, see F3)
Quality checks: `Ran 31 of 31 checks, run_id 20261223225031015` (COMPLETED)

### AC1: Bronze profiles (F2)
| Table | Rows | Null keys | Duplicate keys | Null FK / grain duplicates | Latest _loaded_at |
|---|---|---|---|---|---|
| RAW_CUSTOMERS | 1,000 | 0 | 0 | n/a | 2026-12-21 05:31:06.366 -0800 |
| RAW_LOANS | 2,000 | 0 | 0 | customer_id null 0 | 2026-12-21 05:30:50.879 -0800 |
| RAW_PAYMENTS | 10,000 | 0 | 0 | loan_id null 0 | 2026-12-23 21:30:45.083 -0800 |
| RAW_EXPENSES | 500 | 0 | 0 | n/a | 2026-12-21 05:31:11.224 -0800 |
| RAW_BUDGETS | 120 | 0 | 0 | department+month duplicates 0 | 2026-12-21 05:29:53.454 -0800 |

Keys are `NULLIF(TRIM(key), '')`, the same canonical key Silver uses.

### AC1: LIMIT 5 non-PII samples (F2)
Customer PII columns (full_name, email, phone, pan_number, date_of_birth) were not selected.

| Table | Sample (ordered by key, LIMIT 5) |
|---|---|
| RAW_CUSTOMERS (customer_id, city, state, segment, credit_score, created_at) | C00001 Giridih, Himachal Pradesh, RETAIL, 325, 2023-12-31; C00002 Ranchi, Sikkim, SME, 550, 2024-12-09; C00003 Berhampur, Uttarakhand, RETAIL, 442, 2024-02-08; C00004 Jamnagar, Rajasthan, RETAIL, 858, 2024-08-25; C00005 Jamnagar, Kerala, RETAIL, 732, 2024-08-27 |
| RAW_LOANS (loan_id, customer_id, type, principal, rate, tenure, start, status) | L00001 C00528 BUSINESS 7675669 13.92 48 2026-05-03 ACTIVE; L00002 C00489 PERSONAL 344884 13.85 24 2025-12-09 ACTIVE; L00003 C00458 BUSINESS 4451390 20.31 36 2024-06-27 ACTIVE; L00004 C00670 PERSONAL 598516 14.39 24 2024-08-01 ACTIVE; L00005 C00315 PERSONAL 1026004 11.4 60 2026-07-25 CLOSED |
| RAW_PAYMENTS (payment_id, loan_id, due, paid, amount_due, amount_paid, status, interest, principal, fee) | P000001 L01067 2025-03-16 2025-03-16 652715.93 652715.93 SUCCESS 86775.88 565940.05 0.0; P000002 L00476 2026-11-27 2026-11-27 53519.03 53519.03 SUCCESS 17873.93 35645.1 0.0; P000003 L00315 2024-08-06 2024-08-06 122231.98 122231.98 SUCCESS 39442.39 82789.59 0.0; P000004 L01793 2026-10-09 2026-10-09 47765.97 38345.87 SUCCESS 8495.57 29850.3 0.0 (partial); P000005 L00232 2026-11-17 2026-11-17 84712.57 84712.57 SUCCESS 24067.8 60644.77 0.0 |
| RAW_EXPENSES (expense_id, department, category, amount, date) | E00001 RISK SALARIES 300145.85 2026-06-26; E00002 RISK CLOUD 337521.5 2026-08-07; E00003 MARKETING TRAVEL 258138.82 2026-10-26; E00004 RISK TRAVEL 18594.91 2026-12-19; E00005 FINANCE SALARIES 238149.08 2026-05-27 |
| RAW_BUDGETS (budget_id, department, month, amount) | B0001 OPERATIONS 2025-05-01 1229055.97; B0002 OPERATIONS 2025-06-01 1648280.69; B0003 OPERATIONS 2025-07-01 453016.99; B0004 OPERATIONS 2025-08-01 2758733.76; B0005 OPERATIONS 2025-09-01 2357724.56 |

### F3: Silver rule sets executed in-session
| Rule set | Fixture rows | Result (key: invalid_reason / disposition) |
|---|---|---|
| CUSTOMERS | 6 | C1 ACCEPTED (email lowercased and trimmed to a@x.com, segment RETAIL); C1 older copy CUSTOMER_ID_DUPLICATE / SUPERSEDED; C2 CREDIT_SCORE_OUT_OF_RANGE; C3 DATE_OF_BIRTH_INVALID; C4 CUSTOMER_SEGMENT_INVALID; C5 FULL_NAME_MISSING; CREDIT_SCORE_INVALID |
| EXPENSES | 6 | E1 ACCEPTED (risk/cloud uppercased); E2 DEPARTMENT_INVALID; E3 CATEGORY_INVALID; E4 AMOUNT_NOT_POSITIVE; E5 EXPENSE_DATE_MISSING; E6 AMOUNT_INVALID; EXPENSE_DATE_INVALID |
| PAYMENTS | 12 | blank key PAYMENT_ID_MISSING; P1, P2 (early, lowercase) ACCEPTED; P3 one ACCEPTED, one PAYMENT_ID_DUPLICATE / SUPERSEDED; P4 LOAN_ID_ORPHAN; P5 DUE_DATE_INVALID; P6 UNSUCCESSFUL_COMPONENT_NONZERO; P7 COMPONENTS_NOT_EQUAL_AMOUNT_PAID; P8 LATE_FEE_ON_TIME_PAYMENT; P9 PAYMENT_STATUS_INVALID; P10 INTEREST_PAID_INVALID |
| BUDGETS | 3 | B2 ACCEPTED; B1 BUDGET_GRAIN_DUPLICATE / SUPERSEDED; B3 BUDGET_MONTH_NOT_MONTH_START |
| LOANS | 2 | L1 ACCEPTED; L2 CUSTOMER_ID_ORPHAN |

The same expected values are asserted in `tests/test_silver_rules.py` (`EXPECTED_CUSTOMERS`, `EXPECTED_EXPENSES`, payment/budget/loan tests). How to reproduce in one session: see How to verify step 6.

### F6: first EVALUATED trust run (run 20261223225031015)
| Table | Freshness | Completeness | Validity | Reconciliation | Duplicates | Score | Band | Critical |
|---|---|---|---|---|---|---|---|---|
| SILVER.BUDGETS | 0.000 | 1.000 | 1.000 | 1.000 | 1.000 | 75.0 | RED | 0 |
| SILVER.CUSTOMERS | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 100.0 | GREEN | 0 |
| SILVER.EXPENSES | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 100.0 | GREEN | 0 |
| SILVER.LOANS | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 100.0 | GREEN | 0 |
| SILVER.PAYMENTS | 1.000 | 1.000 | 1.000 | 1.000 | 1.000 | 100.0 | GREEN | 0 |

Budgets freshness FAIL is genuine, not a defect: `budgets_fresh_for_snapshot` FAIL, reason `LOADED_BEFORE_SNAPSHOT_AS_OF`, RAW_BUDGETS last loaded 2026-12-21 05:29:53.454 -0800, 6.5 seconds before the confirmed `snapshot_as_of` 05:30:00 -0800. Score check: 100 x (0.25 x 0 + 0.25 + 0.20 + 0.20 + 0.10) = 75.0, below 80 = RED. The Builder did not change the human-confirmed value; see Known issues.

## Findings addressed from the previous scorecard
| Finding id | Action taken | Evidence |
|---|---|---|
| F1 (MAJOR) | Rollback section added below: git restore of 03/04/06/07, RAW_PAYMENTS Time Travel recovery with window and statement, AUDIT and GOVERNANCE/AI handling, all non-destructive | Rollback section; Time Travel read returned the 10,000 pre-reload rows |
| F2 (MAJOR) | Collected key-null / duplicate profiles and LIMIT 5 non-PII samples for all 5 Bronze tables in the D1 session | AC1 tables above |
| F3 (MAJOR) | Added customer and expense fixtures and tests; executed all five rule sets in this session | F3 table above: 29 of 29 rows as expected; offline render test PASS |
| F4 (MAJOR) | Closed by D9 (human acceptance of the one-off TRUNCATE). Compliant DELETE + COPY FORCE in one transaction documented in `snowflake/02_bronze.sql` and the Rollback section. No reload | `snowflake/02_bronze.sql` comment; `test_sql_has_no_destructive_table_operations` PASS |
| F5 (MAJOR) | Closed by D10: loop 2 committed locally on `feature/w3-silver-gold-trust` | `git log -1` on the branch; review `git diff main...feature/w3-silver-gold-trust` |
| F6 (MAJOR) | Deployed 05 (D11), re-ran 06, showed one EVALUATED TRUST_SCORES run | F6 table above |
| F7 (MINOR) | Documented INR 0.02 EMI tolerance (compare rounded values) and added a pytest | `docs/data_dictionary.md`; `test_amount_due_within_documented_emi_tolerance` PASS; live 0.02 max |
| F8 (MINOR) | Removed only `payments.csv.gz` from RAW_STAGE (D12) | LIST 6 -> 5 files; REMOVE result `raw_stage/payments.csv.gz removed` |

## Rollback (non-destructive)
No step below uses DROP, TRUNCATE or CREATE OR REPLACE TABLE. Each step needs the human's approval before it is run.

1. **Silver, Gold, AUDIT views and procedure (03, 04, 06, 07).** Restore the previous definitions from git and re-run them; they are all `CREATE OR REPLACE VIEW / PROCEDURE`:
   `git show main:snowflake/03_silver.sql > %TEMP%\03_prev.sql` (same for 04, 06, 07), then run them in number order as SYSADMIN_CHILD / COMPUTE_WH_XS. Note: the main-branch 03 reads only the 7 original payment columns, so it works on the current RAW_PAYMENTS (extra columns are ignored); main-branch 06/07 recreate the old QUALITY_CHECK_RESULTS-based TRUST_SCORES.
2. **BRONZE.RAW_PAYMENTS (T2a reload).** Retention is 1 day (`INFORMATION_SCHEMA.TABLES.RETENTION_TIME = 1`). The TRUNCATE ran at 2026-12-23 21:30:33.543 -0800 (query `01c9472a-030a-a4f1-0002-d30e110524c2`), so Time Travel recovery is possible only until about **2026-12-24 21:30 -0800** (2026-12-25 11:00 IST). After that, the only recovery is regenerating the old 7-column CSV from main's `data/generate_data.py`.
   Recovery, in one transaction, without TRUNCATE:
   ```sql
   BEGIN;
   DELETE FROM METADATA_MIRROR.BRONZE.RAW_PAYMENTS;
   INSERT INTO METADATA_MIRROR.BRONZE.RAW_PAYMENTS
     (payment_id, loan_id, due_date, payment_date, amount_due, amount_paid, payment_method, _source_file, _loaded_at)
   SELECT payment_id, loan_id, due_date, payment_date, amount_due, amount_paid, payment_method, _source_file, _loaded_at
   FROM METADATA_MIRROR.BRONZE.RAW_PAYMENTS BEFORE (STATEMENT => '01c9472a-030a-a4f1-0002-d30e110524c2');
   COMMIT;
   ```
   Check: 10,000 rows, SUM(amount_paid) 1,214,338,277.63. The four added columns (payment_status, interest_paid, principal_paid, late_fee_paid) stay and are NULL; they are harmless to main-branch 03.
3. **Future reloads (D9).** Use `BEGIN; DELETE FROM ...; COPY INTO ... FILES = ('payments.csv') FORCE = TRUE ON_ERROR = ABORT_STATEMENT; COMMIT;` (documented in `snowflake/02_bronze.sql`). FORCE is needed because COPY load metadata keeps the file as already loaded after a DELETE.
4. **New AUDIT tables (QUALITY_RUNS, QUALITY_FAILED_RECORDS, new QUALITY_CHECK_RESULTS columns).** Leave them in place: they are append-only evidence, nothing in main reads them, and the added columns are nullable. To retire evidence, `DELETE ... WHERE run_id = '<run>'` with approval; 90-day retention already applies to QUALITY_FAILED_RECORDS.
5. **GOVERNANCE and AI objects from 05.** Tables were created IF NOT EXISTS and seeded by MERGE. To undo a seed without dropping tables: `DELETE FROM METADATA_MIRROR.AI.AI_CONFIG WHERE config_key = 'snapshot_as_of';` (freshness returns to NOT_EVALUATED on the next run), and similarly delete specific rows from FIELD_GUIDE, LINEAGE_MAP, PRIVACY_CLASSIFICATION or SEMANTIC_DEFINITIONS by key. Main's 05 re-seeds its own rows by MERGE.
6. **Stage.** `payments.csv.gz` is removed and cannot be restored from Snowflake; regenerate it from main's generator and `PUT` it only if a full Phase 1 rollback is approved.
7. **Code.** `git switch main` (or `git revert` the loop commits on the feature branch). Nothing was pushed.

## Known issues and open questions
- **Budgets trust is RED 75.0 under the confirmed snapshot.** RAW_BUDGETS was loaded 6.5 seconds before `snapshot_as_of`. This is the correct result of D6/D11 as written. If the intent was "the Phase 1 load", the human may set `snapshot_as_of` to 2026-12-21 05:29:00 -0800 (or earlier) via MERGE in 05 and re-run 06; the Builder did not change a confirmed value.
- **Time Travel window closes around 2026-12-24 21:30 -0800** for the pre-reload RAW_PAYMENTS rows (retention 1 day). Decide on any rollback before then.
- **Live pytest still skipped** (6 tests; Snowpark not in .venv; no packages installed). Their SQL was executed in the single approved session and matched, see F3.
- **Services and page not run against live Snowflake** (same reason); covered by demo and patched AppTests only.
- **Loan start dates in the regenerated CSV are 3 days later than Bronze** (date.today-relative); only RAW_PAYMENTS was reloaded. Unchanged from loop 1.
- One Builder did Dev 1, Dev 2 and Dev 3 work at the human's request. The Reviewer must be a different chat.

## How to verify (for the reviewer)
1. Read first, in this folder: `brief.md` (scope, Gate 1 approval, decisions D1 to D12, AC1 to AC17, allowed files and Snowflake writes), `status.md` and `scorecard.md` (loop 1). Then `multiagent/AGENTS.md` and `multiagent/templates/rubric.md`. Score against the brief, not against this handover.
2. `git switch feature/w3-silver-gold-trust`; `git diff main...feature/w3-silver-gold-trust --stat`; set `DEMO_MODE=true`; run `.venv\Scripts\python.exe -B -m pytest tests -q -p no:cacheprovider`. Expect 109 passed, 6 skipped.
3. In one session (SYSADMIN_CHILD, secondary roles NONE, COMPUTE_WH_XS): `SELECT table_name, evaluation_status, trust_score, trust_band, critical_failure_count, run_id FROM METADATA_MIRROR.AUDIT.TRUST_SCORES ORDER BY 1;` expect the F6 table (4 GREEN 100.0, budgets RED 75.0, 0 critical, run 20261223225031015 or later).
4. `SELECT check_name, status, reason FROM METADATA_MIRROR.AUDIT.QUALITY_CHECK_RESULTS WHERE run_id = (SELECT MAX(run_id) FROM METADATA_MIRROR.AUDIT.QUALITY_RUNS WHERE status = 'COMPLETED') AND status <> 'PASS';` expect only `budgets_fresh_for_snapshot` FAIL `LOADED_BEFORE_SNAPSHOT_AS_OF`.
5. Independent Silver recompute: `SELECT SUM(interest_paid + late_fee_paid) FROM METADATA_MIRROR.SILVER.PAYMENTS WHERE is_valid AND payment_status = 'SUCCESS';` = `GOLD.FINANCIAL_KPIS.total_revenue` (302,522,694.96).
6. Silver rule sets in the same session, no second connection: in Python run `import sys; sys.path.insert(0, 'tests'); import test_silver_rules as t; print(t.customer_fixture_sql())` (likewise `t.expense_fixture_sql()` and `t.payment_fixture_sql()`), paste each printed SELECT into the session, and compare with `EXPECTED_CUSTOMERS`, `EXPECTED_EXPENSES` and the F3 table.
7. Time Travel proof (read-only, before the window closes): `SELECT COUNT(*), SUM(TRY_TO_NUMBER(amount_paid, 18, 2)) FROM METADATA_MIRROR.BRONZE.RAW_PAYMENTS BEFORE (STATEMENT => '01c9472a-030a-a4f1-0002-d30e110524c2');` expect 10,000 and 1,214,338,277.63.
8. `LIST @METADATA_MIRROR.BRONZE.RAW_STAGE;` expect 5 files, no payments.csv.gz.

## Do not touch
- BRONZE tables and RAW_STAGE (no reload, no further stage changes).
- `multiagent/work/w3-silver-gold-trust/scorecard.md` and the rubric (Reviewer and human only).
- `AI.AI_CONFIG.snapshot_as_of` (human-confirmed, D11) unless the human changes it.
