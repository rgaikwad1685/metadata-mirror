"""Financial KPIs from the GOLD layer.

Fallbacks (brief AC13): not connected -> labeled demo data; connected but the query
failed -> UNAVAILABLE (never demo numbers presented as live); an empty live result is
returned as-is (empty), not replaced by samples.
"""
import pandas as pd

from services.snowflake_connection import is_connected, run_query
from utils.helpers import DEMO_LABEL

GOLD = "METADATA_MIRROR.GOLD"
UNAVAILABLE_LABEL = "LIVE DATA UNAVAILABLE - query failed"

# Labeled sample values used only when Snowflake is not connected.
DEMO_KPIS = {
    "total_disbursed": 1_000_000_000,
    "active_loans": 1_400,
    "collection_rate_pct": 92.5,
    "default_rate_pct": 5.0,
    "total_revenue": 150_000_000,
    "label": DEMO_LABEL,
}
KPI_KEYS = [k for k in DEMO_KPIS if k != "label"]


def _fallback(df, demo: pd.DataFrame) -> pd.DataFrame:
    if df is not None:
        return df
    if not is_connected():
        return demo.assign(DATA_LABEL=DEMO_LABEL)
    return demo.iloc[0:0].assign(DATA_LABEL=UNAVAILABLE_LABEL)


def get_financial_kpis() -> dict:
    """Headline KPIs (GOLD.FINANCIAL_KPIS, one row)."""
    df = run_query(f"""
        SELECT total_disbursed, active_loans, collection_rate_pct, default_rate_pct, total_revenue
        FROM {GOLD}.FINANCIAL_KPIS
    """)
    if df is None:
        if not is_connected():
            return DEMO_KPIS
        return dict.fromkeys(KPI_KEYS) | {"label": UNAVAILABLE_LABEL}
    if df.empty:
        return dict.fromkeys(KPI_KEYS) | {"label": None}
    row = df.iloc[0]
    return {k.lower(): (None if pd.isna(row[k]) else row[k]) for k in df.columns} | {"label": None}


def get_portfolio_by_type():
    """Loan count and principal by loan type and status."""
    df = run_query(f"""
        SELECT loan_type, status, loan_count, total_principal
        FROM {GOLD}.LOAN_PORTFOLIO_SUMMARY
        ORDER BY loan_type, status
    """)
    return _fallback(df, pd.DataFrame([
        {"LOAN_TYPE": "PERSONAL", "STATUS": "ACTIVE", "LOAN_COUNT": 700, "TOTAL_PRINCIPAL": 400_000_000},
        {"LOAN_TYPE": "BUSINESS", "STATUS": "ACTIVE", "LOAN_COUNT": 700, "TOTAL_PRINCIPAL": 600_000_000},
    ]))


def get_monthly_collections():
    """Amount due (by due month) vs collected from successful payments (by receipt month)."""
    df = run_query(f"""
        SELECT payment_month, amount_due, amount_collected,
               principal_collected, interest_collected, late_fee_collected
        FROM {GOLD}.MONTHLY_COLLECTIONS
        ORDER BY payment_month
    """)
    return _fallback(df, pd.DataFrame([
        {"PAYMENT_MONTH": "2026-01-01", "AMOUNT_DUE": 100, "AMOUNT_COLLECTED": 92,
         "PRINCIPAL_COLLECTED": 80, "INTEREST_COLLECTED": 11, "LATE_FEE_COLLECTED": 1},
        {"PAYMENT_MONTH": "2026-02-01", "AMOUNT_DUE": 100, "AMOUNT_COLLECTED": 94,
         "PRINCIPAL_COLLECTED": 82, "INTEREST_COLLECTED": 11, "LATE_FEE_COLLECTED": 1},
    ]))


def get_monthly_revenue():
    """Revenue = successful interest + late fees, by receipt month. Principal excluded."""
    df = run_query(f"""
        SELECT revenue_month, interest_revenue, late_fee_revenue, total_revenue
        FROM {GOLD}.MONTHLY_REVENUE
        ORDER BY revenue_month
    """)
    return _fallback(df, pd.DataFrame([
        {"REVENUE_MONTH": "2026-01-01", "INTEREST_REVENUE": 11, "LATE_FEE_REVENUE": 1, "TOTAL_REVENUE": 12},
        {"REVENUE_MONTH": "2026-02-01", "INTEREST_REVENUE": 11, "LATE_FEE_REVENUE": 1, "TOTAL_REVENUE": 12},
    ]))


def get_budget_vs_actual():
    """Department spend against budget, over budgeted months."""
    df = run_query(f"""
        SELECT department, budget_amount, actual_amount, variance_amount, unbudgeted_actual_amount
        FROM {GOLD}.BUDGET_VS_ACTUAL
        ORDER BY department
    """)
    return _fallback(df, pd.DataFrame([
        {"DEPARTMENT": "TECHNOLOGY", "BUDGET_AMOUNT": 100, "ACTUAL_AMOUNT": 110,
         "VARIANCE_AMOUNT": -10, "UNBUDGETED_ACTUAL_AMOUNT": None},
    ]))


def preview_table(schema: str, table: str, limit: int = 100):
    """First rows of an allow-listed table for the Data Explorer."""
    allowed = list_explorable_tables()
    if (schema, table) not in allowed:
        raise ValueError(f"{schema}.{table} is not an explorable table")
    return run_query(f"SELECT * FROM METADATA_MIRROR.{schema}.{table} LIMIT {int(limit)}")


def list_explorable_tables() -> list[tuple[str, str]]:
    """Allow-list for the Data Explorer (identifiers can't be bind variables)."""
    return [
        ("SILVER", "CUSTOMERS"), ("SILVER", "LOANS"), ("SILVER", "PAYMENTS"),
        ("SILVER", "EXPENSES"), ("SILVER", "BUDGETS"),
        ("GOLD", "DIM_CUSTOMER"), ("GOLD", "FACT_LOAN"), ("GOLD", "FACT_PAYMENT"),
        ("GOLD", "LOAN_PORTFOLIO_SUMMARY"), ("GOLD", "MONTHLY_COLLECTIONS"),
        ("GOLD", "MONTHLY_REVENUE"), ("GOLD", "BUDGET_VS_ACTUAL"),
        ("GOLD", "BUDGET_VS_ACTUAL_MONTHLY"), ("GOLD", "FINANCIAL_KPIS"),
    ]
