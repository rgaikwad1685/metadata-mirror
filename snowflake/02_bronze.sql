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
  _source_file STRING, _loaded_at TIMESTAMP_LTZ DEFAULT CURRENT_TIMESTAMP()
);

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

COPY INTO RAW_PAYMENTS FROM (
  SELECT $1,$2,$3,$4,$5,$6,$7, METADATA$FILENAME, CURRENT_TIMESTAMP()
  FROM @RAW_STAGE) FILES = ('payments.csv.gz') ON_ERROR = CONTINUE;

COPY INTO RAW_EXPENSES FROM (
  SELECT $1,$2,$3,$4,$5,$6, METADATA$FILENAME, CURRENT_TIMESTAMP()
  FROM @RAW_STAGE) FILES = ('expenses.csv.gz') ON_ERROR = CONTINUE;

COPY INTO RAW_BUDGETS FROM (
  SELECT $1,$2,$3,$4, METADATA$FILENAME, CURRENT_TIMESTAMP()
  FROM @RAW_STAGE) FILES = ('budgets.csv.gz') ON_ERROR = CONTINUE;
-- TODO: if you upload without compression, change the file names to *.csv

INSERT INTO METADATA_MIRROR.AUDIT.PIPELINE_RUNS (step_name, status, message)
VALUES ('02_bronze', 'SUCCEEDED', 'Bronze load finished');
