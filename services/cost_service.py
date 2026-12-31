"""Snowflake credit consumption (views over SNOWFLAKE.ACCOUNT_USAGE, see 08_cost_analysis.sql).

Everything here is CREDITS CONSUMED, not billing: contract price, storage, data transfer
and serverless charges are not included.

Two credit measures, never mixed:
- Attributed credits (QUERY_ATTRIBUTION_HISTORY): per-query warehouse compute; excludes idle
  time, cloud services and very short queries. Latency up to 8 hours.
- Metered credits (WAREHOUSE_METERING_HISTORY): what the warehouse consumed, including idle.
  Needs the USAGE_VIEWER database role; not granted to SYSADMIN_CHILD as of 2026-12-31.

Fallbacks: not connected -> labeled demo data; connected but the query failed -> empty
frame labeled UNAVAILABLE (never demo numbers presented as live).
Nothing in this module changes warehouse settings; hints are recommendations only.
"""
import pandas as pd

from services.snowflake_connection import is_connected, last_connection_error, run_query
from utils.helpers import DEMO_LABEL

AUDIT = "METADATA_MIRROR.AUDIT"
UNAVAILABLE_LABEL = "LIVE DATA UNAVAILABLE - query failed"
CREDITS_NOTE = "Credits consumed, not a bill. Billing also depends on contract price, storage and serverless usage."

# Documented ACCOUNT_USAGE latency, minutes. Older than this = DELAYED.
SOURCE_LATENCY_MIN = {"QUERY_ATTRIBUTION_HISTORY": 8 * 60, "QUERY_HISTORY": 45, "WAREHOUSE_METERING_HISTORY": 3 * 60}

# Hint thresholds (recommendations only).
AUTO_SUSPEND_REVIEW_SEC = 300
IDLE_SHARE_REVIEW = 0.30
LOW_USAGE_CREDITS_30D = 1.0
SMALL_SIZES = {"X-SMALL", "XSMALL", "SMALL"}
PRUNING_REVIEW_RATIO = 0.8
MIN_PARTITIONS_FOR_PRUNING = 1000


def _bounded(value, low: int, high: int) -> int:
    """Clamp a caller value to an int range. Used for window sizes and LIMITs, which are
    formatted into SQL as validated integers (no bind in LIMIT, no negated bind)."""
    return max(low, min(int(value), high))


def _fallback(df, demo: pd.DataFrame) -> pd.DataFrame:
    if df is not None:
        return df
    if not is_connected():
        return demo.assign(DATA_LABEL=DEMO_LABEL)
    return demo.iloc[0:0].assign(DATA_LABEL=UNAVAILABLE_LABEL)


def unavailable_reason() -> str | None:
    """First line of the last Snowflake error, e.g. 'does not exist or not authorized'."""
    err = last_connection_error()
    return err.strip().splitlines()[0][:300] if err else None


def get_daily_credits(days: int = 30):
    """Query-attributed credits per warehouse per day (excludes idle time)."""
    days = _bounded(days, 1, 90)
    df = run_query(f"""
        SELECT usage_date, warehouse_name, attributed_credits, query_acceleration_credits, attributed_queries
        FROM {AUDIT}.V_QUERY_CREDITS_DAILY
        WHERE usage_date >= DATEADD('day', -{days}, CURRENT_DATE())
        ORDER BY usage_date, warehouse_name
    """)
    return _fallback(df, pd.DataFrame([
        {"USAGE_DATE": "2026-12-01", "WAREHOUSE_NAME": "DEMO_WH", "ATTRIBUTED_CREDITS": 1.0,
         "QUERY_ACCELERATION_CREDITS": 0.0, "ATTRIBUTED_QUERIES": 10},
        {"USAGE_DATE": "2026-12-02", "WAREHOUSE_NAME": "DEMO_WH", "ATTRIBUTED_CREDITS": 1.5,
         "QUERY_ACCELERATION_CREDITS": 0.0, "ATTRIBUTED_QUERIES": 12},
    ]))


def get_monthly_credits(months: int = 3):
    """Query-attributed credits per warehouse per calendar month."""
    months = _bounded(months, 1, 3)  # V_QUERY_CREDITS_DAILY keeps 90 days
    df = run_query(f"""
        SELECT DATE_TRUNC('month', usage_date)::DATE AS usage_month, warehouse_name,
               SUM(attributed_credits) AS attributed_credits, SUM(attributed_queries) AS attributed_queries
        FROM {AUDIT}.V_QUERY_CREDITS_DAILY
        WHERE usage_date >= DATEADD('month', -{months}, DATE_TRUNC('month', CURRENT_DATE()))
        GROUP BY 1, 2
        ORDER BY 1, 3 DESC
    """)
    return _fallback(df, pd.DataFrame([
        {"USAGE_MONTH": "2026-12-01", "WAREHOUSE_NAME": "DEMO_WH", "ATTRIBUTED_CREDITS": 2.5, "ATTRIBUTED_QUERIES": 22},
    ]))


def get_top_warehouses(limit: int = 5):
    """Warehouses with the most query-attributed credits over the last 30 days."""
    limit = _bounded(limit, 1, 50)
    df = run_query(f"""
        SELECT warehouse_name, SUM(attributed_credits) AS credits_30d
        FROM {AUDIT}.V_QUERY_CREDITS_DAILY
        WHERE usage_date >= DATEADD('day', -30, CURRENT_DATE())
        GROUP BY warehouse_name
        ORDER BY credits_30d DESC
        LIMIT {limit}
    """)
    return _fallback(df, pd.DataFrame([{"WAREHOUSE_NAME": "DEMO_WH", "CREDITS_30D": 2.5}]))


def get_metered_credits_daily(days: int = 30):
    """Metered warehouse credits incl. idle (WAREHOUSE_METERING_HISTORY; needs USAGE_VIEWER)."""
    days = _bounded(days, 1, 90)
    df = run_query(f"""
        SELECT usage_date, warehouse_name, credits_used, credits_compute, credits_cloud_services,
               credits_attributed_queries, credits_idle
        FROM {AUDIT}.V_WAREHOUSE_CREDITS_DAILY
        WHERE usage_date >= DATEADD('day', -{days}, CURRENT_DATE())
        ORDER BY usage_date, warehouse_name
    """)
    return _fallback(df, pd.DataFrame([
        {"USAGE_DATE": "2026-12-01", "WAREHOUSE_NAME": "DEMO_WH", "CREDITS_USED": 1.4, "CREDITS_COMPUTE": 1.3,
         "CREDITS_CLOUD_SERVICES": 0.1, "CREDITS_ATTRIBUTED_QUERIES": 1.0, "CREDITS_IDLE": 0.3},
    ]))


def idle_by_warehouse(metered_df: pd.DataFrame) -> pd.DataFrame:
    """Idle credits and idle share per warehouse from metered daily rows (pure)."""
    cols = ["WAREHOUSE_NAME", "CREDITS_COMPUTE", "CREDITS_IDLE", "IDLE_SHARE"]
    if metered_df is None or metered_df.empty or "CREDITS_IDLE" not in metered_df:
        return pd.DataFrame(columns=cols)
    g = metered_df.groupby("WAREHOUSE_NAME", as_index=False)[["CREDITS_COMPUTE", "CREDITS_IDLE"]].sum()
    g["IDLE_SHARE"] = (g["CREDITS_IDLE"] / g["CREDITS_COMPUTE"].where(g["CREDITS_COMPUTE"] > 0)).astype(float)
    return g.sort_values("CREDITS_IDLE", ascending=False)[cols].reset_index(drop=True)


def get_expensive_queries(limit: int = 10):
    """Queries with the most attributed credits in the last 7 days."""
    limit = _bounded(limit, 1, 100)
    df = run_query(f"""
        SELECT query_id, warehouse_name, warehouse_size, user_name, attributed_credits,
               total_elapsed_sec, bytes_scanned, partitions_scanned, partitions_total, bytes_spilled,
               query_preview, start_time
        FROM {AUDIT}.V_EXPENSIVE_QUERIES
        ORDER BY attributed_credits DESC NULLS LAST
        LIMIT {limit}
    """)
    return _fallback(df, pd.DataFrame([{"QUERY_ID": "demo", "WAREHOUSE_NAME": "DEMO_WH", "ATTRIBUTED_CREDITS": 0.1,
                                        "TOTAL_ELAPSED_SEC": 12.0, "PARTITIONS_SCANNED": 10, "PARTITIONS_TOTAL": 10,
                                        "BYTES_SPILLED": 0}]))


def get_warehouse_settings():
    """SHOW WAREHOUSES (read-only): name, size, auto_suspend, scaling. Visible warehouses only."""
    df = run_query("SHOW WAREHOUSES")
    if df is not None:
        df = df.rename(columns=lambda c: str(c).strip('"').upper())
        keep = [c for c in ["NAME", "STATE", "TYPE", "SIZE", "AUTO_SUSPEND", "AUTO_RESUME",
                            "MIN_CLUSTER_COUNT", "MAX_CLUSTER_COUNT", "OWNER"] if c in df.columns]
        return df[keep].rename(columns={"NAME": "WAREHOUSE_NAME"})
    return _fallback(None, pd.DataFrame([{"WAREHOUSE_NAME": "DEMO_WH", "SIZE": "X-Small", "AUTO_SUSPEND": 60}]))


def source_status(latest: dict, lag_minutes: dict, errors: dict) -> pd.DataFrame:
    """AVAILABLE / DELAYED / UNAVAILABLE per ACCOUNT_USAGE source (pure)."""
    rows = []
    for source, latency in SOURCE_LATENCY_MIN.items():
        if errors.get(source):
            rows.append({"SOURCE": source, "STATUS": "UNAVAILABLE", "LATEST": None, "DETAIL": errors[source]})
            continue
        lag = lag_minutes.get(source)
        status = "UNAVAILABLE" if lag is None else "DELAYED" if lag > latency else "AVAILABLE"
        detail = ("no rows returned" if lag is None else
                  f"latest row {lag} min old; documented latency up to {latency} min")
        rows.append({"SOURCE": source, "STATUS": status, "LATEST": latest.get(source), "DETAIL": detail})
    return pd.DataFrame(rows)


def get_source_status() -> pd.DataFrame:
    """Live availability and freshness of each cost source."""
    if not is_connected():
        return pd.DataFrame([{"SOURCE": s, "STATUS": "DEMO", "LATEST": None, "DETAIL": DEMO_LABEL}
                             for s in SOURCE_LATENCY_MIN])
    latest, lag, errors = {}, {}, {}
    fresh = run_query(f"""SELECT source_view, latest_start_time,
                                 DATEDIFF('minute', latest_start_time, CURRENT_TIMESTAMP()) AS lag_min
                          FROM {AUDIT}.V_USAGE_FRESHNESS""")
    if fresh is None:
        reason = unavailable_reason() or "query failed"
        errors.update({"QUERY_ATTRIBUTION_HISTORY": reason, "QUERY_HISTORY": reason})
    else:
        for _, r in fresh.iterrows():
            latest[r["SOURCE_VIEW"]] = r["LATEST_START_TIME"]
            lag[r["SOURCE_VIEW"]] = None if pd.isna(r["LAG_MIN"]) else int(r["LAG_MIN"])
    metered = run_query(f"""SELECT MAX(usage_date) AS latest,
                                   DATEDIFF('minute', MAX(usage_date)::TIMESTAMP_LTZ, CURRENT_TIMESTAMP()) AS lag_min
                            FROM {AUDIT}.V_WAREHOUSE_CREDITS_DAILY""")
    if metered is None:
        errors["WAREHOUSE_METERING_HISTORY"] = unavailable_reason() or "query failed (needs USAGE_VIEWER)"
    elif not metered.empty and not pd.isna(metered.iloc[0]["LATEST"]):
        latest["WAREHOUSE_METERING_HISTORY"] = metered.iloc[0]["LATEST"]
        # Daily rows: anything up to a day plus latency counts as current.
        lag["WAREHOUSE_METERING_HISTORY"] = max(0, int(metered.iloc[0]["LAG_MIN"]) - 24 * 60)
    return source_status(latest, lag, errors)


def get_optimization_hints(warehouses_df, usage_df=None, idle_df=None, expensive_df=None) -> list[str]:
    """Rule-based recommendations. Never changes settings; every hint says 'Review'.

    warehouses_df: SHOW WAREHOUSES columns (WAREHOUSE_NAME, SIZE, AUTO_SUSPEND).
    usage_df: WAREHOUSE_NAME, CREDITS_30D (attributed). idle_df: output of idle_by_warehouse.
    expensive_df: V_EXPENSIVE_QUERIES columns.
    """
    hints = []
    if warehouses_df is not None and not warehouses_df.empty and "AUTO_SUSPEND" in warehouses_df:
        usage = {}
        if usage_df is not None and not usage_df.empty:
            usage = dict(zip(usage_df["WAREHOUSE_NAME"], usage_df["CREDITS_30D"]))
        for _, w in warehouses_df.iterrows():
            name, size = w["WAREHOUSE_NAME"], str(w.get("SIZE", "")).upper()
            if usage and name not in usage:
                continue  # only review warehouses that were used in the period
            suspend = pd.to_numeric(w["AUTO_SUSPEND"], errors="coerce")
            if pd.isna(suspend) or suspend == 0:
                hints.append(f"Review auto-suspend on {name}: it is not set, so the warehouse never suspends itself.")
            elif suspend > AUTO_SUSPEND_REVIEW_SEC:
                hints.append(f"Review auto-suspend on {name}: {int(suspend)} s is above {AUTO_SUSPEND_REVIEW_SEC} s.")
            if usage and name in usage and size not in SMALL_SIZES and float(usage[name] or 0) < LOW_USAGE_CREDITS_30D:
                hints.append(f"Review warehouse sizing for {name}: {size.title()} with "
                             f"{float(usage[name] or 0):.2f} attributed credits in 30 days.")
    if idle_df is not None and not idle_df.empty:
        for _, r in idle_df.iterrows():
            if pd.notna(r["IDLE_SHARE"]) and r["IDLE_SHARE"] > IDLE_SHARE_REVIEW:
                hints.append(f"Review idle time on {r['WAREHOUSE_NAME']}: {r['IDLE_SHARE']:.0%} of compute credits "
                             "were not attributed to any query.")
    if expensive_df is not None and not expensive_df.empty and "PARTITIONS_TOTAL" in expensive_df:
        for _, q in expensive_df.head(10).iterrows():
            total = pd.to_numeric(q.get("PARTITIONS_TOTAL"), errors="coerce")
            scanned = pd.to_numeric(q.get("PARTITIONS_SCANNED"), errors="coerce")
            spilled = pd.to_numeric(q.get("BYTES_SPILLED"), errors="coerce")
            if pd.notna(total) and total >= MIN_PARTITIONS_FOR_PRUNING and scanned / total > PRUNING_REVIEW_RATIO:
                hints.append(f"Investigate query {q['QUERY_ID']}: scanned {scanned / total:.0%} of partitions; "
                             "reduce unnecessary processing with tighter filters.")
            if pd.notna(spilled) and spilled > 0:
                hints.append(f"Investigate query {q['QUERY_ID']}: spilled {int(spilled):,} bytes to storage.")
        hints.append("Investigate the top queries by attributed credits before changing any warehouse.")
    return hints
