"""Tests for the synthetic data generator (no Snowflake needed)."""
import sys
from pathlib import Path

import pytest

pytest.importorskip("faker")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "data"))

import generate_data as gd  # noqa: E402


@pytest.fixture(scope="module")
def datasets():
    gd._seed()
    customers = gd.generate_customers(gd.ROW_COUNTS["customers"])
    loans = gd.generate_loans(gd.ROW_COUNTS["loans"], customers["customer_id"].tolist())
    return {
        "customers": customers,
        "loans": loans,
        "payments": gd.generate_payments(gd.ROW_COUNTS["payments"], loans),
        "expenses": gd.generate_expenses(gd.ROW_COUNTS["expenses"]),
        "budgets": gd.generate_budgets(gd.ROW_COUNTS["budgets"]),
    }


@pytest.mark.parametrize("name", list(gd.ROW_COUNTS))
def test_row_counts(datasets, name):
    assert len(datasets[name]) == gd.ROW_COUNTS[name]


@pytest.mark.parametrize("name,key", [
    ("customers", "customer_id"), ("loans", "loan_id"), ("payments", "payment_id"),
    ("expenses", "expense_id"), ("budgets", "budget_id"),
])
def test_primary_keys_unique(datasets, name, key):
    assert datasets[name][key].is_unique


def test_loans_reference_customers(datasets):
    assert datasets["loans"]["customer_id"].isin(datasets["customers"]["customer_id"]).all()


def test_payments_reference_loans(datasets):
    assert datasets["payments"]["loan_id"].isin(datasets["loans"]["loan_id"]).all()


def test_credit_scores_in_range(datasets):
    assert datasets["customers"]["credit_score"].between(300, 900).all()


def test_no_future_payments(datasets):
    today = gd.date.today()
    payments = datasets["payments"]
    assert (payments["due_date"] <= today).all()
    assert (payments["payment_date"] <= today).all()


def test_amounts_positive(datasets):
    assert (datasets["loans"]["principal_amount"] > 0).all()
    assert (datasets["payments"]["amount_paid"] > 0).all()
    assert (datasets["expenses"]["amount"] > 0).all()
