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
    ('GOLD','FINANCIAL_KPIS','COLLECTION_RATE_PCT','NUMBER','Collected from SUCCESS payments / amount due, percent', NULL),
    ('GOLD','FINANCIAL_KPIS','TOTAL_REVENUE','NUMBER','Successful interest_paid + late_fee_paid, INR. Principal excluded', NULL),
    ('GOLD','FACT_PAYMENT','PAYMENT_STATUS','STRING','SUCCESS, FAILED or REVERSED. Only SUCCESS counts as money received','SUCCESS'),
    ('GOLD','FACT_PAYMENT','AMOUNT_PAID','NUMBER','Amount attempted, INR. Non-zero on FAILED / REVERSED rows; use COLLECTED_AMOUNT', NULL),
    ('GOLD','FACT_PAYMENT','INTEREST_PAID','NUMBER','Interest part of a successful payment (reducing-balance EMI), INR', NULL),
    ('GOLD','FACT_PAYMENT','PRINCIPAL_PAID','NUMBER','Principal part of a successful payment, INR. Never revenue', NULL),
    ('GOLD','FACT_PAYMENT','LATE_FEE_PAID','NUMBER','INR 500 fee on a late successful payment (filled first in the waterfall)', NULL),
    ('GOLD','FACT_PAYMENT','COLLECTED_AMOUNT','NUMBER','AMOUNT_PAID when SUCCESS, else 0', NULL),
    ('GOLD','FACT_PAYMENT','REVENUE_AMOUNT','NUMBER','INTEREST_PAID + LATE_FEE_PAID when SUCCESS, else 0', NULL),
    ('GOLD','MONTHLY_COLLECTIONS','PAYMENT_MONTH','DATE','Due month for AMOUNT_DUE; receipt month for collected amounts', NULL),
    ('GOLD','MONTHLY_REVENUE','TOTAL_REVENUE','NUMBER','Successful interest + late fees by receipt month, INR', NULL),
    ('GOLD','BUDGET_VS_ACTUAL','UNBUDGETED_ACTUAL_AMOUNT','NUMBER','Spend in months with no budget row for the department', NULL),
    ('SILVER','PAYMENTS','IS_VALID','BOOLEAN','TRUE when no Silver rule failed. Gold reads valid rows only','TRUE'),
    ('SILVER','PAYMENTS','INVALID_REASON','STRING','Failed rule IDs separated by "; ". Never contains field values','LOAN_ID_ORPHAN'),
    ('SILVER','PAYMENTS','RECORD_DISPOSITION','STRING','ACCEPTED, INVALID or SUPERSEDED (later copy of a key)','ACCEPTED'),
    ('AUDIT','TRUST_SCORES','TRUST_SCORE','NUMBER','0-100, NULL when NOT_EVALUATED; display rounded to 1 decimal', NULL),
    ('AUDIT','TRUST_SCORES','TRUST_BAND','STRING','GREEN >= 95, AMBER >= 80, RED < 80 on the unrounded score; NULL when NOT_EVALUATED','GREEN'),
    ('AUDIT','TRUST_SCORES','CRITICAL_FAILURE_COUNT','NUMBER','Failed critical reconciliation checks, shown regardless of score or band', NULL),
    ('AUDIT','QUALITY_FAILED_RECORDS','BUSINESS_KEY','STRING','Record ID, or the period for aggregate checks. No PII','P000123'),
    -- Window 4 cost views (08_cost_analysis.sql). All credit columns are credits CONSUMED, not billing.
    ('AUDIT','V_QUERY_CREDITS_DAILY','USAGE_DATE','DATE','Day the queries started (from QUERY_ATTRIBUTION_HISTORY.start_time)', NULL),
    ('AUDIT','V_QUERY_CREDITS_DAILY','WAREHOUSE_NAME','STRING','Warehouse that ran the queries', 'COMPUTE_WH_XS'),
    ('AUDIT','V_QUERY_CREDITS_DAILY','ATTRIBUTED_CREDITS','NUMBER','Query-attributed warehouse compute credits consumed, not billing. Excludes idle time, cloud services and queries of about 100 ms or less', NULL),
    ('AUDIT','V_QUERY_CREDITS_DAILY','QUERY_ACCELERATION_CREDITS','NUMBER','Query acceleration credits consumed by these queries, not billing', NULL),
    ('AUDIT','V_QUERY_CREDITS_DAILY','ATTRIBUTED_QUERIES','NUMBER','Number of queries with attributed credits that day', NULL),
    ('AUDIT','V_EXPENSIVE_QUERIES','QUERY_ID','STRING','Snowflake query ID (last 7 days)', NULL),
    ('AUDIT','V_EXPENSIVE_QUERIES','WAREHOUSE_NAME','STRING','Warehouse that ran the query', NULL),
    ('AUDIT','V_EXPENSIVE_QUERIES','WAREHOUSE_SIZE','STRING','Warehouse size when the query ran (QUERY_HISTORY)', 'X-Small'),
    ('AUDIT','V_EXPENSIVE_QUERIES','USER_NAME','STRING','Snowflake user who ran the query. Not sent to the AI assistant', NULL),
    ('AUDIT','V_EXPENSIVE_QUERIES','ROLE_NAME','STRING','Role the query ran under (QUERY_HISTORY)', NULL),
    ('AUDIT','V_EXPENSIVE_QUERIES','ATTRIBUTED_CREDITS','NUMBER','Warehouse compute credits attributed to this query, consumed not billing; excludes idle time', NULL),
    ('AUDIT','V_EXPENSIVE_QUERIES','QUERY_ACCELERATION_CREDITS','NUMBER','Query acceleration credits used by this query, not billing', NULL),
    ('AUDIT','V_EXPENSIVE_QUERIES','TOTAL_ELAPSED_SEC','NUMBER','Total elapsed time of the query, seconds', NULL),
    ('AUDIT','V_EXPENSIVE_QUERIES','BYTES_SCANNED','NUMBER','Bytes the query scanned', NULL),
    ('AUDIT','V_EXPENSIVE_QUERIES','PARTITIONS_SCANNED','NUMBER','Micro-partitions the query scanned', NULL),
    ('AUDIT','V_EXPENSIVE_QUERIES','PARTITIONS_TOTAL','NUMBER','Micro-partitions in the scanned tables (pruning baseline)', NULL),
    ('AUDIT','V_EXPENSIVE_QUERIES','BYTES_SPILLED','NUMBER','Bytes spilled to local plus remote storage', NULL),
    ('AUDIT','V_EXPENSIVE_QUERIES','QUERY_PREVIEW','STRING','First 200 characters of the query text. Not sent to the AI assistant', NULL),
    ('AUDIT','V_EXPENSIVE_QUERIES','START_TIME','TIMESTAMP_LTZ','When the query started', NULL),
    ('AUDIT','V_USAGE_FRESHNESS','SOURCE_VIEW','STRING','ACCOUNT_USAGE view checked for freshness','QUERY_HISTORY'),
    ('AUDIT','V_USAGE_FRESHNESS','LATEST_START_TIME','TIMESTAMP_LTZ','Newest row in that view (last 3 days); older than documented latency = DELAYED', NULL),
    ('AUDIT','V_USAGE_FRESHNESS','DOCUMENTED_LATENCY_MIN','NUMBER','Snowflake documented latency, minutes: QUERY_HISTORY 45, QUERY_ATTRIBUTION_HISTORY 480','45'),
    ('AUDIT','V_WAREHOUSE_CREDITS_DAILY','USAGE_DATE','DATE','Metering day (WAREHOUSE_METERING_HISTORY; needs USAGE_VIEWER)', NULL),
    ('AUDIT','V_WAREHOUSE_CREDITS_DAILY','WAREHOUSE_NAME','STRING','Metered warehouse', NULL),
    ('AUDIT','V_WAREHOUSE_CREDITS_DAILY','CREDITS_USED','NUMBER','Metered credits consumed (compute plus cloud services), not billing', NULL),
    ('AUDIT','V_WAREHOUSE_CREDITS_DAILY','CREDITS_COMPUTE','NUMBER','Metered warehouse compute credits consumed, including idle time', NULL),
    ('AUDIT','V_WAREHOUSE_CREDITS_DAILY','CREDITS_CLOUD_SERVICES','NUMBER','Metered cloud services credits consumed', NULL),
    ('AUDIT','V_WAREHOUSE_CREDITS_DAILY','CREDITS_ATTRIBUTED_QUERIES','NUMBER','Compute credits attributed to queries (credits_attributed_compute_queries)', NULL),
    ('AUDIT','V_WAREHOUSE_CREDITS_DAILY','CREDITS_IDLE','NUMBER','Idle credits = CREDITS_COMPUTE - CREDITS_ATTRIBUTED_QUERIES (metered but not attributed to any query)', NULL),
    ('AUDIT','V_CORTEX_CREDITS_DAILY','USAGE_DATE','DATE','Metering day (METERING_DAILY_HISTORY; not granted to SYSADMIN_CHILD)', NULL),
    ('AUDIT','V_CORTEX_CREDITS_DAILY','SERVICE_TYPE','STRING','Snowflake service type that consumed credits; Cortex values to be confirmed', NULL),
    ('AUDIT','V_CORTEX_CREDITS_DAILY','CREDITS_USED','NUMBER','Credits consumed by that service type, not billing', NULL)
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
    ('BRONZE.RAW_CUSTOMERS','SILVER.CUSTOMERS','Trim, blank to NULL, TRY casts, rule flags, deterministic dedupe (rows kept)'),
    ('BRONZE.RAW_LOANS','SILVER.LOANS','Trim, blank to NULL, TRY casts, customer FK flag, deterministic dedupe (rows kept)'),
    ('BRONZE.RAW_CUSTOMERS','SILVER.LOANS','Customer key lookup for the CUSTOMER_ID_ORPHAN rule (no columns carried)'),
    ('BRONZE.RAW_PAYMENTS','SILVER.PAYMENTS','TRY casts, days_late, status and component rules, loan FK flag, dedupe (rows kept)'),
    ('BRONZE.RAW_LOANS','SILVER.PAYMENTS','Loan key lookup for the LOAN_ID_ORPHAN rule (no columns carried)'),
    ('BRONZE.RAW_EXPENSES','SILVER.EXPENSES','Trim, blank to NULL, TRY casts, rule flags, deterministic dedupe (rows kept)'),
    ('BRONZE.RAW_BUDGETS','SILVER.BUDGETS','Trim, TRY casts, department + month grain flag, dedupe (rows kept)'),
    ('SILVER.CUSTOMERS','GOLD.DIM_CUSTOMER','Valid rows'),
    ('SILVER.LOANS','GOLD.FACT_LOAN','Valid rows, join customer segment'),
    ('SILVER.CUSTOMERS','GOLD.FACT_LOAN','Join customer segment'),
    ('SILVER.PAYMENTS','GOLD.FACT_PAYMENT','Valid rows, join loan type, collected and revenue amounts'),
    ('SILVER.LOANS','GOLD.FACT_PAYMENT','Join loan type'),
    ('GOLD.FACT_LOAN','GOLD.LOAN_PORTFOLIO_SUMMARY','Group by type, status'),
    ('GOLD.FACT_PAYMENT','GOLD.MONTHLY_COLLECTIONS','Due by due month; SUCCESS collected by receipt month'),
    ('GOLD.FACT_PAYMENT','GOLD.MONTHLY_REVENUE','SUCCESS interest + late fee by receipt month'),
    ('SILVER.BUDGETS','GOLD.BUDGET_VS_ACTUAL_MONTHLY','Valid rows, department + month'),
    ('SILVER.EXPENSES','GOLD.BUDGET_VS_ACTUAL_MONTHLY','Valid rows, department + month'),
    ('GOLD.BUDGET_VS_ACTUAL_MONTHLY','GOLD.BUDGET_VS_ACTUAL','Sum by department over budgeted months'),
    ('GOLD.FACT_LOAN','GOLD.FINANCIAL_KPIS','KPI aggregates'),
    ('GOLD.FACT_PAYMENT','GOLD.FINANCIAL_KPIS','KPI aggregates'),
    ('SILVER.*','AUDIT.QUALITY_CHECK_RESULTS','RUN_QUALITY_CHECKS: rule flags, freshness, reconciliation'),
    ('GOLD.*','AUDIT.QUALITY_CHECK_RESULTS','RUN_QUALITY_CHECKS: Silver to Gold reconciliation'),
    ('AUDIT.QUALITY_CHECK_RESULTS','AUDIT.TRUST_SCORES','Five-dimension weighted check-pass score per table')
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
    ('SILVER','CUSTOMERS','FULL_NAME','PII','Mask outside the risk team'),
    ('SILVER','CUSTOMERS','EMAIL','PII','Mask outside the risk team'),
    ('SILVER','CUSTOMERS','PHONE','PII','Mask outside the risk team'),
    ('SILVER','CUSTOMERS','PAN_NUMBER','PII','Mask always; never send to AI'),
    ('SILVER','CUSTOMERS','DATE_OF_BIRTH','PII','Show age band only'),
    ('BRONZE','RAW_CUSTOMERS','FULL_NAME','PII','Raw landing data; engineers only'),
    ('BRONZE','RAW_CUSTOMERS','EMAIL','PII','Raw landing data; engineers only'),
    ('BRONZE','RAW_CUSTOMERS','PHONE','PII','Raw landing data; engineers only'),
    ('BRONZE','RAW_CUSTOMERS','PAN_NUMBER','PII','Raw landing data; never send to AI'),
    ('BRONZE','RAW_CUSTOMERS','DATE_OF_BIRTH','PII','Raw landing data; engineers only'),
    ('GOLD','DIM_CUSTOMER','CREDIT_SCORE','CONFIDENTIAL','Risk and analytics roles only'),
    ('GOLD','FACT_LOAN','PRINCIPAL_AMOUNT','CONFIDENTIAL','Aggregate in reports'),
    ('GOLD','FINANCIAL_KPIS','TOTAL_DISBURSED','INTERNAL','Internal reporting'),
    ('AUDIT','QUALITY_FAILED_RECORDS','BUSINESS_KEY','INTERNAL','Record IDs only; no PII columns are copied (D7). 90-day retention'),
    ('AUDIT','QUALITY_FAILED_RECORDS','REASON','INTERNAL','Rule IDs or expected vs actual totals; never field values')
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
    ('pii_to_model','false','Never send PII column values to the model'),
    -- D6: freshness passes when a table's latest Bronze _loaded_at is at or after this.
    -- Confirmed by the human (brief D11, 2026-12-24): the original Bronze load time (Phase 1).
    ('snapshot_as_of','2026-12-21 05:30:00 -0800','Approved snapshot as-of timestamp for freshness checks')
  AS s(config_key, config_value, description)
) s ON t.config_key = s.config_key
WHEN NOT MATCHED THEN INSERT (config_key, config_value, description)
  VALUES (s.config_key, s.config_value, s.description);

MERGE INTO SEMANTIC_DEFINITIONS t USING (
  SELECT * FROM VALUES
    ('Collection rate','Amount collected from SUCCESS payments divided by total amount due','GOLD.FINANCIAL_KPIS'),
    ('Revenue','Successful interest payments plus successful late fees. Principal repayments excluded','GOLD.MONTHLY_REVENUE'),
    ('Default rate','Share of loans with status DEFAULTED','GOLD.FINANCIAL_KPIS'),
    ('Trust score','100 x (25% freshness + 25% completeness + 20% validity + 20% reconciliation + 10% duplicates), each the pass rate of required checks. Any missing required check = Not evaluated','AUDIT.TRUST_SCORES'),
    ('Trust band','Green 95 to 100, Amber 80 to below 95, Red below 80, from the unrounded score','AUDIT.TRUST_SCORES'),
    ('Critical failure','A failed principal, collections or revenue reconciliation; always shown, whatever the score','AUDIT.QUALITY_CHECK_RESULTS')
  AS s(term, definition, source_object)
) s ON t.term = s.term
WHEN MATCHED THEN UPDATE SET definition = s.definition, updated_at = CURRENT_TIMESTAMP()
WHEN NOT MATCHED THEN INSERT (term, definition, source_object) VALUES (s.term, s.definition, s.source_object);
