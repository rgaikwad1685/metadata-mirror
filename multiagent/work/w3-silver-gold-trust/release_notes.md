# Release notes: w3-silver-gold-trust

- Release agent run: 2026-12-24 13:11 (local, UTC+05:30)
- Branch: feature/w3-silver-gold-trust (merged to main as 61dc9d6 via PR #2; previous main 2ac6b1d)
- PR: https://github.com/rgaikwad1685/metadata-mirror/pull/2
- Scorecard that passed the gate: loop 2, score 10/10

## What changes
| File or Snowflake object | Change |
|---|---|
| data/generate_data.py | altered: reducing-balance EMI, INR 500 late fee, SUCCESS/FAILED/REVERSED status, fee-interest-principal waterfall |
| snowflake/02_bronze.sql; METADATA_MIRROR.BRONZE.RAW_PAYMENTS | altered: 4 columns added (ADD COLUMN IF NOT EXISTS), explicit COPY list from payments.csv; one approved reload (D2, D9) |
| snowflake/03_silver.sql; METADATA_MIRROR.SILVER.CUSTOMERS, LOANS, PAYMENTS, EXPENSES, BUDGETS | altered views: every row kept, typed, flagged (is_valid, invalid_reason, record_disposition, rule_version, _source_file) |
| snowflake/04_gold.sql; METADATA_MIRROR.GOLD.DIM_CUSTOMER, FACT_LOAN, FACT_PAYMENT, LOAN_PORTFOLIO_SUMMARY, MONTHLY_COLLECTIONS, BUDGET_VS_ACTUAL, FINANCIAL_KPIS | altered views: valid rows only, SUCCESS-only collections by receipt month, total_revenue KPI |
| METADATA_MIRROR.GOLD.MONTHLY_REVENUE, BUDGET_VS_ACTUAL_MONTHLY | new views |
| snowflake/05_metadata.sql; METADATA_MIRROR.GOVERNANCE.FIELD_GUIDE, LINEAGE_MAP, PRIVACY_CLASSIFICATION | altered: new rows by MERGE (tables IF NOT EXISTS) |
| METADATA_MIRROR.AI.AI_CONFIG, SEMANTIC_DEFINITIONS | new tables (IF NOT EXISTS), seeded by MERGE; snapshot_as_of = 2026-12-21 05:30:00 -0800 (D11) |
| snowflake/06_quality_checks.sql; METADATA_MIRROR.AUDIT.QUALITY_CHECK_RESULTS | altered: 5 nullable columns (ADD COLUMN IF NOT EXISTS) |
| METADATA_MIRROR.AUDIT.QUALITY_RUNS, QUALITY_FAILED_RECORDS | new tables (no PII, 90-day retention) |
| METADATA_MIRROR.AUDIT.EXPECTED_QUALITY_CHECKS, TABLE_FRESHNESS, SILVER_RULE_FAILURES, RECONCILIATION_GROUPS | new / altered views (31-check manifest) |
| METADATA_MIRROR.AUDIT.RUN_QUALITY_CHECKS() | altered procedure: run status, failed records, retention |
| snowflake/07_trust_score.sql; METADATA_MIRROR.AUDIT.TRUST_SCORES | altered view: 25/25/20/20/10, bands, NOT_EVALUATED, critical count |
| services/finance_service.py, services/trust_service.py | altered: revenue, demo vs UNAVAILABLE vs empty, bound and capped failed-record query |
| pages/3_Data_Trust.py, agents/prompts.py | altered: critical banner, Not evaluated, bands, drill-down; TRUST_PROMPT |
| docs/architecture.md, docs/data_dictionary.md | altered |
| tests/test_data_quality.py, tests/test_financial_metrics.py | altered |
| tests/test_silver_rules.py, tests/test_gold_contract.py, tests/test_data_trust_page.py | new |
| multiagent/work/w3-silver-gold-trust/ (brief, status, handover, scorecard) | new process files |

Release checks: all 22 changed files are on the brief's allowed list (or are feature-folder process files). Scripts 02 to 07 contain no DROP, TRUNCATE or CREATE OR REPLACE TABLE. The only DELETE is the 90-day retention on AUDIT.QUALITY_FAILED_RECORDS inside the procedure. The single TRUNCATE (T2a reload) was run manually, is not in any script, and was accepted under D9. A diff scan found no account identifiers, usernames, passwords or tokens; the only email-like strings are synthetic test fixtures (`a@x.com`).

## Tests that ran
- pytest: `109 passed, 6 skipped in 8.59s` (DEMO_MODE=true, main at 61dc9d6; the 6 skips are opt-in live tests that need Snowpark)
- Reviewer independent checks: see scorecard loop 2 (PASS 10/10, no BLOCKER)

## Deployment (human, after merge)
The Builder already deployed all objects in the approved session (handover loop 2). A re-run is idempotent: tables are IF NOT EXISTS, columns are ADD COLUMN IF NOT EXISTS, views and the procedure are CREATE OR REPLACE, and seeds use MERGE.
1. `git pull` on main
2. Run changed scripts in order as SYSADMIN_CHILD / secondary roles NONE / COMPUTE_WH_XS: `02_bronze.sql`, `03_silver.sql`, `04_gold.sql`, `05_metadata.sql`, `06_quality_checks.sql`, `07_trust_score.sql`. Do not re-run the RAW_PAYMENTS reload: it was already done in T2a. The COPY statements in 02 skip files that are already loaded, because no FORCE is set.
3. `CALL METADATA_MIRROR.AUDIT.RUN_QUALITY_CHECKS();` (06 also calls it at the end)
4. `streamlit run app.py` and open the Data Trust page

## Rollback
1. Code: `git revert -m 1 61dc9d6` on a new branch, then open a PR (human merges).
2. SQL objects: re-run the `snowflake/*.sql` versions from 2ac6b1d (`git show 2ac6b1d:snowflake/03_silver.sql`, likewise 04, 06, 07), in number order. New AUDIT, GOVERNANCE and AI tables stay in place. To undo seeds, delete rows by key (for example `DELETE FROM METADATA_MIRROR.AI.AI_CONFIG WHERE config_key = 'snapshot_as_of';`). Never DROP.
3. RAW_PAYMENTS data: Time Travel `BEFORE (STATEMENT => '01c9472a-030a-a4f1-0002-d30e110524c2')`, using DELETE + INSERT in one transaction (handover loop 2, Rollback step 2). Retention is 1 day, so the window closes at about 2026-12-24 21:30 -0800 (2026-12-25 11:00 IST). Check that it is still open first.

## Open MINOR findings carried forward
- F9: SILVER.BUDGETS is RED 75.0 because RAW_BUDGETS loaded 6.5 s before the confirmed snapshot_as_of. Human decision: keep it, or set snapshot_as_of earlier (for example 05:29:00 -0800) and re-run 06.
- F10: the Time Travel recovery window for the pre-reload RAW_PAYMENTS rows expires at about 2026-12-24 21:30 -0800. Decide on any rollback before then.
- F11: PII is classified on GOLD.DIM_CUSTOMER only; SILVER.CUSTOMERS and BRONZE.RAW_CUSTOMERS have no PRIVACY_CLASSIFICATION rows. Optional, future window.
