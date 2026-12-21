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


def generate_payments(n: int, loans: pd.DataFrame) -> pd.DataFrame:
    rows = []
    today = date.today()
    loan_records = loans[["loan_id", "principal_amount", "tenure_months", "start_date"]].to_dict("records")
    for i in range(1, n + 1):
        loan = random.choice(loan_records)
        emi = round(loan["principal_amount"] / loan["tenure_months"], 2)
        # Only instalments already due: never past the tenure or today.
        months_elapsed = max(1, (today - loan["start_date"]).days // 30)
        due = loan["start_date"] + timedelta(days=30 * random.randint(1, min(loan["tenure_months"], months_elapsed)))
        late = random.random() < 0.12
        partial = random.random() < 0.05
        rows.append({
            "payment_id": f"P{i:06d}",
            "loan_id": loan["loan_id"],
            "due_date": due,
            "payment_date": min(due + timedelta(days=random.randint(1, 45)), today) if late else due,
            "amount_due": emi,
            "amount_paid": round(emi * random.uniform(0.3, 0.9), 2) if partial else emi,
            "payment_method": random.choice(["UPI", "NEFT", "AUTO_DEBIT", "CHEQUE"]),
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
