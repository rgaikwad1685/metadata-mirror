/*
01_setup.sql - database, schemas, file format and stage.
Non-destructive: everything uses IF NOT EXISTS. Uses an EXISTING warehouse
(no warehouse is created). Run as a role that can create databases.
*/
-- TODO: set your role and warehouse
-- USE ROLE <your_role>;
-- USE WAREHOUSE <your_warehouse>;

CREATE DATABASE IF NOT EXISTS METADATA_MIRROR
  COMMENT = 'Finova: Financial Data Trust & Cost Intelligence (synthetic data)';

CREATE SCHEMA IF NOT EXISTS METADATA_MIRROR.BRONZE     COMMENT = 'Raw CSV data, all columns as loaded';
CREATE SCHEMA IF NOT EXISTS METADATA_MIRROR.SILVER     COMMENT = 'Cleaned, typed, validated records';
CREATE SCHEMA IF NOT EXISTS METADATA_MIRROR.GOLD       COMMENT = 'Business-ready financial tables and metrics';
CREATE SCHEMA IF NOT EXISTS METADATA_MIRROR.GOVERNANCE COMMENT = 'Field guide, lineage, privacy classifications';
CREATE SCHEMA IF NOT EXISTS METADATA_MIRROR.AI         COMMENT = 'Approved AI configuration and semantic definitions';
CREATE SCHEMA IF NOT EXISTS METADATA_MIRROR.AUDIT      COMMENT = 'Pipeline runs, quality results, trust scores, cost views';

CREATE FILE FORMAT IF NOT EXISTS METADATA_MIRROR.BRONZE.CSV_FORMAT
  TYPE = CSV
  SKIP_HEADER = 1
  FIELD_OPTIONALLY_ENCLOSED_BY = '"'
  NULL_IF = ('', 'NULL')
  EMPTY_FIELD_AS_NULL = TRUE;

CREATE STAGE IF NOT EXISTS METADATA_MIRROR.BRONZE.RAW_STAGE
  FILE_FORMAT = METADATA_MIRROR.BRONZE.CSV_FORMAT
  COMMENT = 'Upload data/raw/*.csv here';

CREATE TABLE IF NOT EXISTS METADATA_MIRROR.AUDIT.PIPELINE_RUNS (
  run_id        STRING DEFAULT UUID_STRING(),
  step_name     STRING,
  status        STRING,      -- STARTED / SUCCEEDED / FAILED
  rows_affected NUMBER,
  message       STRING,
  run_at        TIMESTAMP_LTZ DEFAULT CURRENT_TIMESTAMP()
);
