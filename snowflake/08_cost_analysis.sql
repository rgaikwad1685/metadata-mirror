/*
08_cost_analysis.sql - cost views over SNOWFLAKE.ACCOUNT_USAGE.

Needs IMPORTED PRIVILEGES on the SNOWFLAKE database (or the USAGE_VIEWER
database role) for the role that OWNS these views. ACCOUNT_USAGE lags by up
to a few hours. These views show real account usage; nothing is simulated.
*/
USE SCHEMA METADATA_MIRROR.AUDIT;

CREATE OR REPLACE VIEW V_WAREHOUSE_CREDITS_DAILY AS
SELECT TO_DATE(start_time)              AS usage_date,
       warehouse_name,
       SUM(credits_used)                AS credits_used,
       SUM(credits_used_compute)        AS credits_compute,
       SUM(credits_used_cloud_services) AS credits_cloud_services
FROM SNOWFLAKE.ACCOUNT_USAGE.WAREHOUSE_METERING_HISTORY
WHERE start_time >= DATEADD('day', -90, CURRENT_DATE())
GROUP BY usage_date, warehouse_name;

CREATE OR REPLACE VIEW V_EXPENSIVE_QUERIES AS
SELECT query_id, warehouse_name, user_name, role_name,
       total_elapsed_time / 1000 AS total_elapsed_sec,
       bytes_scanned,
       LEFT(query_text, 200)     AS query_preview,
       start_time
FROM SNOWFLAKE.ACCOUNT_USAGE.QUERY_HISTORY
WHERE start_time >= DATEADD('day', -7, CURRENT_TIMESTAMP())
  AND warehouse_name IS NOT NULL
  AND execution_status = 'SUCCESS';

CREATE OR REPLACE VIEW V_CORTEX_CREDITS_DAILY AS
SELECT usage_date, service_type, SUM(credits_used) AS credits_used
FROM SNOWFLAKE.ACCOUNT_USAGE.METERING_DAILY_HISTORY
WHERE usage_date >= DATEADD('day', -90, CURRENT_DATE())
GROUP BY usage_date, service_type;
-- TODO: confirm which service_type values cover Cortex AI in your account.
