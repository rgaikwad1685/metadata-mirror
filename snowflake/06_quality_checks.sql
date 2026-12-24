/*
06_quality_checks.sql - data quality checks stored in AUDIT.

CALL METADATA_MIRROR.AUDIT.RUN_QUALITY_CHECKS(); runs every expected check once under a
new run_id, writes one row per expected check to QUALITY_CHECK_RESULTS, row/period
evidence to QUALITY_FAILED_RECORDS, and marks the run COMPLETED (or FAILED) in QUALITY_RUNS.
Only AUDIT tables are written.

Window 3 contract (brief D4 to D7):
- EXPECTED_QUALITY_CHECKS is the manifest. Every table has all five dimensions:
  COMPLETENESS, VALIDITY, DUPLICATES, FRESHNESS, RECONCILIATION.
- Row-level checks read Silver's is_valid / invalid_reason (rule IDs), so check counts
  equal failed-record counts. Duplicates use Silver's canonical keys.
- Freshness passes when the table's latest Bronze _loaded_at is at or after
  AI.AI_CONFIG snapshot_as_of. Missing config = NOT_EVALUATED, never PASS.
- Reconciliation: Bronze -> Silver row counts exact; Silver -> Gold money per month
  (or department + month) within INR 1.00. Principal, collections, revenue are critical.
- Failed records carry IDs, source file, rule IDs and occurrence count only. No PII.
  Aggregate failures record the period, not invented customer rows. 90-day retention.
- Add a check = add a manifest row and the SELECT that computes it.
*/
USE SCHEMA METADATA_MIRROR.AUDIT;

CREATE TABLE IF NOT EXISTS QUALITY_CHECK_RESULTS (
  run_id      STRING,         -- sortable timestamp string
  run_at      TIMESTAMP_LTZ,
  check_name  STRING,
  table_name  STRING,
  dimension   STRING,         -- COMPLETENESS / VALIDITY / DUPLICATES / FRESHNESS / RECONCILIATION
  total_rows  NUMBER,         -- rows (row checks) or groups (reconciliation) evaluated
  failed_rows NUMBER,
  status      STRING          -- PASS / FAIL / NOT_EVALUATED
);
ALTER TABLE QUALITY_CHECK_RESULTS ADD COLUMN IF NOT EXISTS rule_version STRING;
ALTER TABLE QUALITY_CHECK_RESULTS ADD COLUMN IF NOT EXISTS is_critical BOOLEAN;
ALTER TABLE QUALITY_CHECK_RESULTS ADD COLUMN IF NOT EXISTS expected_value NUMBER(38, 2);
ALTER TABLE QUALITY_CHECK_RESULTS ADD COLUMN IF NOT EXISTS actual_value NUMBER(38, 2);
ALTER TABLE QUALITY_CHECK_RESULTS ADD COLUMN IF NOT EXISTS reason STRING;

CREATE TABLE IF NOT EXISTS QUALITY_RUNS (
  run_id          STRING,
  run_at          TIMESTAMP_LTZ,
  completed_at    TIMESTAMP_LTZ,
  rule_version    STRING,
  status          STRING,       -- STARTED / COMPLETED / FAILED
  snapshot_as_of  TIMESTAMP_LTZ,
  expected_checks NUMBER,
  observed_checks NUMBER,
  message         STRING
);

CREATE TABLE IF NOT EXISTS QUALITY_FAILED_RECORDS (
  run_id           STRING,
  run_at           TIMESTAMP_LTZ,
  check_name       STRING,
  table_name       STRING,
  business_key     STRING,      -- record ID, or the period for aggregate checks
  source_file      STRING,
  reason           STRING,      -- Silver rule IDs, or expected vs actual for aggregates
  occurrence_count NUMBER
);

-- The required-check manifest. Trust compares this with each run's results.
CREATE OR REPLACE VIEW EXPECTED_QUALITY_CHECKS AS
SELECT column1 AS check_name, column2 AS table_name, column3 AS dimension, column4 AS is_critical
FROM VALUES
  ('customers_required_fields_present', 'SILVER.CUSTOMERS', 'COMPLETENESS',   FALSE),
  ('customers_values_valid',            'SILVER.CUSTOMERS', 'VALIDITY',       FALSE),
  ('customers_key_unique',              'SILVER.CUSTOMERS', 'DUPLICATES',     FALSE),
  ('customers_fresh_for_snapshot',      'SILVER.CUSTOMERS', 'FRESHNESS',      FALSE),
  ('customers_row_count_reconciles',    'SILVER.CUSTOMERS', 'RECONCILIATION', FALSE),
  ('customers_gold_count_reconciles',   'SILVER.CUSTOMERS', 'RECONCILIATION', FALSE),
  ('loans_required_fields_present',     'SILVER.LOANS',     'COMPLETENESS',   FALSE),
  ('loans_values_valid',                'SILVER.LOANS',     'VALIDITY',       FALSE),
  ('loans_key_unique',                  'SILVER.LOANS',     'DUPLICATES',     FALSE),
  ('loans_fresh_for_snapshot',          'SILVER.LOANS',     'FRESHNESS',      FALSE),
  ('loans_row_count_reconciles',        'SILVER.LOANS',     'RECONCILIATION', FALSE),
  ('loans_principal_reconciles',        'SILVER.LOANS',     'RECONCILIATION', TRUE),
  ('payments_required_fields_present',  'SILVER.PAYMENTS',  'COMPLETENESS',   FALSE),
  ('payments_values_valid',             'SILVER.PAYMENTS',  'VALIDITY',       FALSE),
  ('payments_key_unique',               'SILVER.PAYMENTS',  'DUPLICATES',     FALSE),
  ('payments_fresh_for_snapshot',       'SILVER.PAYMENTS',  'FRESHNESS',      FALSE),
  ('payments_row_count_reconciles',     'SILVER.PAYMENTS',  'RECONCILIATION', FALSE),
  ('payments_collections_reconcile',    'SILVER.PAYMENTS',  'RECONCILIATION', TRUE),
  ('payments_revenue_reconciles',       'SILVER.PAYMENTS',  'RECONCILIATION', TRUE),
  ('expenses_required_fields_present',  'SILVER.EXPENSES',  'COMPLETENESS',   FALSE),
  ('expenses_values_valid',             'SILVER.EXPENSES',  'VALIDITY',       FALSE),
  ('expenses_key_unique',               'SILVER.EXPENSES',  'DUPLICATES',     FALSE),
  ('expenses_fresh_for_snapshot',       'SILVER.EXPENSES',  'FRESHNESS',      FALSE),
  ('expenses_row_count_reconciles',     'SILVER.EXPENSES',  'RECONCILIATION', FALSE),
  ('expenses_actuals_reconcile',        'SILVER.EXPENSES',  'RECONCILIATION', FALSE),
  ('budgets_required_fields_present',   'SILVER.BUDGETS',   'COMPLETENESS',   FALSE),
  ('budgets_values_valid',              'SILVER.BUDGETS',   'VALIDITY',       FALSE),
  ('budgets_key_unique',                'SILVER.BUDGETS',   'DUPLICATES',     FALSE),
  ('budgets_fresh_for_snapshot',        'SILVER.BUDGETS',   'FRESHNESS',      FALSE),
  ('budgets_row_count_reconciles',      'SILVER.BUDGETS',   'RECONCILIATION', FALSE),
  ('budgets_amounts_reconcile',         'SILVER.BUDGETS',   'RECONCILIATION', FALSE);

-- Latest Bronze load per table (used by freshness and the Data Trust page).
CREATE OR REPLACE VIEW TABLE_FRESHNESS AS
          SELECT 'BRONZE.RAW_CUSTOMERS' AS table_name, 'SILVER.CUSTOMERS' AS silver_table_name, MAX(_loaded_at) AS last_loaded_at FROM METADATA_MIRROR.BRONZE.RAW_CUSTOMERS
UNION ALL SELECT 'BRONZE.RAW_LOANS',     'SILVER.LOANS',     MAX(_loaded_at) FROM METADATA_MIRROR.BRONZE.RAW_LOANS
UNION ALL SELECT 'BRONZE.RAW_PAYMENTS',  'SILVER.PAYMENTS',  MAX(_loaded_at) FROM METADATA_MIRROR.BRONZE.RAW_PAYMENTS
UNION ALL SELECT 'BRONZE.RAW_EXPENSES',  'SILVER.EXPENSES',  MAX(_loaded_at) FROM METADATA_MIRROR.BRONZE.RAW_EXPENSES
UNION ALL SELECT 'BRONZE.RAW_BUDGETS',   'SILVER.BUDGETS',   MAX(_loaded_at) FROM METADATA_MIRROR.BRONZE.RAW_BUDGETS;

-- Every Silver row with its rule failures sorted into the three row-level dimensions.
CREATE OR REPLACE VIEW SILVER_RULE_FAILURES AS
WITH silver_rows AS (
            SELECT 'SILVER.CUSTOMERS' AS table_name, customer_id AS business_key, _source_file AS source_file, invalid_reason FROM METADATA_MIRROR.SILVER.CUSTOMERS
  UNION ALL SELECT 'SILVER.LOANS',     loan_id,     _source_file, invalid_reason FROM METADATA_MIRROR.SILVER.LOANS
  UNION ALL SELECT 'SILVER.PAYMENTS',  payment_id,  _source_file, invalid_reason FROM METADATA_MIRROR.SILVER.PAYMENTS
  UNION ALL SELECT 'SILVER.EXPENSES',  expense_id,  _source_file, invalid_reason FROM METADATA_MIRROR.SILVER.EXPENSES
  UNION ALL SELECT 'SILVER.BUDGETS',   budget_id,   _source_file, invalid_reason FROM METADATA_MIRROR.SILVER.BUDGETS
)
SELECT table_name, business_key, source_file, invalid_reason,
       COALESCE(REGEXP_LIKE(invalid_reason, '.*_MISSING.*'), FALSE)   AS fails_completeness,
       COALESCE(REGEXP_LIKE(invalid_reason, '.*_DUPLICATE.*'), FALSE) AS fails_duplicates,
       -- anything left after removing MISSING / DUPLICATE rules is a validity failure
       COALESCE(REGEXP_LIKE(REGEXP_REPLACE(invalid_reason, '[A-Z_]+_(MISSING|DUPLICATE)(; )?', ''), '.*[A-Z].*'), FALSE) AS fails_validity
FROM silver_rows;

-- Independent reconciliation groups: expected (upstream) vs actual (downstream) per period.
CREATE OR REPLACE VIEW RECONCILIATION_GROUPS AS
WITH row_counts AS (
            SELECT 'customers_row_count_reconciles' AS check_name, (SELECT COUNT(*) FROM METADATA_MIRROR.BRONZE.RAW_CUSTOMERS) AS expected_amount, (SELECT COUNT(*) FROM METADATA_MIRROR.SILVER.CUSTOMERS) AS actual_amount
  UNION ALL SELECT 'loans_row_count_reconciles',    (SELECT COUNT(*) FROM METADATA_MIRROR.BRONZE.RAW_LOANS),    (SELECT COUNT(*) FROM METADATA_MIRROR.SILVER.LOANS)
  UNION ALL SELECT 'payments_row_count_reconciles', (SELECT COUNT(*) FROM METADATA_MIRROR.BRONZE.RAW_PAYMENTS), (SELECT COUNT(*) FROM METADATA_MIRROR.SILVER.PAYMENTS)
  UNION ALL SELECT 'expenses_row_count_reconciles', (SELECT COUNT(*) FROM METADATA_MIRROR.BRONZE.RAW_EXPENSES), (SELECT COUNT(*) FROM METADATA_MIRROR.SILVER.EXPENSES)
  UNION ALL SELECT 'budgets_row_count_reconciles',  (SELECT COUNT(*) FROM METADATA_MIRROR.BRONZE.RAW_BUDGETS),  (SELECT COUNT(*) FROM METADATA_MIRROR.SILVER.BUDGETS)
  UNION ALL SELECT 'customers_gold_count_reconciles', (SELECT COUNT_IF(is_valid) FROM METADATA_MIRROR.SILVER.CUSTOMERS), (SELECT COUNT(*) FROM METADATA_MIRROR.GOLD.DIM_CUSTOMER)
), principal_s AS (
  SELECT TO_VARCHAR(DATE_TRUNC('month', start_date), 'YYYY-MM') AS period, SUM(principal_amount) AS amt
  FROM METADATA_MIRROR.SILVER.LOANS WHERE is_valid GROUP BY 1
), principal_g AS (
  SELECT TO_VARCHAR(DATE_TRUNC('month', start_date), 'YYYY-MM') AS period, SUM(principal_amount) AS amt
  FROM METADATA_MIRROR.GOLD.FACT_LOAN GROUP BY 1
  UNION ALL
  SELECT 'TOTAL_PORTFOLIO', SUM(total_principal) FROM METADATA_MIRROR.GOLD.LOAN_PORTFOLIO_SUMMARY
), collections_s AS (
  SELECT TO_VARCHAR(DATE_TRUNC('month', payment_date), 'YYYY-MM') AS period, SUM(amount_paid) AS amt
  FROM METADATA_MIRROR.SILVER.PAYMENTS WHERE is_valid AND payment_status = 'SUCCESS' GROUP BY 1
), collections_g AS (
  SELECT TO_VARCHAR(payment_month, 'YYYY-MM') AS period, SUM(amount_collected) AS amt
  FROM METADATA_MIRROR.GOLD.MONTHLY_COLLECTIONS WHERE amount_collected <> 0 GROUP BY 1
), revenue_s AS (
  SELECT TO_VARCHAR(DATE_TRUNC('month', payment_date), 'YYYY-MM') AS period, SUM(interest_paid + late_fee_paid) AS amt
  FROM METADATA_MIRROR.SILVER.PAYMENTS WHERE is_valid AND payment_status = 'SUCCESS' GROUP BY 1
), revenue_g AS (
  SELECT TO_VARCHAR(revenue_month, 'YYYY-MM') AS period, SUM(total_revenue) AS amt
  FROM METADATA_MIRROR.GOLD.MONTHLY_REVENUE GROUP BY 1
), expenses_s AS (
  SELECT department || ' ' || TO_VARCHAR(DATE_TRUNC('month', expense_date), 'YYYY-MM') AS period, SUM(amount) AS amt
  FROM METADATA_MIRROR.SILVER.EXPENSES WHERE is_valid GROUP BY 1
), expenses_g AS (
  SELECT department || ' ' || TO_VARCHAR(month, 'YYYY-MM') AS period, SUM(actual_amount) AS amt
  FROM METADATA_MIRROR.GOLD.BUDGET_VS_ACTUAL_MONTHLY WHERE actual_amount IS NOT NULL GROUP BY 1
), budgets_s AS (
  SELECT department || ' ' || TO_VARCHAR(budget_month, 'YYYY-MM') AS period, SUM(budget_amount) AS amt
  FROM METADATA_MIRROR.SILVER.BUDGETS WHERE is_valid GROUP BY 1
), budgets_g AS (
  SELECT department || ' ' || TO_VARCHAR(month, 'YYYY-MM') AS period, SUM(budget_amount) AS amt
  FROM METADATA_MIRROR.GOLD.BUDGET_VS_ACTUAL_MONTHLY WHERE budget_amount IS NOT NULL GROUP BY 1
), money AS (
  SELECT 'loans_principal_reconciles' AS check_name, COALESCE(s.period, g.period) AS period, COALESCE(s.amt, 0) AS expected_amount, COALESCE(g.amt, 0) AS actual_amount
  FROM (SELECT * FROM principal_s UNION ALL SELECT 'TOTAL_PORTFOLIO', SUM(amt) FROM principal_s) s
  FULL OUTER JOIN principal_g g ON g.period = s.period
  UNION ALL
  SELECT 'payments_collections_reconcile', COALESCE(s.period, g.period), COALESCE(s.amt, 0), COALESCE(g.amt, 0)
  FROM collections_s s FULL OUTER JOIN collections_g g ON g.period = s.period
  UNION ALL
  SELECT 'payments_revenue_reconciles', COALESCE(s.period, g.period), COALESCE(s.amt, 0), COALESCE(g.amt, 0)
  FROM revenue_s s FULL OUTER JOIN revenue_g g ON g.period = s.period
  UNION ALL
  SELECT 'expenses_actuals_reconcile', COALESCE(s.period, g.period), COALESCE(s.amt, 0), COALESCE(g.amt, 0)
  FROM expenses_s s FULL OUTER JOIN expenses_g g ON g.period = s.period
  UNION ALL
  SELECT 'budgets_amounts_reconcile', COALESCE(s.period, g.period), COALESCE(s.amt, 0), COALESCE(g.amt, 0)
  FROM budgets_s s FULL OUTER JOIN budgets_g g ON g.period = s.period
)
SELECT check_name, 'ALL' AS period, expected_amount, actual_amount, 0 AS tolerance FROM row_counts
UNION ALL
SELECT check_name, period, expected_amount, actual_amount, 1.00 FROM money;

CREATE OR REPLACE PROCEDURE RUN_QUALITY_CHECKS()
RETURNS STRING
LANGUAGE SQL
EXECUTE AS CALLER
AS
$$
DECLARE
  v_run_id       STRING DEFAULT TO_VARCHAR(CURRENT_TIMESTAMP(), 'YYYYMMDDHH24MISSFF3');
  v_rule_version STRING DEFAULT 'W3-QC-1';
  v_snapshot     TIMESTAMP_LTZ DEFAULT NULL;
  v_expected     NUMBER DEFAULT 0;
  v_rows         NUMBER DEFAULT 0;
BEGIN
  SELECT COUNT(*) INTO :v_expected FROM METADATA_MIRROR.AUDIT.EXPECTED_QUALITY_CHECKS;
  INSERT INTO METADATA_MIRROR.AUDIT.QUALITY_RUNS (run_id, run_at, rule_version, status, expected_checks)
  VALUES (:v_run_id, CURRENT_TIMESTAMP(), :v_rule_version, 'STARTED', :v_expected);

  -- Approved snapshot as-of (D6). Missing table or key leaves it NULL -> freshness NOT_EVALUATED.
  BEGIN
    SELECT MAX(TRY_TO_TIMESTAMP_LTZ(config_value)) INTO :v_snapshot
    FROM METADATA_MIRROR.AI.AI_CONFIG WHERE config_key = 'snapshot_as_of';
  EXCEPTION
    WHEN OTHER THEN v_snapshot := NULL;
  END;

  INSERT INTO METADATA_MIRROR.AUDIT.QUALITY_CHECK_RESULTS
    (run_id, run_at, check_name, table_name, dimension, total_rows, failed_rows, status,
     rule_version, is_critical, expected_value, actual_value, reason)
  WITH row_stats AS (
    SELECT table_name, COUNT(*) AS total_rows,
           COUNT_IF(fails_completeness) AS completeness_failed,
           COUNT_IF(fails_validity)     AS validity_failed,
           COUNT_IF(fails_duplicates)   AS duplicates_failed
    FROM METADATA_MIRROR.AUDIT.SILVER_RULE_FAILURES GROUP BY table_name
  ), row_checks AS (
    SELECT m.check_name, COALESCE(r.total_rows, 0) AS total_rows,
           CASE m.dimension WHEN 'COMPLETENESS' THEN r.completeness_failed
                            WHEN 'VALIDITY'     THEN r.validity_failed
                            ELSE r.duplicates_failed END AS failed_rows,
           NULL::NUMBER AS expected_value, NULL::NUMBER AS actual_value,
           IFF(COALESCE(r.total_rows, 0) = 0, 'TABLE_EMPTY', NULL) AS reason
    FROM METADATA_MIRROR.AUDIT.EXPECTED_QUALITY_CHECKS m
    LEFT JOIN row_stats r ON r.table_name = m.table_name
    WHERE m.dimension IN ('COMPLETENESS', 'VALIDITY', 'DUPLICATES')
  ), fresh_checks AS (
    SELECT m.check_name, 1 AS total_rows,
           IFF(f.last_loaded_at >= :v_snapshot, 0, 1) AS failed_rows,
           NULL::NUMBER AS expected_value,
           DATEDIFF('hour', f.last_loaded_at, CURRENT_TIMESTAMP()) AS actual_value,
           CASE WHEN :v_snapshot IS NULL THEN 'SNAPSHOT_AS_OF_NOT_CONFIGURED'
                WHEN f.last_loaded_at IS NULL THEN 'NO_LOAD_TIMESTAMP'
                WHEN f.last_loaded_at < :v_snapshot THEN 'LOADED_BEFORE_SNAPSHOT_AS_OF'
           END AS reason
    FROM METADATA_MIRROR.AUDIT.EXPECTED_QUALITY_CHECKS m
    LEFT JOIN METADATA_MIRROR.AUDIT.TABLE_FRESHNESS f ON f.silver_table_name = m.table_name
    WHERE m.dimension = 'FRESHNESS'
  ), recon_checks AS (
    SELECT check_name, COUNT(*) AS total_rows,
           COUNT_IF(ABS(expected_amount - actual_amount) > tolerance) AS failed_rows,
           SUM(expected_amount) AS expected_value, SUM(actual_amount) AS actual_value,
           IFF(COUNT_IF(ABS(expected_amount - actual_amount) > tolerance) > 0,
               COUNT_IF(ABS(expected_amount - actual_amount) > tolerance) || ' of ' || COUNT(*) || ' groups outside tolerance', NULL) AS reason
    FROM METADATA_MIRROR.AUDIT.RECONCILIATION_GROUPS GROUP BY check_name
  ), computed AS (
    SELECT * FROM row_checks UNION ALL SELECT * FROM fresh_checks UNION ALL SELECT * FROM recon_checks
  )
  SELECT :v_run_id, CURRENT_TIMESTAMP(), m.check_name, m.table_name, m.dimension,
         c.total_rows, c.failed_rows,
         CASE WHEN c.check_name IS NULL THEN 'NOT_EVALUATED'
              WHEN c.reason IN ('TABLE_EMPTY', 'SNAPSHOT_AS_OF_NOT_CONFIGURED') THEN 'NOT_EVALUATED'
              WHEN c.failed_rows = 0 THEN 'PASS' ELSE 'FAIL' END,
         :v_rule_version, m.is_critical, c.expected_value, c.actual_value,
         IFF(c.check_name IS NULL, 'CHECK_NOT_COMPUTED', c.reason)
  FROM METADATA_MIRROR.AUDIT.EXPECTED_QUALITY_CHECKS m
  LEFT JOIN computed c ON c.check_name = m.check_name;
  v_rows := SQLROWCOUNT;

  -- Row-level evidence: one row per failed key / source file / rule set.
  INSERT INTO METADATA_MIRROR.AUDIT.QUALITY_FAILED_RECORDS
    (run_id, run_at, check_name, table_name, business_key, source_file, reason, occurrence_count)
  SELECT :v_run_id, CURRENT_TIMESTAMP(), m.check_name, f.table_name, f.business_key, f.source_file,
         f.invalid_reason, COUNT(*)
  FROM METADATA_MIRROR.AUDIT.SILVER_RULE_FAILURES f
  JOIN METADATA_MIRROR.AUDIT.EXPECTED_QUALITY_CHECKS m ON m.table_name = f.table_name
   AND ((m.dimension = 'COMPLETENESS' AND f.fails_completeness)
     OR (m.dimension = 'VALIDITY'     AND f.fails_validity)
     OR (m.dimension = 'DUPLICATES'   AND f.fails_duplicates))
  GROUP BY m.check_name, f.table_name, f.business_key, f.source_file, f.invalid_reason;

  -- Aggregate evidence: the period that is out of tolerance, not invented records.
  INSERT INTO METADATA_MIRROR.AUDIT.QUALITY_FAILED_RECORDS
    (run_id, run_at, check_name, table_name, business_key, source_file, reason, occurrence_count)
  SELECT :v_run_id, CURRENT_TIMESTAMP(), g.check_name, m.table_name, g.period, NULL,
         'EXPECTED ' || g.expected_amount || ' ACTUAL ' || g.actual_amount, 1
  FROM METADATA_MIRROR.AUDIT.RECONCILIATION_GROUPS g
  JOIN METADATA_MIRROR.AUDIT.EXPECTED_QUALITY_CHECKS m ON m.check_name = g.check_name
  WHERE ABS(g.expected_amount - g.actual_amount) > g.tolerance;

  -- 90-day retention for failure evidence (D7).
  DELETE FROM METADATA_MIRROR.AUDIT.QUALITY_FAILED_RECORDS
  WHERE run_at < DATEADD('day', -90, CURRENT_TIMESTAMP());

  UPDATE METADATA_MIRROR.AUDIT.QUALITY_RUNS
  SET status = 'COMPLETED', completed_at = CURRENT_TIMESTAMP(), snapshot_as_of = :v_snapshot,
      observed_checks = :v_rows
  WHERE run_id = :v_run_id;

  INSERT INTO METADATA_MIRROR.AUDIT.PIPELINE_RUNS (step_name, status, rows_affected, message)
  VALUES ('06_quality_checks', 'SUCCEEDED', :v_rows, 'run_id ' || :v_run_id);
  RETURN 'Ran ' || v_rows || ' of ' || v_expected || ' checks, run_id ' || v_run_id;
EXCEPTION
  WHEN OTHER THEN
    UPDATE METADATA_MIRROR.AUDIT.QUALITY_RUNS
    SET status = 'FAILED', completed_at = CURRENT_TIMESTAMP(), message = LEFT(:SQLERRM, 500)
    WHERE run_id = :v_run_id;
    INSERT INTO METADATA_MIRROR.AUDIT.PIPELINE_RUNS (step_name, status, message)
    VALUES ('06_quality_checks', 'FAILED', LEFT('run_id ' || :v_run_id || ': ' || :SQLERRM, 500));
    RETURN 'Quality run ' || v_run_id || ' FAILED: ' || SQLERRM;
END;
$$;

CALL RUN_QUALITY_CHECKS();
