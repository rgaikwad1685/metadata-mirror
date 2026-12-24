"""Tests for the synthetic data generator (no Snowflake needed)."""
import sys
from pathlib import Path

import pytest

pd = pytest.importorskip("pandas")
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


# --- Window 3 payment source contract (D2a-D2c) ---

def test_emi_matches_reducing_balance_formula():
    # 100,000 at 12% for 12 months: textbook EMI 8,884.88
    assert round(gd.emi_amount(100_000, 12.0, 12), 2) == 8884.88


EMI_TOLERANCE_INR = 0.02  # documented in docs/data_dictionary.md (D12, F7)


def test_amount_due_within_documented_emi_tolerance(datasets):
    loans = datasets["loans"].set_index("loan_id")
    p = datasets["payments"].join(loans[["principal_amount", "interest_rate", "tenure_months"]], on="loan_id")
    exact = [gd.emi_amount(r.principal_amount, r.interest_rate, r.tenure_months) for r in p.itertuples()]
    assert ((p["amount_due"] - pd.Series(exact, index=p.index)).abs() <= EMI_TOLERANCE_INR).all()


def test_instalment_split_amortises_principal():
    parts = [gd.instalment_split(100_000, 12.0, 12, k) for k in range(1, 13)]
    assert parts[0][0] == pytest.approx(1_000.00)  # first interest = P * r
    assert sum(p for _, p in parts) == pytest.approx(100_000, abs=0.01)
    assert parts[0][0] > parts[-1][0]  # interest falls as balance reduces


def test_allocation_waterfall_fee_then_interest_then_principal():
    assert gd.allocate_payment(300, 500, 1_000, 5_000) == (300, 0, 0)
    assert gd.allocate_payment(1_000, 500, 1_000, 5_000) == (500, 500, 0)
    assert gd.allocate_payment(6_500, 500, 1_000, 5_000) == (500, 1_000, 5_000)


def test_payment_status_domain_and_mix(datasets):
    status = datasets["payments"]["payment_status"]
    assert set(status) <= set(gd.PAYMENT_STATUSES)
    share = status.value_counts(normalize=True)
    assert share["SUCCESS"] == pytest.approx(0.90, abs=0.02)
    assert share["FAILED"] == pytest.approx(0.07, abs=0.02)
    assert share["REVERSED"] == pytest.approx(0.03, abs=0.02)


def test_unsuccessful_payments_carry_zero_components(datasets):
    p = datasets["payments"]
    bad = p[p["payment_status"] != "SUCCESS"]
    assert (bad[["interest_paid", "principal_paid", "late_fee_paid"]] == 0).all().all()


def test_successful_components_sum_to_amount_paid(datasets):
    p = datasets["payments"]
    ok = p[p["payment_status"] == "SUCCESS"]
    total = ok["interest_paid"] + ok["principal_paid"] + ok["late_fee_paid"]
    assert ((total - ok["amount_paid"]).abs() <= 0.01).all()


def test_late_fee_only_on_late_successful_payments(datasets):
    p = datasets["payments"]
    charged = p["late_fee_paid"] > 0
    assert (p.loc[charged, "payment_date"] > p.loc[charged, "due_date"]).all()
    assert (p.loc[charged, "late_fee_paid"] <= gd.LATE_FEE).all()
    full_late = (p["payment_status"] == "SUCCESS") & (p["payment_date"] > p["due_date"]) & (p["amount_paid"] >= gd.LATE_FEE)
    assert (p.loc[full_late, "late_fee_paid"] == gd.LATE_FEE).all()
