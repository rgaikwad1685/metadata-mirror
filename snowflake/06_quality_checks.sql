/*
06_quality_checks.sql - data quality checks stored in AUDIT.

CALL METADATA_MIRROR.AUDIT.RUN_QUALITY_CHECKS(); runs every check once and
appends one row per check to QUALITY_CHECK_RESULTS under a new run_id.
Only AUDIT tables are written. Add a new check = add one SELECT to the UNION.
*/
USE SCHEMA METADATA_MIRROR.AUDIT;

CREATE TABLE IF NOT EXISTS QUALITY_CHECK_RESULTS (
  run_id      STRING,         -- sortable timestamp string, latest = MAX(run_id)
  run_at      TIMESTAMP_LTZ,
  check_name  STRING,
  table_name  STRING,
  dimension   STRING,         -- COMPLETENESS / VALIDITY / UNIQUENESS / FRESHNESS
  total_rows  NUMBER,
  failed_rows NUMBER,
  status      STRING          -- PASS / FAIL
);

-- Hours since each Bronze table was last loaded (used by the Data Trust page).
CREATE OR REPLACE VIEW TABLE_FRESHNESS AS
          SELECT 'BRONZE.RAW_CUSTOMERS' AS table_name, MAX(_loaded_at) AS last_loaded_at FROM METADATA_MIRROR.BRONZE.RAW_CUSTOMERS
UNION ALL SELECT 'BRONZE.RAW_LOANS',     MAX(_loaded_at) FROM METADATA_MIRROR.BRONZE.RAW_LOANS
UNION ALL SELECT 'BRONZE.RAW_PAYMENTS',  MAX(_loaded_at) FROM METADATA_MIRROR.BRONZE.RAW_PAYMENTS
UNION ALL SELECT 'BRONZE.RAW_EXPENSES',  MAX(_loaded_at) FROM METADATA_MIRROR.BRONZE.RAW_EXPENSES
UNION ALL SELECT 'BRONZE.RAW_BUDGETS',   MAX(_loaded_at) FROM METADATA_MIRROR.BRONZE.RAW_BUDGETS;

CREATE OR REPLACE PROCEDURE RUN_QUALITY_CHECKS()
RETURNS STRING
LANGUAGE SQL
EXECUTE AS CALLER
AS
$$
DECLARE
  v_run_id STRING DEFAULT TO_VARCHAR(CURRENT_TIMESTAMP(), 'YYYYMMDDHH24MISSFF3');
  v_rows   NUMBER;
BEGIN
  INSERT INTO METADATA_MIRROR.AUDIT.QUALITY_CHECK_RESULTS
  WITH checks AS (
    -- COMPLETENESS
    SELECT 'customer_email_not_null' AS check_name, 'SILVER.CUSTOMERS' AS table_name, 'COMPLETENESS' AS dimension,
           COUNT(*) AS total_rows, COUNT_IF(email IS NULL) AS failed_rows
    FROM METADATA_MIRROR.SILVER.CUSTOMERS
    UNION ALL
    SELECT 'loan_customer_not_null', 'SILVER.LOANS', 'COMPLETENESS', COUNT(*), COUNT_IF(customer_id IS NULL)
    FROM METADATA_MIRROR.SILVER.LOANS
    UNION ALL
    SELECT 'payment_date_not_null', 'SILVER.PAYMENTS', 'COMPLETENESS', COUNT(*), COUNT_IF(payment_date IS NULL)
    FROM METADATA_MIRROR.SILVER.PAYMENTS
    UNION ALL
    SELECT 'expense_department_not_null', 'SILVER.EXPENSES', 'COMPLETENESS', COUNT(*), COUNT_IF(department IS NULL)
    FROM METADATA_MIRROR.SILVER.EXPENSES
    UNION ALL
    SELECT 'budget_month_not_null', 'SILVER.BUDGETS', 'COMPLETENESS', COUNT(*), COUNT_IF(budget_month IS NULL)
    FROM METADATA_MIRROR.SILVER.BUDGETS
    -- VALIDITY
    UNION ALL
    SELECT 'credit_score_in_range', 'SILVER.CUSTOMERS', 'VALIDITY', COUNT(*),
           COUNT_IF(credit_score NOT BETWEEN 300 AND 900 OR credit_score IS NULL)
    FROM METADATA_MIRROR.SILVER.CUSTOMERS
    UNION ALL
    SELECT 'principal_positive', 'SILVER.LOANS', 'VALIDITY', COUNT(*), COUNT_IF(NOT principal_amount > 0 OR principal_amount IS NULL)
    FROM METADATA_MIRROR.SILVER.LOANS
    UNION ALL
    SELECT 'loan_status_valid', 'SILVER.LOANS', 'VALIDITY', COUNT(*),
           COUNT_IF(status NOT IN ('ACTIVE', 'CLOSED', 'DEFAULTED') OR status IS NULL)
    FROM METADATA_MIRROR.SILVER.LOANS
    UNION ALL
    SELECT 'payment_amount_positive', 'SILVER.PAYMENTS', 'VALIDITY', COUNT(*), COUNT_IF(NOT amount_paid > 0 OR amount_paid IS NULL)
    FROM METADATA_MIRROR.SILVER.PAYMENTS
    UNION ALL
    SELECT 'payment_loan_exists', 'SILVER.PAYMENTS', 'VALIDITY', COUNT(*), COUNT_IF(l.loan_id IS NULL)
    FROM METADATA_MIRROR.SILVER.PAYMENTS p LEFT JOIN METADATA_MIRROR.SILVER.LOANS l ON l.loan_id = p.loan_id
    UNION ALL
    SELECT 'expense_amount_positive', 'SILVER.EXPENSES', 'VALIDITY', COUNT(*), COUNT_IF(NOT amount > 0 OR amount IS NULL)
    FROM METADATA_MIRROR.SILVER.EXPENSES
    UNION ALL
    SELECT 'budget_amount_positive', 'SILVER.BUDGETS', 'VALIDITY', COUNT(*), COUNT_IF(NOT budget_amount > 0 OR budget_amount IS NULL)
    FROM METADATA_MIRROR.SILVER.BUDGETS
    -- UNIQUENESS (raw Bronze keys, before Silver dedupes them)
    UNION ALL
    SELECT 'customer_id_unique', 'SILVER.CUSTOMERS', 'UNIQUENESS', COUNT(*), COUNT(*) - COUNT(DISTINCT customer_id)
    FROM METADATA_MIRROR.BRONZE.RAW_CUSTOMERS
    UNION ALL
    SELECT 'loan_id_unique', 'SILVER.LOANS', 'UNIQUENESS', COUNT(*), COUNT(*) - COUNT(DISTINCT loan_id)
    FROM METADATA_MIRROR.BRONZE.RAW_LOANS
    UNION ALL
    SELECT 'payment_id_unique', 'SILVER.PAYMENTS', 'UNIQUENESS', COUNT(*), COUNT(*) - COUNT(DISTINCT payment_id)
    FROM METADATA_MIRROR.BRONZE.RAW_PAYMENTS
    UNION ALL
    SELECT 'expense_id_unique', 'SILVER.EXPENSES', 'UNIQUENESS', COUNT(*), COUNT(*) - COUNT(DISTINCT expense_id)
    FROM METADATA_MIRROR.BRONZE.RAW_EXPENSES
    UNION ALL
    SELECT 'budget_id_unique', 'SILVER.BUDGETS', 'UNIQUENESS', COUNT(*), COUNT(*) - COUNT(DISTINCT budget_id)
    FROM METADATA_MIRROR.BRONZE.RAW_BUDGETS
    -- FRESHNESS: loaded in the last 24 hours (1 = stale)
    UNION ALL
    SELECT 'loaded_last_24h', 'SILVER.' || REPLACE(SPLIT_PART(table_name, '.', 2), 'RAW_', ''), 'FRESHNESS', 1,
           IFF(last_loaded_at >= DATEADD('hour', -24, CURRENT_TIMESTAMP()), 0, 1)
    FROM METADATA_MIRROR.AUDIT.TABLE_FRESHNESS
  )
  SELECT :v_run_id, CURRENT_TIMESTAMP(), check_name, table_name, dimension,
         total_rows, failed_rows, IFF(failed_rows = 0, 'PASS', 'FAIL')
  FROM checks;

  v_rows := SQLROWCOUNT;
  INSERT INTO METADATA_MIRROR.AUDIT.PIPELINE_RUNS (step_name, status, rows_affected, message)
  VALUES ('06_quality_checks', 'SUCCEEDED', :v_rows, 'run_id ' || :v_run_id);
  RETURN 'Ran ' || v_rows || ' checks, run_id ' || v_run_id;
END;
$$;

CALL RUN_QUALITY_CHECKS();
