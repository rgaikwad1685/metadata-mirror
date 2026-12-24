"""Data quality results and trust scores (AUDIT schema).

The pure functions here mirror snowflake/07_trust_score.sql exactly; keep them in sync.
Fallbacks: not connected -> labeled demo data with the live schema; connected but the
query failed -> empty frame labeled UNAVAILABLE (never demo numbers presented as live).
"""
import math

import pandas as pd

from services.snowflake_connection import is_connected, run_query
from utils.helpers import DEMO_LABEL

AUDIT = "METADATA_MIRROR.AUDIT"
UNAVAILABLE_LABEL = "LIVE DATA UNAVAILABLE - query failed"
MAX_FAILED_RECORDS = 500

# How much each quality dimension counts toward the trust score. Must sum to 1.
TRUST_WEIGHTS = {
    "FRESHNESS": 0.25,
    "COMPLETENESS": 0.25,
    "VALIDITY": 0.20,
    "RECONCILIATION": 0.20,
    "DUPLICATES": 0.10,
}
# Lower bound (inclusive) of each band, checked on the unrounded score.
BANDS = [("GREEN", 95.0), ("AMBER", 80.0), ("RED", float("-inf"))]


def calculate_trust_score(dimension_pass_rates: dict) -> float | None:
    """Unrounded 0-100 score, or None when any required dimension has no rate.

    A missing dimension is Not evaluated, never zero and never a pass. Rates outside
    [0, 1] or non-finite are rejected.
    """
    rates = {}
    for dim in TRUST_WEIGHTS:
        value = dimension_pass_rates.get(dim)
        if value is None:
            return None
        value = float(value)
        if not math.isfinite(value) or not 0.0 <= value <= 1.0:
            raise ValueError(f"{dim} rate must be in [0, 1], got {value}")
        rates[dim] = value
    return 100 * sum(TRUST_WEIGHTS[d] * rates[d] for d in TRUST_WEIGHTS)


def trust_band(score: float | None) -> str | None:
    """GREEN 95-100, AMBER 80 to below 95, RED below 80; None when not evaluated."""
    if score is None:
        return None
    return next(name for name, floor in BANDS if score >= floor)


def evaluate_table(expected: list[dict], results: list[dict]) -> dict:
    """Score one table from its required checks and one run's results (mirrors 07).

    expected: [{check_name, dimension, is_critical}], results: [{check_name, status}].
    """
    by_name: dict[str, list[str]] = {}
    for r in results:
        by_name.setdefault(r["check_name"], []).append(r["status"])
    reasons, critical, dims = [], [], {}
    for check in sorted(expected, key=lambda c: c["check_name"]):
        statuses = by_name.get(check["check_name"], [])
        reason = ("MISSING_RESULT" if not statuses else "DUPLICATE_RESULT" if len(statuses) > 1
                  else None if statuses[0] in ("PASS", "FAIL") else statuses[0])
        if reason:
            reasons.append(f"{check['check_name']}: {reason}")
        if check.get("is_critical") and statuses == ["FAIL"]:
            critical.append(check["check_name"])
        dims.setdefault(check["dimension"], []).append((reason, statuses[0] if statuses else None))
    rates = {d: (None if any(reason for reason, _ in rows)
                 else sum(status == "PASS" for _, status in rows) / len(rows))
             for d, rows in dims.items()}
    evaluated = not reasons and set(rates) == set(TRUST_WEIGHTS)
    score = calculate_trust_score(rates) if evaluated else None
    if not evaluated and not reasons:
        reasons = ["REQUIRED_DIMENSION_MISSING"]
    return {
        "evaluation_status": "EVALUATED" if evaluated else "NOT_EVALUATED",
        "rates": rates,
        "trust_score": None if score is None else round(score, 1),
        "trust_band": trust_band(score),
        "not_evaluated_reasons": reasons,
        "critical_failure_count": len(critical),
        "critical_failures": critical,
    }


def _fallback(df, demo: pd.DataFrame) -> pd.DataFrame:
    if df is not None:
        return df
    if not is_connected():
        return demo.assign(DATA_LABEL=DEMO_LABEL)
    return demo.iloc[0:0].assign(DATA_LABEL=UNAVAILABLE_LABEL)


TRUST_COLUMNS = ["TABLE_NAME", "EVALUATION_STATUS", "FRESHNESS", "COMPLETENESS", "VALIDITY",
                 "RECONCILIATION", "DUPLICATES", "TRUST_SCORE", "TRUST_BAND", "NOT_EVALUATED_REASONS",
                 "CRITICAL_FAILURE_COUNT", "CRITICAL_FAILURES", "RUN_ID", "RULE_VERSION",
                 "SNAPSHOT_AS_OF", "SCORED_AT"]
DEMO_TRUST = pd.DataFrame([
    ["SILVER.PAYMENTS", "EVALUATED", 1.0, 1.0, 1.0, 0.667, 1.0, 93.3, "AMBER", None,
     1, "payments_revenue_reconciles", "DEMO", "W3-QC-1", None, None],
    ["SILVER.LOANS", "EVALUATED", 1.0, 1.0, 1.0, 1.0, 1.0, 100.0, "GREEN", None, 0, None, "DEMO", "W3-QC-1", None, None],
    ["SILVER.BUDGETS", "NOT_EVALUATED", None, 1.0, 1.0, 1.0, 1.0, None, None,
     "budgets_fresh_for_snapshot: MISSING_RESULT", 0, None, "DEMO", "W3-QC-1", None, None],
], columns=TRUST_COLUMNS)


def get_trust_scores():
    """Trust score, band, evaluation state and critical failures per table (one run)."""
    df = run_query(f"""
        SELECT {', '.join(TRUST_COLUMNS)}
        FROM {AUDIT}.TRUST_SCORES
        ORDER BY critical_failure_count DESC, evaluation_status DESC, trust_score NULLS FIRST, table_name
    """)
    return _fallback(df, DEMO_TRUST)


def get_latest_run():
    """The latest COMPLETED quality run (the run every trust output is based on)."""
    df = run_query(f"""
        SELECT run_id, run_at, completed_at, rule_version, status, snapshot_as_of,
               expected_checks, observed_checks
        FROM {AUDIT}.QUALITY_RUNS
        WHERE status = 'COMPLETED'
        ORDER BY run_id DESC
        LIMIT 1
    """)
    return _fallback(df, pd.DataFrame([{
        "RUN_ID": "DEMO", "RUN_AT": None, "COMPLETED_AT": None, "RULE_VERSION": "W3-QC-1",
        "STATUS": "COMPLETED", "SNAPSHOT_AS_OF": None, "EXPECTED_CHECKS": 31, "OBSERVED_CHECKS": 31}]))


def get_quality_results(only_failed: bool = False):
    """Every check of the latest COMPLETED run (same run as TRUST_SCORES)."""
    df = run_query(f"""
        SELECT check_name, table_name, dimension, status, is_critical, failed_rows, total_rows,
               expected_value, actual_value, reason, run_id, run_at
        FROM {AUDIT}.QUALITY_CHECK_RESULTS
        WHERE run_id = (SELECT MAX(run_id) FROM {AUDIT}.QUALITY_RUNS WHERE status = 'COMPLETED')
          AND (NOT ? OR status = 'FAIL')
        ORDER BY is_critical DESC, status, table_name, check_name
    """, params=[only_failed])
    demo = pd.DataFrame([
        {"CHECK_NAME": "payments_revenue_reconciles", "TABLE_NAME": "SILVER.PAYMENTS",
         "DIMENSION": "RECONCILIATION", "STATUS": "FAIL", "IS_CRITICAL": True, "FAILED_ROWS": 1,
         "TOTAL_ROWS": 24, "EXPECTED_VALUE": 1200, "ACTUAL_VALUE": 1100, "REASON": "1 of 24 groups outside tolerance",
         "RUN_ID": "DEMO", "RUN_AT": None},
        {"CHECK_NAME": "loans_key_unique", "TABLE_NAME": "SILVER.LOANS",
         "DIMENSION": "DUPLICATES", "STATUS": "PASS", "IS_CRITICAL": False, "FAILED_ROWS": 0,
         "TOTAL_ROWS": 2000, "EXPECTED_VALUE": None, "ACTUAL_VALUE": None, "REASON": None,
         "RUN_ID": "DEMO", "RUN_AT": None},
    ])
    out = _fallback(df, demo)
    if df is None and "STATUS" in out and only_failed:
        out = out[out["STATUS"] == "FAIL"]
    return out


def get_failed_records(table_name: str | None = None, check_name: str | None = None,
                       limit: int = 100):
    """Failure evidence for the latest completed run (IDs and rule IDs only, no PII).

    Filters are bind variables; the row count is capped at MAX_FAILED_RECORDS.
    """
    limit = max(1, min(int(limit), MAX_FAILED_RECORDS))
    df = run_query(f"""
        SELECT check_name, table_name, business_key, source_file, reason, occurrence_count, run_id
        FROM {AUDIT}.QUALITY_FAILED_RECORDS
        WHERE run_id = (SELECT MAX(run_id) FROM {AUDIT}.QUALITY_RUNS WHERE status = 'COMPLETED')
          AND (? IS NULL OR table_name = ?)
          AND (? IS NULL OR check_name = ?)
        ORDER BY check_name, business_key
        LIMIT {limit}
    """, params=[table_name, table_name, check_name, check_name])
    return _fallback(df, pd.DataFrame([{
        "CHECK_NAME": "payments_revenue_reconciles", "TABLE_NAME": "SILVER.PAYMENTS",
        "BUSINESS_KEY": "2026-01", "SOURCE_FILE": None, "REASON": "EXPECTED 1200 ACTUAL 1100",
        "OCCURRENCE_COUNT": 1, "RUN_ID": "DEMO"}]))


def get_freshness():
    """Latest Bronze load per table and its age (shown even when freshness passes)."""
    df = run_query(f"""
        SELECT table_name, silver_table_name, last_loaded_at,
               DATEDIFF('hour', last_loaded_at, CURRENT_TIMESTAMP()) AS hours_since_load
        FROM {AUDIT}.TABLE_FRESHNESS
        ORDER BY hours_since_load DESC
    """)
    return _fallback(df, pd.DataFrame([{"TABLE_NAME": "BRONZE.RAW_PAYMENTS", "SILVER_TABLE_NAME": "SILVER.PAYMENTS",
                                        "LAST_LOADED_AT": None, "HOURS_SINCE_LOAD": 2}]))


def run_quality_checks():
    """Run all checks now (CALL AUDIT.RUN_QUALITY_CHECKS()).

    Defined in snowflake/06_quality_checks.sql. Writes to AUDIT tables only -
    expose it on the Developer view only.
    """
    return run_query(f"CALL {AUDIT}.RUN_QUALITY_CHECKS()")
