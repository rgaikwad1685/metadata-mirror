"""Snowflake credit usage (views over SNOWFLAKE.ACCOUNT_USAGE, see 08_cost_analysis.sql).

ACCOUNT_USAGE lags by up to a few hours and needs IMPORTED PRIVILEGES on the
SNOWFLAKE database (or the USAGE_VIEWER database role).
"""
import pandas as pd

from services.snowflake_connection import run_query
from utils.helpers import DEMO_LABEL

AUDIT = "METADATA_MIRROR.AUDIT"


def get_daily_credits(days: int = 30):
    """Credits per warehouse per day."""
    df = run_query(f"""
        SELECT usage_date, warehouse_name, credits_used
        FROM {AUDIT}.V_WAREHOUSE_CREDITS_DAILY
        WHERE usage_date >= DATEADD('day', -?, CURRENT_DATE())
        ORDER BY usage_date, warehouse_name
    """, params=[int(days)])
    if df is not None:
        return df
    return pd.DataFrame([
        {"USAGE_DATE": "2026-12-01", "WAREHOUSE_NAME": "DEMO_WH", "CREDITS_USED": 1.0},
        {"USAGE_DATE": "2026-12-02", "WAREHOUSE_NAME": "DEMO_WH", "CREDITS_USED": 1.5},
    ]).assign(DATA_LABEL=DEMO_LABEL)


def get_top_warehouses(limit: int = 5):
    """Most expensive warehouses over the last 30 days."""
    df = run_query(f"""
        SELECT warehouse_name, SUM(credits_used) AS credits_30d
        FROM {AUDIT}.V_WAREHOUSE_CREDITS_DAILY
        WHERE usage_date >= DATEADD('day', -30, CURRENT_DATE())
        GROUP BY warehouse_name
        ORDER BY credits_30d DESC
        LIMIT ?
    """, params=[int(limit)])
    if df is not None:
        return df
    return pd.DataFrame([{"WAREHOUSE_NAME": "DEMO_WH", "CREDITS_30D": 2.5}]).assign(DATA_LABEL=DEMO_LABEL)


def get_expensive_queries(limit: int = 10):
    """Longest-running queries in the last 7 days."""
    df = run_query(f"""
        SELECT query_id, warehouse_name, user_name, total_elapsed_sec, bytes_scanned, query_preview
        FROM {AUDIT}.V_EXPENSIVE_QUERIES
        ORDER BY total_elapsed_sec DESC
        LIMIT ?
    """, params=[int(limit)])
    if df is not None:
        return df
    return pd.DataFrame([{"QUERY_ID": "demo", "TOTAL_ELAPSED_SEC": 12.0}]).assign(DATA_LABEL=DEMO_LABEL)


def get_optimization_hints(warehouses_df) -> list[str]:
    """Rule-based hints from warehouse settings.

    TODO: read SHOW WAREHOUSES output (auto_suspend, size) and flag e.g.
    auto_suspend > 300 seconds or idle warehouses larger than X-Small.
    """
    if warehouses_df is None or warehouses_df.empty:
        return []
    return ["TODO: optimization rules not implemented yet."]
