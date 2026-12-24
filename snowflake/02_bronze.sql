/*
02_bronze.sql - raw tables and load from stage.

Upload the CSVs first (from the project root), e.g. with the Snowflake CLI:
  snow stage copy data/raw/ @METADATA_MIRROR.BRONZE.RAW_STAGE --overwrite
or in a SQL client:
  PUT file://data/raw/*.csv @METADATA_MIRROR.BRONZE.RAW_STAGE AUTO_COMPRESS=TRUE;

Bronze keeps every value as STRING so bad rows still land; Silver types them.
*/
USE SCHEMA METADATA_MIRROR.BRONZE;

CREATE TABLE IF NOT EXISTS RAW_CUSTOMERS (
  customer_id STRING, full_name STRING, email STRING, phone STRING, pan_number STRING,
  date_of_birth STRING, city STRING, state STRING, customer_segment STRING,
  credit_score STRING, created_at STRING,
  _source_file STRING, _loaded_at TIMESTAMP_LTZ DEFAULT CURRENT_TIMESTAMP()
);

CREATE TABLE IF NOT EXISTS RAW_LOANS (
  loan_id STRING, customer_id STRING, loan_type STRING, principal_amount STRING,
  interest_rate STRING, tenure_months STRING, start_date STRING, status STRING,
  _source_file STRING, _loaded_at TIMESTAMP_LTZ DEFAULT CURRENT_TIMESTAMP()
);

CREATE TABLE IF NOT EXISTS RAW_PAYMENTS (
  payment_id STRING, loan_id STRING, due_date STRING, payment_date STRING,
  amount_due STRING, amount_paid STRING, payment_method STRING,
  _source_file STRING, _loaded_at TIMESTAMP_LTZ DEFAULT CURRENT_TIMESTAMP(),
  payment_status STRING, interest_paid STRING, principal_paid STRING, late_fee_paid STRING
);

-- Window 3 (D2): payment outcome and paid components. Idempotent for tables created earlier.
ALTER TABLE RAW_PAYMENTS ADD COLUMN IF NOT EXISTS payment_status STRING;
ALTER TABLE RAW_PAYMENTS ADD COLUMN IF NOT EXISTS interest_paid STRING;
ALTER TABLE RAW_PAYMENTS ADD COLUMN IF NOT EXISTS principal_paid STRING;
ALTER TABLE RAW_PAYMENTS ADD COLUMN IF NOT EXISTS late_fee_paid STRING;

CREATE TABLE IF NOT EXISTS RAW_EXPENSES (
  expense_id STRING, department STRING, category STRING, amount STRING,
  expense_date STRING, vendor STRING,
  _source_file STRING, _loaded_at TIMESTAMP_LTZ DEFAULT CURRENT_TIMESTAMP()
);

CREATE TABLE IF NOT EXISTS RAW_BUDGETS (
  budget_id STRING, department STRING, budget_month STRING, budget_amount STRING,
  _source_file STRING, _loaded_at TIMESTAMP_LTZ DEFAULT CURRENT_TIMESTAMP()
);

-- COPY skips files already loaded, so re-running does not duplicate rows.
COPY INTO RAW_CUSTOMERS FROM (
  SELECT $1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11, METADATA$FILENAME, CURRENT_TIMESTAMP()
  FROM @RAW_STAGE) FILES = ('customers.csv.gz') ON_ERROR = CONTINUE;

COPY INTO RAW_LOANS FROM (
  SELECT $1,$2,$3,$4,$5,$6,$7,$8, METADATA$FILENAME, CURRENT_TIMESTAMP()
  FROM @RAW_STAGE) FILES = ('loans.csv.gz') ON_ERROR = CONTINUE;

COPY INTO RAW_PAYMENTS (
  payment_id, loan_id, due_date, payment_date, amount_due, amount_paid, payment_method,
  payment_status, interest_paid, principal_paid, late_fee_paid, _source_file, _loaded_at
) FROM (
  SELECT $1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11, METADATA$FILENAME, CURRENT_TIMESTAMP()
  FROM @RAW_STAGE) FILES = ('payments.csv') ON_ERROR = CONTINUE;
-- Window 3: payments.csv (11 columns) is uploaded uncompressed; the older 7-column
-- payments.csv.gz was removed from the stage (brief D12).
--
-- Reloading a table that already has rows (brief D9). TRUNCATE is forbidden; use
-- DELETE + COPY with FORCE in one transaction, so a failed COPY rolls the DELETE back:
--   BEGIN;
--   DELETE FROM RAW_PAYMENTS;
--   COPY INTO RAW_PAYMENTS (...same column list...) FROM (SELECT ... FROM @RAW_STAGE)
--     FILES = ('payments.csv') FORCE = TRUE ON_ERROR = ABORT_STATEMENT;
--   COMMIT;
-- Only with explicit human approval; not run by this script.

COPY INTO RAW_EXPENSES FROM (
  SELECT $1,$2,$3,$4,$5,$6, METADATA$FILENAME, CURRENT_TIMESTAMP()
  FROM @RAW_STAGE) FILES = ('expenses.csv.gz') ON_ERROR = CONTINUE;

COPY INTO RAW_BUDGETS FROM (
  SELECT $1,$2,$3,$4, METADATA$FILENAME, CURRENT_TIMESTAMP()
  FROM @RAW_STAGE) FILES = ('budgets.csv.gz') ON_ERROR = CONTINUE;
-- TODO: if you upload without compression, change the file names to *.csv

INSERT INTO METADATA_MIRROR.AUDIT.PIPELINE_RUNS (step_name, status, message)
VALUES ('02_bronze', 'SUCCEEDED', 'Bronze load finished');
