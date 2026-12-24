"""Window 3 Gold contract (snowflake/04_gold.sql) and finance service fallbacks."""
import re
from pathlib import Path

import pandas as pd
import pytest

from services import finance_service

GOLD_SQL = (Path(__file__).resolve().parents[1] / "snowflake" / "04_gold.sql").read_text(encoding="utf-8")


def gold_view(name: str) -> str:
    m = re.search(rf"CREATE OR REPLACE VIEW {name}\b(.*?)(?=\nCREATE OR REPLACE VIEW|\Z)", GOLD_SQL, re.S)
    assert m, name
    return m.group(1)


@pytest.mark.parametrize("view,silver", [
    ("DIM_CUSTOMER", "CUSTOMERS"), ("FACT_LOAN", "LOANS"), ("FACT_PAYMENT", "PAYMENTS"),
])
def test_gold_reads_valid_silver_rows_only(view, silver):
    body = gold_view(view)
    assert f"SILVER.{silver}" in body
    assert re.search(r"WHERE\s+\w*\.?is_valid", body)


def test_budget_vs_actual_uses_valid_rows():
    body = gold_view("BUDGET_VS_ACTUAL_MONTHLY")
    assert body.count("WHERE is_valid") == 2


def test_revenue_successful_interest_and_fees_only():
    fact = gold_view("FACT_PAYMENT")
    assert "IFF(p.payment_status = 'SUCCESS', p.interest_paid + p.late_fee_paid, 0) AS revenue_amount" in fact
    revenue = gold_view("MONTHLY_REVENUE")
    assert "WHERE is_success" in revenue
    assert "principal" not in revenue.split("' AS", 1)[1].lower()  # SELECT body, not the comment


def test_collections_count_successful_payments_only():
    body = gold_view("MONTHLY_COLLECTIONS")
    assert "FROM FACT_PAYMENT WHERE is_success" in body
    assert "DATE_TRUNC('month', payment_date)" in body  # receipt month
    assert "DATE_TRUNC('month', due_date)" in body      # due month for amount due
    assert "IFF(p.payment_status = 'SUCCESS', p.amount_paid, 0)   AS collected_amount" in gold_view("FACT_PAYMENT")


def test_gold_joins_do_not_multiply_facts():
    # Joins are on unique valid keys and are LEFT joins from the fact, so the fact grain is kept.
    for view in ("FACT_LOAN", "FACT_PAYMENT"):
        joins = re.findall(r"LEFT JOIN METADATA_MIRROR\.SILVER\.\w+ \w+ ON (.*)", gold_view(view))
        assert joins and all("is_valid" in j for j in joins)


def test_budget_actual_period_alignment():
    assert "a.department = b.department AND a.month = b.month" in gold_view("BUDGET_VS_ACTUAL_MONTHLY")
    assert "unbudgeted_actual_amount" in gold_view("BUDGET_VS_ACTUAL")


@pytest.mark.parametrize("column", ["TOTAL_DISBURSED", "ACTIVE_LOANS", "COLLECTION_RATE_PCT",
                                    "DEFAULT_RATE_PCT", "TOTAL_REVENUE"])
def test_service_selects_match_gold_columns(column):
    assert column.lower() in gold_view("FINANCIAL_KPIS").lower()


# --- service fallbacks ---

def test_demo_kpis_are_labeled(monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "true")
    kpis = finance_service.get_financial_kpis()
    assert kpis["label"] and "total_revenue" in kpis


def test_query_error_when_connected_is_unavailable_not_demo(monkeypatch):
    monkeypatch.setattr(finance_service, "run_query", lambda *a, **k: None)
    monkeypatch.setattr(finance_service, "is_connected", lambda: True)
    kpis = finance_service.get_financial_kpis()
    assert kpis["label"] == finance_service.UNAVAILABLE_LABEL
    assert all(kpis[k] is None for k in finance_service.KPI_KEYS)
    df = finance_service.get_monthly_revenue()
    assert df.empty and (df.get("DATA_LABEL") is not None)


def test_empty_financial_inputs_are_explicit(monkeypatch):
    monkeypatch.setattr(finance_service, "run_query", lambda *a, **k: pd.DataFrame())
    monkeypatch.setattr(finance_service, "is_connected", lambda: True)
    kpis = finance_service.get_financial_kpis()
    assert kpis["label"] is None and all(kpis[k] is None for k in finance_service.KPI_KEYS)
    assert finance_service.get_monthly_collections().empty


def test_not_connected_returns_labeled_demo(monkeypatch):
    monkeypatch.setattr(finance_service, "run_query", lambda *a, **k: None)
    monkeypatch.setattr(finance_service, "is_connected", lambda: False)
    df = finance_service.get_monthly_revenue()
    assert not df.empty and (df["DATA_LABEL"] == finance_service.DEMO_LABEL).all()
