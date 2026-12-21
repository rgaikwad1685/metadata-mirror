# Phase 1 Handover: Local Setup and Synthetic Data

- Date: 2026-12-21
- Scope: local Python setup, synthetic data, tests, Streamlit start-up
- Not in scope: Snowflake SQL (nothing was run in Snowflake), GitHub push

## Completed tasks
| Task | Status |
|---|---|
| Inspect project for import errors, missing config, broken references | Done: no import errors; 2 issues fixed (below) |
| Create `.venv` and install dependencies | Done, except `snowflake-snowpark-python` (blocker B1) |
| Generate the five CSVs | Done, counts match |
| Validate datasets | Done; 1 bug found and fixed (future-dated payments) |
| Run pytest | 33 passed |
| Start Streamlit and check all pages and demo views | Done, in demo mode |

## Commands executed
```powershell
py -m venv .venv
.venv\Scripts\python.exe -m pip install --upgrade pip
.venv\Scripts\python.exe -m pip install -r requirements.txt          # failed on snowflake-snowpark-python
.venv\Scripts\python.exe -m pip install "streamlit>=1.40" "pandas>=2.0" "Faker>=25.0" `
    "snowflake-connector-python>=3.10" "python-dotenv>=1.0" "pytest>=8.0"
.venv\Scripts\python.exe data/generate_data.py                       # run twice (before and after the fix)
.venv\Scripts\python.exe -m pytest tests/ -v
.venv\Scripts\python.exe -m streamlit run app.py --server.headless true --server.port 8501
```
Plus temporary validation and `streamlit.testing.v1.AppTest` scripts (deleted afterwards).

## Environment
| Package | Version |
|---|---|
| Python | 3.15.2 (only version installed) |
| streamlit | 1.68.0 |
| pandas | 3.1.2 |
| Faker | 40.83.0 |
| snowflake-connector-python | 5.4.0 |
| python-dotenv | 1.2.4 |
| pytest | 9.2.0 |
| snowflake-snowpark-python | **not installed**: no release supports Python 3.15 |

## Generated datasets (`data/raw/`, git-ignored)
| File | Rows | Columns |
|---|---|---|
| customers.csv | 1,000 | customer_id, full_name, email, phone, pan_number, date_of_birth, city, state, customer_segment, credit_score, created_at |
| loans.csv | 2,000 | loan_id, customer_id, loan_type, principal_amount, interest_rate, tenure_months, start_date, status |
| payments.csv | 10,000 | payment_id, loan_id, due_date, payment_date, amount_due, amount_paid, payment_method |
| expenses.csv | 500 | expense_id, department, category, amount, expense_date, vendor |
| budgets.csv | 120 | budget_id, department, budget_month, budget_amount |

## Validation results
| Check | Result |
|---|---|
| 1. Files exist | All 5 |
| 2. Row counts | All match |
| 3. Column names | Match `docs/data_dictionary.md` |
| 4. Relationships | 0 loans without a customer, 0 payments without a loan, 0 duplicate keys, 0 nulls |
| 5. Payment calculations | `amount_due = principal / tenure` for all 10,000; 0 overpayments; 0 paid before due date; 0 due or paid in the future (after fix) |
| 6. Amounts in INR | Principal 51,138 to 9,997,857 INR; all amounts positive |
| 7. Fully synthetic | Faker `en_IN`, seed 42; PAN values are random `?????####?` strings |

Realistic variation in the data: 1,186 late payments, 478 partial payments,
loan status ACTIVE 1,407 / CLOSED 507 / DEFAULTED 86, credit scores 302 to 900.

**There are no intentionally corrupted records.** The generator never creates
any, so there was nothing to preserve. With clean data, every check in
`snowflake/06_quality_checks.sql` is expected to PASS and every trust score to
be 100. See remaining issue R1.

## Files changed
| File | Change | Why |
|---|---|---|
| `data/generate_data.py` | Payment due dates capped at today and the loan tenure; late payment dates capped at today | Bug: 4,583 of 10,000 payments (46%) were due in the future and 4,613 had future payment dates, inflating collections |
| `tests/test_data_quality.py` | Added `test_no_future_payments` | Regression test for the bug above |
| `pages/1_Overview.py`, `2_Data_Explorer.py`, `3_Data_Trust.py`, `4_Cost_Intelligence.py` | `use_container_width=True` replaced with `width="stretch"` | Deprecation warnings in Streamlit 1.68 |
| `docs/phase1_handover.md` | New | This handover |

`requirements.txt` is unchanged; it still lists Snowpark, which is correct for a supported Python version.

## Test results
```
.venv\Scripts\python.exe -m pytest tests/ -v
33 passed in 1.89s
```
test_agents 9, test_data_quality 15 (including the new regression test), test_financial_metrics 9.

## Streamlit results (demo mode)
- `streamlit run app.py` started; `http://localhost:8501/_stcore/health` returned `ok`.
- AppTest loaded all 5 pages under each of the 3 demo views (15 runs): 0 exceptions, 0 errors.
- Every page shows the warning "Not connected to Snowflake. Showing labeled samples: SYNTHETIC DEMO VALUE - not real data".
- One navigation only (`st.navigation`); the demo view selectbox switches Developer / Analyst / CFO.
- AI Assistant: a question returns the `[Demo mode]` message plus the sample data used, with no errors.
- I did not check the layout by eye in a browser; open the URL to review the visuals.

**Snowflake integration is not verified.** No connection was attempted with real
credentials, and querying needs Snowpark (B1).

## Remaining issues
| Id | Severity | Issue | Suggested action |
|---|---|---|---|
| B1 | Blocker for Phase 2 | `snowflake-snowpark-python` has no build for Python 3.15 (latest supports below 3.15). `run_query()` uses a Snowpark session, so the app can't query Snowflake locally. | Install Python 3.12 or 3.13, recreate `.venv` with `py -3.12 -m venv .venv`, rerun the install. Alternative: switch `run_query()` to `st.connection(...).query()` (connector only). |
| R1 | Major | No intentionally corrupted records, so the Data Trust page can't show failures with real data. | Decide whether to add a small, documented share of bad rows (for example null emails, negative amounts, duplicate payment ids, orphan loan ids) to `generate_data.py`, and adjust tests to expect them. |
| R2 | Minor | Without `.env`, every page run tries `st.connection` and falls back. This works, but adds a short delay. | Set `DEMO_MODE=true` in `.env` for offline demos. |
| R3 | Minor | Phase 1 changes are local only (not committed or pushed, as instructed). | Commit on a branch when ready. |

## Next steps
1. Resolve B1 (Python 3.12 or 3.13).
2. Decide R1; if yes, add the corruption through the agent team (`$finova-orchestrator` brief for B1 data).
3. Create `.env` from `.env.example`.
4. Phase 2: run `snowflake/01` to `08` in order, then connect the app.
