/*
07_trust_score.sql - trust score per table from the latest quality run.

Trust score (0-100) = 30% completeness + 30% validity + 20% uniqueness + 20% freshness,
each as the share of checks in that dimension that passed.
Keep these weights in sync with TRUST_WEIGHTS in services/trust_service.py.
A table with no checks in a dimension scores 0 for it.
*/
USE SCHEMA METADATA_MIRROR.AUDIT;

CREATE OR REPLACE VIEW TRUST_SCORES AS
WITH latest AS (
  SELECT * FROM QUALITY_CHECK_RESULTS
  WHERE run_id = (SELECT MAX(run_id) FROM QUALITY_CHECK_RESULTS)
), rates AS (
  SELECT table_name,
         AVG(IFF(dimension = 'COMPLETENESS', IFF(status = 'PASS', 1, 0), NULL)) AS completeness,
         AVG(IFF(dimension = 'VALIDITY',     IFF(status = 'PASS', 1, 0), NULL)) AS validity,
         AVG(IFF(dimension = 'UNIQUENESS',   IFF(status = 'PASS', 1, 0), NULL)) AS uniqueness,
         AVG(IFF(dimension = 'FRESHNESS',    IFF(status = 'PASS', 1, 0), NULL)) AS freshness,
         MAX(run_at) AS scored_at
  FROM latest
  GROUP BY table_name
)
SELECT table_name,
       ROUND(COALESCE(completeness, 0), 3) AS completeness,
       ROUND(COALESCE(validity, 0), 3)     AS validity,
       ROUND(COALESCE(uniqueness, 0), 3)   AS uniqueness,
       ROUND(COALESCE(freshness, 0), 3)    AS freshness,
       ROUND(100 * (0.30 * COALESCE(completeness, 0) + 0.30 * COALESCE(validity, 0)
                  + 0.20 * COALESCE(uniqueness, 0) + 0.20 * COALESCE(freshness, 0)), 1) AS trust_score,
       scored_at
FROM rates;
