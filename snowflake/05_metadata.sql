/*
05_metadata.sql - GOVERNANCE (field guide, lineage, privacy) and AI config.
Seed rows use MERGE so re-running updates instead of duplicating.
TODO: fill in the remaining columns of every Gold table.
*/
USE SCHEMA METADATA_MIRROR.GOVERNANCE;

CREATE TABLE IF NOT EXISTS FIELD_GUIDE (
  schema_name STRING, table_name STRING, column_name STRING, data_type STRING,
  business_description STRING, example_value STRING,
  updated_at TIMESTAMP_LTZ DEFAULT CURRENT_TIMESTAMP()
);

CREATE TABLE IF NOT EXISTS LINEAGE_MAP (
  source_object STRING, target_object STRING, transformation STRING,
  updated_at TIMESTAMP_LTZ DEFAULT CURRENT_TIMESTAMP()
);

CREATE TABLE IF NOT EXISTS PRIVACY_CLASSIFICATION (
  schema_name STRING, table_name STRING, column_name STRING,
  privacy_class STRING,  -- PII / CONFIDENTIAL / INTERNAL / PUBLIC
  handling_rule STRING,
  updated_at TIMESTAMP_LTZ DEFAULT CURRENT_TIMESTAMP()
);

MERGE INTO FIELD_GUIDE t USING (
  SELECT * FROM VALUES
    ('GOLD','FACT_LOAN','LOAN_ID','STRING','Unique loan reference','L00001'),
    ('GOLD','FACT_LOAN','PRINCIPAL_AMOUNT','NUMBER','Amount lent to the customer, in INR', NULL),
    ('GOLD','FACT_LOAN','INTEREST_RATE','NUMBER','Annual interest rate, percent', NULL),
    ('GOLD','FACT_LOAN','STATUS','STRING','ACTIVE, CLOSED or DEFAULTED', 'ACTIVE'),
    ('GOLD','DIM_CUSTOMER','CREDIT_SCORE','NUMBER','Bureau-style score from 300 to 900', NULL),
    ('GOLD','FACT_PAYMENT','DAYS_LATE','NUMBER','Days between due date and payment date', NULL),
    ('GOLD','FINANCIAL_KPIS','COLLECTION_RATE_PCT','NUMBER','Amount paid / amount due, percent', NULL)
  AS s(schema_name, table_name, column_name, data_type, business_description, example_value)
) s ON t.schema_name = s.schema_name AND t.table_name = s.table_name AND t.column_name = s.column_name
WHEN MATCHED THEN UPDATE SET business_description = s.business_description, updated_at = CURRENT_TIMESTAMP()
WHEN NOT MATCHED THEN INSERT (schema_name, table_name, column_name, data_type, business_description, example_value)
  VALUES (s.schema_name, s.table_name, s.column_name, s.data_type, s.business_description, s.example_value);

MERGE INTO LINEAGE_MAP t USING (
  SELECT * FROM VALUES
    ('data/raw/customers.csv','BRONZE.RAW_CUSTOMERS','COPY INTO'),
    ('data/raw/loans.csv','BRONZE.RAW_LOANS','COPY INTO'),
    ('data/raw/payments.csv','BRONZE.RAW_PAYMENTS','COPY INTO'),
    ('data/raw/expenses.csv','BRONZE.RAW_EXPENSES','COPY INTO'),
    ('data/raw/budgets.csv','BRONZE.RAW_BUDGETS','COPY INTO'),
    ('BRONZE.RAW_CUSTOMERS','SILVER.CUSTOMERS','Trim, type cast, dedupe'),
    ('BRONZE.RAW_LOANS','SILVER.LOANS','Trim, type cast, dedupe'),
    ('BRONZE.RAW_PAYMENTS','SILVER.PAYMENTS','Type cast, days_late, dedupe'),
    ('BRONZE.RAW_EXPENSES','SILVER.EXPENSES','Trim, type cast, dedupe'),
    ('BRONZE.RAW_BUDGETS','SILVER.BUDGETS','Trim, type cast, dedupe'),
    ('SILVER.CUSTOMERS','GOLD.DIM_CUSTOMER','Select'),
    ('SILVER.LOANS','GOLD.FACT_LOAN','Join customer segment'),
    ('SILVER.CUSTOMERS','GOLD.FACT_LOAN','Join customer segment'),
    ('SILVER.PAYMENTS','GOLD.FACT_PAYMENT','Join loan type'),
    ('SILVER.LOANS','GOLD.FACT_PAYMENT','Join loan type'),
    ('GOLD.FACT_LOAN','GOLD.LOAN_PORTFOLIO_SUMMARY','Group by type, status'),
    ('GOLD.FACT_PAYMENT','GOLD.MONTHLY_COLLECTIONS','Group by month'),
    ('SILVER.BUDGETS','GOLD.BUDGET_VS_ACTUAL','Sum by department'),
    ('SILVER.EXPENSES','GOLD.BUDGET_VS_ACTUAL','Sum by department'),
    ('GOLD.FACT_LOAN','GOLD.FINANCIAL_KPIS','KPI aggregates'),
    ('GOLD.FACT_PAYMENT','GOLD.FINANCIAL_KPIS','KPI aggregates')
  AS s(source_object, target_object, transformation)
) s ON t.source_object = s.source_object AND t.target_object = s.target_object
WHEN MATCHED THEN UPDATE SET transformation = s.transformation, updated_at = CURRENT_TIMESTAMP()
WHEN NOT MATCHED THEN INSERT (source_object, target_object, transformation)
  VALUES (s.source_object, s.target_object, s.transformation);

MERGE INTO PRIVACY_CLASSIFICATION t USING (
  SELECT * FROM VALUES
    ('GOLD','DIM_CUSTOMER','FULL_NAME','PII','Mask outside the risk team'),
    ('GOLD','DIM_CUSTOMER','EMAIL','PII','Mask outside the risk team'),
    ('GOLD','DIM_CUSTOMER','PHONE','PII','Mask outside the risk team'),
    ('GOLD','DIM_CUSTOMER','PAN_NUMBER','PII','Mask always; never send to AI'),
    ('GOLD','DIM_CUSTOMER','DATE_OF_BIRTH','PII','Show age band only'),
    ('GOLD','DIM_CUSTOMER','CREDIT_SCORE','CONFIDENTIAL','Risk and analytics roles only'),
    ('GOLD','FACT_LOAN','PRINCIPAL_AMOUNT','CONFIDENTIAL','Aggregate in reports'),
    ('GOLD','FINANCIAL_KPIS','TOTAL_DISBURSED','INTERNAL','Internal reporting')
  AS s(schema_name, table_name, column_name, privacy_class, handling_rule)
) s ON t.schema_name = s.schema_name AND t.table_name = s.table_name AND t.column_name = s.column_name
WHEN MATCHED THEN UPDATE SET privacy_class = s.privacy_class, handling_rule = s.handling_rule, updated_at = CURRENT_TIMESTAMP()
WHEN NOT MATCHED THEN INSERT (schema_name, table_name, column_name, privacy_class, handling_rule)
  VALUES (s.schema_name, s.table_name, s.column_name, s.privacy_class, s.handling_rule);

-- TODO: apply masking policies to the PII columns above (needs a role with
-- CREATE MASKING POLICY).

-------------------------------------------------------------------------------
-- AI schema: approved configuration and semantic definitions
-------------------------------------------------------------------------------
USE SCHEMA METADATA_MIRROR.AI;

CREATE TABLE IF NOT EXISTS AI_CONFIG (
  config_key STRING, config_value STRING, description STRING,
  updated_at TIMESTAMP_LTZ DEFAULT CURRENT_TIMESTAMP()
);

CREATE TABLE IF NOT EXISTS SEMANTIC_DEFINITIONS (
  term STRING, definition STRING, source_object STRING,
  updated_at TIMESTAMP_LTZ DEFAULT CURRENT_TIMESTAMP()
);

MERGE INTO AI_CONFIG t USING (
  SELECT * FROM VALUES
    ('cortex_model','mistral-large2','Model for SNOWFLAKE.CORTEX.COMPLETE'),
    ('max_rows_per_table','25','Rows of each query result sent to the model'),
    ('pii_to_model','false','Never send PII column values to the model')
  AS s(config_key, config_value, description)
) s ON t.config_key = s.config_key
WHEN NOT MATCHED THEN INSERT (config_key, config_value, description)
  VALUES (s.config_key, s.config_value, s.description);

MERGE INTO SEMANTIC_DEFINITIONS t USING (
  SELECT * FROM VALUES
    ('Collection rate','Total amount paid divided by total amount due','GOLD.FINANCIAL_KPIS'),
    ('Default rate','Share of loans with status DEFAULTED','GOLD.FINANCIAL_KPIS'),
    ('Trust score','Weighted pass rate of completeness, validity, uniqueness, freshness','AUDIT.TRUST_SCORES')
  AS s(term, definition, source_object)
) s ON t.term = s.term
WHEN MATCHED THEN UPDATE SET definition = s.definition, updated_at = CURRENT_TIMESTAMP()
WHEN NOT MATCHED THEN INSERT (term, definition, source_object) VALUES (s.term, s.definition, s.source_object);
