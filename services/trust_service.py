"""Data quality results and trust scores (AUDIT schema)."""
import pandas as pd

from services.snowflake_connection import run_query
from utils.helpers import DEMO_LABEL

AUDIT = "METADATA_MIRROR.AUDIT"

# How much each quality dimension counts toward the trust score. Must sum to 1.
TRUST_WEIGHTS = {
    "COMPLETENESS": 0.30,
    "VALIDITY": 0.30,
    "UNIQUENESS": 0.20,
    "FRESHNESS": 0.20,
}


def calculate_trust_score(dimension_pass_rates: dict) -> float:
    """Weighted 0-100 score from pass rates (0-1) per dimension.

    Missing dimensions count as 0 so a table can't look healthy by skipping checks.
    """
    score = sum(TRUST_WEIGHTS[d] * float(dimension_pass_rates.get(d, 0.0)) for d in TRUST_WEIGHTS)
    return round(score * 100, 1)


def get_trust_scores():
    """Latest trust score per table (AUDIT.TRUST_SCORES view)."""
    df = run_query(f"""
        SELECT table_name, completeness, validity, uniqueness, freshness, trust_score, scored_at
        FROM {AUDIT}.TRUST_SCORES
        ORDER BY trust_score
    """)
    if df is not None:
        return df
    return pd.DataFrame([
        {"TABLE_NAME": "SILVER.PAYMENTS", "TRUST_SCORE": 88.0},
        {"TABLE_NAME": "SILVER.LOANS", "TRUST_SCORE": 95.0},
    ]).assign(DATA_LABEL=DEMO_LABEL)


def get_quality_results(only_failed: bool = False):
    """Latest run of every quality check (AUDIT.QUALITY_CHECK_RESULTS)."""
    df = run_query(f"""
        SELECT check_name, table_name, dimension, status, failed_rows, total_rows, run_at
        FROM {AUDIT}.QUALITY_CHECK_RESULTS
        WHERE run_id = (SELECT MAX(run_id) FROM {AUDIT}.QUALITY_CHECK_RESULTS)
          AND (NOT ? OR status = 'FAIL')
        ORDER BY status, table_name, check_name
    """, params=[only_failed])
    if df is not None:
        return df
    demo = pd.DataFrame([
        {"CHECK_NAME": "payment_amount_positive", "TABLE_NAME": "SILVER.PAYMENTS",
         "DIMENSION": "VALIDITY", "STATUS": "FAIL", "FAILED_ROWS": 3},
        {"CHECK_NAME": "loan_id_unique", "TABLE_NAME": "SILVER.LOANS",
         "DIMENSION": "UNIQUENESS", "STATUS": "PASS", "FAILED_ROWS": 0},
    ]).assign(DATA_LABEL=DEMO_LABEL)
    return demo[demo["STATUS"] == "FAIL"] if only_failed else demo


def get_freshness():
    """Hours since each Bronze table was last loaded."""
    df = run_query(f"""
        SELECT table_name, last_loaded_at,
               DATEDIFF('hour', last_loaded_at, CURRENT_TIMESTAMP()) AS hours_since_load
        FROM {AUDIT}.TABLE_FRESHNESS
        ORDER BY hours_since_load DESC
    """)
    if df is not None:
        return df
    return pd.DataFrame([{"TABLE_NAME": "BRONZE.RAW_PAYMENTS", "HOURS_SINCE_LOAD": 2}]).assign(DATA_LABEL=DEMO_LABEL)


def run_quality_checks():
    """Run all checks now (CALL AUDIT.RUN_QUALITY_CHECKS()).

    TODO: the procedure is defined in snowflake/06_quality_checks.sql.
    Writes to AUDIT tables only - expose it on the Developer view only.
    """
    return run_query(f"CALL {AUDIT}.RUN_QUALITY_CHECKS()")
