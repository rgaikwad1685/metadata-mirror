/*
07_trust_score.sql - trust score per table from the latest COMPLETED quality run.

Trust score (0-100) = 100 * (0.25 freshness + 0.25 completeness + 0.20 validity
                             + 0.20 reconciliation + 0.10 duplicates)
Each dimension rate = passed required checks / required checks in that dimension (D5).
Keep these weights in sync with TRUST_WEIGHTS in services/trust_service.py.

Rules (brief D5, D6, fixed requirements):
- Required checks come from AUDIT.EXPECTED_QUALITY_CHECKS. Any required check that is
  missing, duplicated, or NOT_EVALUATED in the run makes the table NOT_EVALUATED:
  trust_score and trust_band are NULL and not_evaluated_reasons names the checks.
  No silent reweighting; a missing check is never scored as zero or as a pass.
- An expected table with no completed run (empty history) is NOT_EVALUATED.
- Band from the unrounded score: GREEN >= 95, AMBER >= 80, RED < 80. Display rounds to 1 dp.
- Critical failures are counted and named independently of score, band or evaluation.
*/
USE SCHEMA METADATA_MIRROR.AUDIT;

CREATE OR REPLACE VIEW TRUST_SCORES AS
WITH latest_run AS (
  SELECT run_id, rule_version, snapshot_as_of, completed_at
  FROM QUALITY_RUNS
  WHERE status = 'COMPLETED'
  QUALIFY ROW_NUMBER() OVER (ORDER BY run_id DESC) = 1
), results AS (
  SELECT q.check_name, q.status, q.reason, COUNT(*) OVER (PARTITION BY q.check_name) AS copies
  FROM QUALITY_CHECK_RESULTS q JOIN latest_run r ON r.run_id = q.run_id
), checks AS (
  SELECT m.table_name, m.check_name, m.dimension, m.is_critical,
         CASE WHEN r.check_name IS NULL THEN 'MISSING_RESULT'
              WHEN r.copies > 1 THEN 'DUPLICATE_RESULT'
              WHEN r.status NOT IN ('PASS', 'FAIL') THEN COALESCE(r.status, 'NO_STATUS') || COALESCE(' (' || r.reason || ')', '')
         END AS not_evaluated_reason,
         r.status
  FROM EXPECTED_QUALITY_CHECKS m
  LEFT JOIN (SELECT DISTINCT check_name, status, reason, copies FROM results) r ON r.check_name = m.check_name
), per_table AS (
  -- A dimension with any unevaluated check has no rate (NULL), never 0.
  SELECT table_name,
         IFF(COUNT_IF(dimension = 'FRESHNESS'      AND not_evaluated_reason IS NOT NULL) > 0, NULL,
             COUNT_IF(dimension = 'FRESHNESS'      AND status = 'PASS') / NULLIF(COUNT_IF(dimension = 'FRESHNESS'), 0))      AS freshness,
         IFF(COUNT_IF(dimension = 'COMPLETENESS'   AND not_evaluated_reason IS NOT NULL) > 0, NULL,
             COUNT_IF(dimension = 'COMPLETENESS'   AND status = 'PASS') / NULLIF(COUNT_IF(dimension = 'COMPLETENESS'), 0))   AS completeness,
         IFF(COUNT_IF(dimension = 'VALIDITY'       AND not_evaluated_reason IS NOT NULL) > 0, NULL,
             COUNT_IF(dimension = 'VALIDITY'       AND status = 'PASS') / NULLIF(COUNT_IF(dimension = 'VALIDITY'), 0))       AS validity,
         IFF(COUNT_IF(dimension = 'RECONCILIATION' AND not_evaluated_reason IS NOT NULL) > 0, NULL,
             COUNT_IF(dimension = 'RECONCILIATION' AND status = 'PASS') / NULLIF(COUNT_IF(dimension = 'RECONCILIATION'), 0)) AS reconciliation,
         IFF(COUNT_IF(dimension = 'DUPLICATES'     AND not_evaluated_reason IS NOT NULL) > 0, NULL,
             COUNT_IF(dimension = 'DUPLICATES'     AND status = 'PASS') / NULLIF(COUNT_IF(dimension = 'DUPLICATES'), 0))     AS duplicates,
         COUNT(DISTINCT dimension) AS dimensions_present,
         COUNT_IF(not_evaluated_reason IS NOT NULL) AS not_evaluated_checks,
         LISTAGG(IFF(not_evaluated_reason IS NOT NULL, check_name || ': ' || not_evaluated_reason, NULL), '; ')
           WITHIN GROUP (ORDER BY check_name) AS not_evaluated_reasons,
         COUNT_IF(is_critical AND status = 'FAIL') AS critical_failure_count,
         LISTAGG(IFF(is_critical AND status = 'FAIL', check_name, NULL), '; ')
           WITHIN GROUP (ORDER BY check_name) AS critical_failures
  FROM checks
  GROUP BY table_name
), scored AS (
  SELECT p.*,
         (p.not_evaluated_checks = 0 AND p.dimensions_present = 5) AS is_evaluated,
         100 * (0.25 * p.freshness + 0.25 * p.completeness + 0.20 * p.validity
                + 0.20 * p.reconciliation + 0.10 * p.duplicates) AS raw_score
  FROM per_table p
)
SELECT s.table_name,
       IFF(s.is_evaluated, 'EVALUATED', 'NOT_EVALUATED')            AS evaluation_status,
       ROUND(s.freshness, 3)      AS freshness,
       ROUND(s.completeness, 3)   AS completeness,
       ROUND(s.validity, 3)       AS validity,
       ROUND(s.reconciliation, 3) AS reconciliation,
       ROUND(s.duplicates, 3)     AS duplicates,
       IFF(s.is_evaluated, ROUND(s.raw_score, 1), NULL)             AS trust_score,
       CASE WHEN NOT s.is_evaluated THEN NULL
            WHEN s.raw_score >= 95 THEN 'GREEN'
            WHEN s.raw_score >= 80 THEN 'AMBER'
            ELSE 'RED' END                                          AS trust_band,
       COALESCE(s.not_evaluated_reasons,
                IFF(s.is_evaluated, NULL, 'REQUIRED_DIMENSION_MISSING')) AS not_evaluated_reasons,
       s.critical_failure_count,
       s.critical_failures,
       r.run_id,
       r.rule_version,
       r.snapshot_as_of,
       r.completed_at                                               AS scored_at
FROM scored s
LEFT JOIN latest_run r ON TRUE;
