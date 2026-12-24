"""Generate the five synthetic Finova datasets into data/raw/.

Run from the project root:
    python data/generate_data.py

All values are fake (Faker + random, fixed seed) and exist only for this demo.
"""
import random
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
from faker import Faker

SEED = 42
RAW_DIR = Path(__file__).parent / "raw"

ROW_COUNTS = {
    "customers": 1_000,
    "loans": 2_000,
    "payments": 10_000,
    "expenses": 500,
    "budgets": 120,
}

LOAN_TYPES = ["PERSONAL", "BUSINESS"]
LOAN_STATUSES = ["ACTIVE", "CLOSED", "DEFAULTED"]
DEPARTMENTS = ["OPERATIONS", "TECHNOLOGY", "MARKETING", "RISK", "HR", "FINANCE"]
EXPENSE_CATEGORIES = ["SALARIES", "SOFTWARE", "CLOUD", "TRAVEL", "OFFICE", "MARKETING"]
PAYMENT_STATUSES = ["SUCCESS", "FAILED", "REVERSED"]
PAYMENT_STATUS_WEIGHTS = [90, 7, 3]
LATE_FEE = 500.00  # INR, charged when payment_date > due_date (D2b)

fake = Faker("en_IN")


def _seed() -> None:
    random.seed(SEED)
    Faker.seed(SEED)


def generate_customers(n: int) -> pd.DataFrame:
    rows = []
    for i in range(1, n + 1):
        rows.append({
            "customer_id": f"C{i:05d}",
            "full_name": fake.name(),
            "email": fake.email(),
            "phone": fake.phone_number(),
            "pan_number": fake.bothify("?????####?").upper(),  # fake PAN-like value
            "date_of_birth": fake.date_of_birth(minimum_age=21, maximum_age=70),
            "city": fake.city(),
            "state": fake.state(),
            "customer_segment": random.choice(["RETAIL", "SME"]),
            "credit_score": random.randint(300, 900),
            "created_at": fake.date_between(start_date="-3y", end_date="today"),
        })
    return pd.DataFrame(rows)


def generate_loans(n: int, customer_ids: list[str]) -> pd.DataFrame:
    rows = []
    for i in range(1, n + 1):
        loan_type = random.choice(LOAN_TYPES)
        if loan_type == "PERSONAL":
            principal = random.randint(50_000, 2_000_000)
        else:
            principal = random.randint(500_000, 10_000_000)
        rows.append({
            "loan_id": f"L{i:05d}",
            "customer_id": random.choice(customer_ids),
            "loan_type": loan_type,
            "principal_amount": principal,
            "interest_rate": round(random.uniform(9.0, 24.0), 2),
            "tenure_months": random.choice([12, 24, 36, 48, 60]),
            "start_date": fake.date_between(start_date="-3y", end_date="-30d"),
            "status": random.choices(LOAN_STATUSES, weights=[70, 25, 5])[0],
        })
    return pd.DataFrame(rows)


def emi_amount(principal: float, annual_rate: float, tenure_months: int) -> float:
    """Reducing-balance EMI: P*r*(1+r)^n / ((1+r)^n - 1), r = annual_rate/12/100 (D2a)."""
    r = annual_rate / 12 / 100
    if r == 0:
        return principal / tenure_months
    growth = (1 + r) ** tenure_months
    return principal * r * growth / (growth - 1)


def instalment_split(principal: float, annual_rate: float, tenure_months: int, k: int) -> tuple[float, float]:
    """Scheduled (interest, principal) of instalment k (1-based), unrounded.

    Interest = outstanding balance before instalment k * r; principal = EMI - interest.
    """
    r = annual_rate / 12 / 100
    emi = emi_amount(principal, annual_rate, tenure_months)
    if r == 0:
        return 0.0, emi
    growth = (1 + r) ** (k - 1)
    balance = principal * growth - emi * (growth - 1) / r
    interest = balance * r
    return interest, emi - interest


def allocate_payment(amount_paid: float, fee_due: float, interest_due: float, principal_due: float) -> tuple[float, float, float]:
    """Waterfall a successful payment: late fee, then interest, then principal (D2c)."""
    fee = round(min(amount_paid, fee_due), 2)
    interest = round(min(amount_paid - fee, interest_due), 2)
    principal = round(min(amount_paid - fee - interest, principal_due), 2)
    return fee, interest, principal


def generate_payments(n: int, loans: pd.DataFrame) -> pd.DataFrame:
    rows = []
    today = date.today()
    # Status uses its own RNG so the shared stream (and every later dataset) is unchanged.
    status_rng = random.Random(SEED + 1)
    loan_records = loans[["loan_id", "principal_amount", "interest_rate", "tenure_months", "start_date"]].to_dict("records")
    for i in range(1, n + 1):
        loan = random.choice(loan_records)
        emi = round(emi_amount(loan["principal_amount"], loan["interest_rate"], loan["tenure_months"]), 2)
        # Only instalments already due: never past the tenure or today.
        months_elapsed = max(1, (today - loan["start_date"]).days // 30)
        k = random.randint(1, min(loan["tenure_months"], months_elapsed))
        due = loan["start_date"] + timedelta(days=30 * k)
        late = random.random() < 0.12
        partial = random.random() < 0.05
        payment_date = min(due + timedelta(days=random.randint(1, 45)), today) if late else due
        fee_due = LATE_FEE if payment_date > due else 0.0
        interest_due = round(instalment_split(loan["principal_amount"], loan["interest_rate"], loan["tenure_months"], k)[0], 2)
        principal_due = round(emi - interest_due, 2)
        # A full payment settles the EMI plus any late fee; amount_paid is the attempted amount.
        amount_paid = round((emi + fee_due) * random.uniform(0.3, 0.9), 2) if partial else round(emi + fee_due, 2)
        status = status_rng.choices(PAYMENT_STATUSES, weights=PAYMENT_STATUS_WEIGHTS)[0]
        if status == "SUCCESS":
            fee, interest, principal = allocate_payment(amount_paid, fee_due, interest_due, principal_due)
        else:
            fee = interest = principal = 0.0
        rows.append({
            "payment_id": f"P{i:06d}",
            "loan_id": loan["loan_id"],
            "due_date": due,
            "payment_date": payment_date,
            "amount_due": emi,
            "amount_paid": amount_paid,
            "payment_method": random.choice(["UPI", "NEFT", "AUTO_DEBIT", "CHEQUE"]),
            "payment_status": status,
            "interest_paid": interest,
            "principal_paid": principal,
            "late_fee_paid": fee,
        })
    return pd.DataFrame(rows)


def generate_expenses(n: int) -> pd.DataFrame:
    rows = []
    for i in range(1, n + 1):
        rows.append({
            "expense_id": f"E{i:05d}",
            "department": random.choice(DEPARTMENTS),
            "category": random.choice(EXPENSE_CATEGORIES),
            "amount": round(random.uniform(5_000, 500_000), 2),
            "expense_date": fake.date_between(start_date="-1y", end_date="today"),
            "vendor": fake.company(),
        })
    return pd.DataFrame(rows)


def _month_starts(count: int) -> list[date]:
    """The last `count` month-start dates, oldest first."""
    today = date.today()
    months = []
    year, month = today.year, today.month
    for _ in range(count):
        months.append(date(year, month, 1))
        month -= 1
        if month == 0:
            year, month = year - 1, 12
    return list(reversed(months))


def generate_budgets(n: int) -> pd.DataFrame:
    # 6 departments x 20 months = 120 rows
    months = _month_starts(n // len(DEPARTMENTS))
    rows = []
    for dept in DEPARTMENTS:
        for month in months:
            rows.append({
                "budget_id": f"B{len(rows) + 1:04d}",
                "department": dept,
                "budget_month": month,
                "budget_amount": round(random.uniform(200_000, 3_000_000), 2),
            })
    return pd.DataFrame(rows)


def main() -> None:
    _seed()
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    customers = generate_customers(ROW_COUNTS["customers"])
    loans = generate_loans(ROW_COUNTS["loans"], customers["customer_id"].tolist())
    datasets = {
        "customers": customers,
        "loans": loans,
        "payments": generate_payments(ROW_COUNTS["payments"], loans),
        "expenses": generate_expenses(ROW_COUNTS["expenses"]),
        "budgets": generate_budgets(ROW_COUNTS["budgets"]),
    }
    for name, df in datasets.items():
        path = RAW_DIR / f"{name}.csv"
        df.to_csv(path, index=False)
        print(f"Wrote {len(df):>6,} rows -> {path}")


if __name__ == "__main__":
    main()
