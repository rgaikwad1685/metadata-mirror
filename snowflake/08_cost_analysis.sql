/*
08_cost_analysis.sql - cost views over SNOWFLAKE.ACCOUNT_USAGE.

These views report CREDITS CONSUMED, not a bill. Billing depends on contract
pricing, storage, data transfer and serverless charges that are not here.

Access (verified 2026-12-31 for SYSADMIN_CHILD, secondary roles NONE):
- QUERY_HISTORY, QUERY_ATTRIBUTION_HISTORY: readable  -> section 1 deploys now.
- WAREHOUSE_METERING_HISTORY: NOT authorized         -> section 2 fails to create
  until an admin grants the SNOWFLAKE database role USAGE_VIEWER (or IMPORTED
  PRIVILEGES) to the role that owns these views. Do not grant from this script.
Latency (Snowflake docs): QUERY_HISTORY up to 45 min, WAREHOUSE_METERING_HISTORY
up to 3 h, QUERY_ATTRIBUTION_HISTORY up to 8 h. Nothing here is simulated.
*/
USE SCHEMA METADATA_MIRROR.AUDIT;

-------------------------------------------------------------------------------
-- Section 1: query-attributed credits (QUERY_ATTRIBUTION_HISTORY + QUERY_HISTORY)
-- credits_attributed_compute excludes warehouse idle time, cloud services and
-- serverless features; queries of about 100 ms or less are not attributed.
-------------------------------------------------------------------------------
CREATE OR REPLACE VIEW V_QUERY_CREDITS_DAILY COMMENT = 'Query-attributed warehouse credits per day; excludes idle time' AS
SELECT TO_DATE(start_time)                                AS usage_date,
       warehouse_name,
       SUM(credits_attributed_compute)                    AS attributed_credits,
       SUM(COALESCE(credits_used_query_acceleration, 0))  AS query_acceleration_credits,
       COUNT(*)                                           AS attributed_queries
FROM SNOWFLAKE.ACCOUNT_USAGE.QUERY_ATTRIBUTION_HISTORY
WHERE start_time >= DATEADD('day', -90, CURRENT_DATE())
GROUP BY usage_date, warehouse_name;

CREATE OR REPLACE VIEW V_EXPENSIVE_QUERIES COMMENT = 'Last 7 days, ranked by attributed credits' AS
SELECT a.query_id,
       a.warehouse_name,
       q.warehouse_size,
       a.user_name,
       q.role_name,
       a.credits_attributed_compute                         AS attributed_credits,
       COALESCE(a.credits_used_query_acceleration, 0)       AS query_acceleration_credits,
       q.total_elapsed_time / 1000                          AS total_elapsed_sec,
       q.bytes_scanned,
       q.partitions_scanned,
       q.partitions_total,
       q.bytes_spilled_to_local_storage + q.bytes_spilled_to_remote_storage AS bytes_spilled,
       LEFT(q.query_text, 200)                              AS query_preview,
       a.start_time
FROM SNOWFLAKE.ACCOUNT_USAGE.QUERY_ATTRIBUTION_HISTORY a
LEFT JOIN SNOWFLAKE.ACCOUNT_USAGE.QUERY_HISTORY q
  ON q.query_id = a.query_id
 AND q.start_time >= DATEADD('day', -8, CURRENT_TIMESTAMP())
WHERE a.start_time >= DATEADD('day', -7, CURRENT_TIMESTAMP());

-- Latest row per source, so the app can say "delayed" instead of showing old data as current.
CREATE OR REPLACE VIEW V_USAGE_FRESHNESS AS
          SELECT 'QUERY_ATTRIBUTION_HISTORY' AS source_view, MAX(start_time) AS latest_start_time, 8 * 60 AS documented_latency_min
          FROM SNOWFLAKE.ACCOUNT_USAGE.QUERY_ATTRIBUTION_HISTORY WHERE start_time >= DATEADD('day', -3, CURRENT_TIMESTAMP())
UNION ALL SELECT 'QUERY_HISTORY', MAX(start_time), 45
          FROM SNOWFLAKE.ACCOUNT_USAGE.QUERY_HISTORY WHERE start_time >= DATEADD('day', -3, CURRENT_TIMESTAMP());

-------------------------------------------------------------------------------
-- Section 2: metered warehouse credits and idle time (WAREHOUSE_METERING_HISTORY)
-- REQUIRES USAGE_VIEWER. Expected to fail with "does not exist or not authorized"
-- for SYSADMIN_CHILD today; the app then shows "unavailable", never a number.
-------------------------------------------------------------------------------
CREATE OR REPLACE VIEW V_WAREHOUSE_CREDITS_DAILY COMMENT = 'Metered warehouse credits per day (consumption, not billing)' AS
SELECT TO_DATE(start_time)                       AS usage_date,
       warehouse_name,
       SUM(credits_used)                         AS credits_used,
       SUM(credits_used_compute)                 AS credits_compute,
       SUM(credits_used_cloud_services)          AS credits_cloud_services,
       SUM(credits_attributed_compute_queries)   AS credits_attributed_queries,
       -- Idle = compute metered for the warehouse but not attributed to any query.
       SUM(credits_used_compute) - SUM(credits_attributed_compute_queries) AS credits_idle
FROM SNOWFLAKE.ACCOUNT_USAGE.WAREHOUSE_METERING_HISTORY
WHERE start_time >= DATEADD('day', -90, CURRENT_DATE())
GROUP BY usage_date, warehouse_name;

CREATE OR REPLACE VIEW V_CORTEX_CREDITS_DAILY AS
SELECT usage_date, service_type, SUM(credits_used) AS credits_used
FROM SNOWFLAKE.ACCOUNT_USAGE.METERING_DAILY_HISTORY
WHERE usage_date >= DATEADD('day', -90, CURRENT_DATE())
GROUP BY usage_date, service_type;
-- TODO: confirm which service_type values cover Cortex AI in your account.
