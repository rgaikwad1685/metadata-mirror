"""Financial KPIs from the GOLD layer."""
import pandas as pd

from services.snowflake_connection import run_query
from utils.helpers import DEMO_LABEL

GOLD = "METADATA_MIRROR.GOLD"

# Labeled sample values used only when Snowflake is not connected.
DEMO_KPIS = {
    "total_disbursed": 1_000_000_000,
    "active_loans": 1_400,
    "collection_rate_pct": 92.5,
    "default_rate_pct": 5.0,
    "label": DEMO_LABEL,
}


def get_financial_kpis() -> dict:
    """Headline KPIs (GOLD.FINANCIAL_KPIS, one row)."""
    df = run_query(f"""
        SELECT total_disbursed, active_loans, collection_rate_pct, default_rate_pct
        FROM {GOLD}.FINANCIAL_KPIS
    """)
    if df is None or df.empty:
        return DEMO_KPIS
    row = df.iloc[0]
    return {k.lower(): row[k] for k in df.columns} | {"label": None}


def get_portfolio_by_type():
    """Loan count and principal by loan type and status."""
    df = run_query(f"""
        SELECT loan_type, status, loan_count, total_principal
        FROM {GOLD}.LOAN_PORTFOLIO_SUMMARY
        ORDER BY loan_type, status
    """)
    if df is not None:
        return df
    return pd.DataFrame([
        {"LOAN_TYPE": "PERSONAL", "STATUS": "ACTIVE", "LOAN_COUNT": 700, "TOTAL_PRINCIPAL": 400_000_000},
        {"LOAN_TYPE": "BUSINESS", "STATUS": "ACTIVE", "LOAN_COUNT": 700, "TOTAL_PRINCIPAL": 600_000_000},
    ]).assign(DATA_LABEL=DEMO_LABEL)


def get_monthly_collections():
    """Amount due vs collected per month."""
    df = run_query(f"""
        SELECT payment_month, amount_due, amount_collected
        FROM {GOLD}.MONTHLY_COLLECTIONS
        ORDER BY payment_month
    """)
    if df is not None:
        return df
    return pd.DataFrame([
        {"PAYMENT_MONTH": "2026-01-01", "AMOUNT_DUE": 100, "AMOUNT_COLLECTED": 92},
        {"PAYMENT_MONTH": "2026-02-01", "AMOUNT_DUE": 100, "AMOUNT_COLLECTED": 94},
    ]).assign(DATA_LABEL=DEMO_LABEL)


def get_budget_vs_actual():
    """Department spend against budget."""
    df = run_query(f"""
        SELECT department, budget_amount, actual_amount, variance_amount
        FROM {GOLD}.BUDGET_VS_ACTUAL
        ORDER BY department
    """)
    if df is not None:
        return df
    return pd.DataFrame([
        {"DEPARTMENT": "TECHNOLOGY", "BUDGET_AMOUNT": 100, "ACTUAL_AMOUNT": 110, "VARIANCE_AMOUNT": -10},
    ]).assign(DATA_LABEL=DEMO_LABEL)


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
        ("GOLD", "BUDGET_VS_ACTUAL"), ("GOLD", "FINANCIAL_KPIS"),
    ]
