"""Window 3 Silver validation contract (snowflake/03_silver.sql).

Static checks run offline. The fixture checks execute the real view SQL with the
Bronze tables swapped for inline VALUES rows, so negative cases never touch shared
data. They run only when FINOVA_LIVE_TESTS=1 and FINOVA_SNOWFLAKE_CONNECTION names a
connection in connections.toml (read-only SELECTs). Role/warehouse default to the
approved SYSADMIN_CHILD / COMPUTE_WH_XS (override with FINOVA_SNOWFLAKE_ROLE/_WAREHOUSE).
"""
import os
import re
from pathlib import Path

import pytest

SQL_PATH = Path(__file__).resolve().parents[1] / "snowflake" / "03_silver.sql"
SQL = SQL_PATH.read_text(encoding="utf-8")
VIEWS = ["CUSTOMERS", "LOANS", "PAYMENTS", "EXPENSES", "BUDGETS"]
PII_COLUMNS = ["full_name", "email", "phone", "pan_number", "date_of_birth"]


def view_body(view: str) -> str:
    """The SELECT of one view, from after its AS up to the next view (or EOF)."""
    match = re.search(
        rf"CREATE OR REPLACE VIEW {view} COMMENT = '[^']*' AS\n(.*?)(?=\nCREATE OR REPLACE VIEW|\Z)",
        SQL, re.S)
    assert match, f"view {view} not found"
    return match.group(1).strip().rstrip(";")


def reason_args(view: str) -> list[str]:
    body = view_body(view)
    block = re.search(r"ARRAY_CONSTRUCT_COMPACT\((.*?)\n    \), '; '\)", body, re.S).group(1)
    return [" ".join(arg.split()) for arg in re.split(r",\s*\n\s*(?=IFF\()", block.strip())]


# --- offline, static ---

@pytest.mark.parametrize("view", VIEWS)
def test_silver_keeps_every_bronze_row(view):
    body = view_body(view)
    assert "QUALIFY" not in body.upper()
    final_select = body.rsplit("SELECT", 1)[1]
    assert re.search(r"\bFROM checked\s*$", final_select), "final SELECT must not filter rows"


@pytest.mark.parametrize("view", VIEWS)
def test_silver_exposes_disposition_and_provenance(view):
    final_select = view_body(view).rsplit("SELECT", 1)[1]
    for column in ["is_valid", "invalid_reason", "record_disposition", "rule_version", "_source_file", "_loaded_at"]:
        assert re.search(rf"\b{column}\b", final_select), f"{view} missing {column}"


@pytest.mark.parametrize("view", VIEWS)
def test_invalid_reason_is_rule_ids_only(view):
    args = reason_args(view)
    rule_ids = []
    for arg in args:
        m = re.fullmatch(r"IFF\(.*, '([A-Z_]+)', NULL\)", arg, re.S)
        assert m, f"{view}: reason must be IFF(cond, 'RULE_ID', NULL): {arg}"
        rule_ids.append(m.group(1))
    assert len(rule_ids) == len(set(rule_ids)), f"{view}: duplicate rule ids"


def test_payment_rules_cover_status_and_components():
    rules = " ".join(reason_args("PAYMENTS"))
    for rule in ["PAYMENT_STATUS_INVALID", "UNSUCCESSFUL_COMPONENT_NONZERO",
                 "COMPONENTS_NOT_EQUAL_AMOUNT_PAID", "LATE_FEE_ON_TIME_PAYMENT", "LOAN_ID_ORPHAN",
                 "INTEREST_PAID_INVALID", "PRINCIPAL_PAID_INVALID", "LATE_FEE_PAID_INVALID"]:
        assert rule in rules


def test_budget_business_grain_is_enforced():
    assert "PARTITION BY department, budget_month" in view_body("BUDGETS")
    assert "BUDGET_GRAIN_DUPLICATE" in " ".join(reason_args("BUDGETS"))


def test_customer_reasons_reference_no_pii_values():
    for arg in reason_args("CUSTOMERS"):
        literal = re.search(r"'([A-Z_]+)', NULL\)$", arg).group(1)
        assert literal.isupper()  # only a constant rule id is emitted, never a column value


# --- live fixtures (opt-in) ---

def _values(columns: list[str], rows: list[tuple]) -> str:
    def lit(v):
        return "NULL" if v is None else "'" + str(v).replace("'", "''") + "'"
    values = ",\n".join("(" + ", ".join(lit(v) for v in row) + ")" for row in rows)
    select = ", ".join(f"column{i + 1}::{'TIMESTAMP_LTZ' if c == '_loaded_at' else 'STRING'} AS {c}"
                       for i, c in enumerate(columns))
    return f"(SELECT {select} FROM VALUES\n{values})"


PAY_COLS = ["payment_id", "loan_id", "due_date", "payment_date", "amount_due", "amount_paid",
            "payment_method", "payment_status", "interest_paid", "principal_paid", "late_fee_paid",
            "_source_file", "_loaded_at"]
T = "2026-12-24 10:00:00"
PAYMENT_FIXTURE = [
    ("P1", "L1", "2026-01-01", "2026-01-01", "100", "100", "UPI", "SUCCESS", "20", "80", "0", "f", T),
    ("P2", "L1", "2026-01-01", "2025-12-25", "100", "100", "upi ", "success", "20", "80", "0", "f", T),  # early, valid
    ("  ", "L1", "2026-01-01", "2026-01-01", "100", "100", "UPI", "SUCCESS", "20", "80", "0", "f", T),
    ("P3", "L1", "2026-01-01", "2026-01-01", "100", "100", "UPI", "SUCCESS", "20", "80", "0", "f", T),
    ("P3", "L1", "2026-01-01", "2026-01-01", "100", "90", "UPI", "SUCCESS", "20", "70", "0", "f", T),   # equal-load conflict
    ("P4", "L9", "2026-01-01", "2026-01-01", "100", "100", "UPI", "SUCCESS", "20", "80", "0", "f", T),  # orphan loan
    ("P5", "L1", "2026-13-40", "2026-01-01", "100", "100", "UPI", "SUCCESS", "20", "80", "0", "f", T),  # bad date
    ("P6", "L1", "2026-01-01", "2026-01-01", "100", "100", "UPI", "FAILED", "20", "0", "0", "f", T),    # failed with interest
    ("P7", "L1", "2026-01-01", "2026-01-01", "100", "100", "UPI", "SUCCESS", "20", "70", "0", "f", T),  # sum mismatch
    ("P8", "L1", "2026-01-01", "2026-01-01", "100", "600", "UPI", "SUCCESS", "20", "80", "500", "f", T),  # fee on time
    ("P9", "L1", "2026-01-01", "2026-01-01", "100", "100", "UPI", "PENDING", "0", "0", "0", "f", T),    # status domain
    ("P10", "L1", "2026-01-01", "2026-01-01", "100", "100", "UPI", "SUCCESS", "abc", "80", "0", "f", T),  # bad component
]
LOAN_KEYS = _values(["loan_id"], [("L1",)])

CUST_COLS = ["customer_id", "full_name", "email", "phone", "pan_number", "date_of_birth", "city", "state",
             "customer_segment", "credit_score", "created_at", "_source_file", "_loaded_at"]
CUSTOMER_FIXTURE = [
    ("C1", "a b", "A@X.COM ", "1", "abcde1234f", "1990-01-01", "pune", "mh", "retail", "700", "2024-01-01", "f", T),
    ("C2", "a b", "a@x.com", "1", "X", "1990-01-01", "pune", "mh", "RETAIL", "950", "2024-01-01", "f", T),   # score range
    ("C3", "a b", "a@x.com", "1", "X", "not-a-date", "pune", "mh", "RETAIL", "700", "2024-01-01", "f", T),  # bad DOB
    ("C4", "a b", "a@x.com", "1", "X", "1990-01-01", "pune", "mh", "VIP", "700", "2024-01-01", "f", T),     # segment
    ("C5", "", "a@x.com", "1", "X", "1990-01-01", "pune", "mh", "SME", "abc", "2024-01-01", "f", T),       # name + score cast
    ("C1", "a b", "a@x.com", "1", "X", "1990-01-01", "pune", "mh", "SME", "700", "2024-01-01", "f", "2026-12-23 10:00:00"),  # older copy
]
EXP_COLS = ["expense_id", "department", "category", "amount", "expense_date", "vendor", "_source_file", "_loaded_at"]
EXPENSE_FIXTURE = [
    ("E1", "risk", "cloud", "100", "2026-01-01", "v", "f", T),
    ("E2", "LEGAL", "CLOUD", "100", "2026-01-01", "v", "f", T),   # department domain
    ("E3", "RISK", "FOOD", "100", "2026-01-01", "v", "f", T),     # category domain
    ("E4", "RISK", "CLOUD", "-5", "2026-01-01", "v", "f", T),     # not positive
    ("E5", "RISK", "CLOUD", "100", "", "v", "f", T),              # date missing
    ("E6", "RISK", "CLOUD", "1O0", "2026-02-30", "v", "f", T),    # amount cast + bad date
]


def customer_fixture_sql() -> str:
    return (view_body("CUSTOMERS").replace("METADATA_MIRROR.BRONZE.RAW_CUSTOMERS", _values(CUST_COLS, CUSTOMER_FIXTURE))
            + "\nORDER BY customer_id, record_disposition")


def expense_fixture_sql() -> str:
    return (view_body("EXPENSES").replace("METADATA_MIRROR.BRONZE.RAW_EXPENSES", _values(EXP_COLS, EXPENSE_FIXTURE))
            + "\nORDER BY expense_id")


EXPECTED_CUSTOMERS = {  # (customer_id, disposition) -> invalid_reason
    ("C1", "ACCEPTED"): None, ("C1", "SUPERSEDED"): "CUSTOMER_ID_DUPLICATE",
    ("C2", "INVALID"): "CREDIT_SCORE_OUT_OF_RANGE", ("C3", "INVALID"): "DATE_OF_BIRTH_INVALID",
    ("C4", "INVALID"): "CUSTOMER_SEGMENT_INVALID", ("C5", "INVALID"): "FULL_NAME_MISSING; CREDIT_SCORE_INVALID",
}
EXPECTED_EXPENSES = {
    "E1": None, "E2": "DEPARTMENT_INVALID", "E3": "CATEGORY_INVALID", "E4": "AMOUNT_NOT_POSITIVE",
    "E5": "EXPENSE_DATE_MISSING", "E6": "AMOUNT_INVALID; EXPENSE_DATE_INVALID",
}


def test_customer_and_expense_fixtures_render_against_real_view_sql():
    # Offline: the fixtures substitute every Bronze reference, so the SQL is self-contained.
    for sql in (customer_fixture_sql(), expense_fixture_sql()):
        assert "METADATA_MIRROR.BRONZE" not in sql and "FROM VALUES" in sql
    assert len(EXPECTED_CUSTOMERS) == len(CUSTOMER_FIXTURE)
    assert len(EXPECTED_EXPENSES) == len(EXPENSE_FIXTURE)


@pytest.fixture(scope="module")
def live_session():
    if os.getenv("FINOVA_LIVE_TESTS") != "1":
        pytest.skip("set FINOVA_LIVE_TESTS=1 to run live Silver fixture checks")
    snowpark = pytest.importorskip("snowflake.snowpark")
    session = snowpark.Session.builder.config(
        "connection_name", os.environ["FINOVA_SNOWFLAKE_CONNECTION"]).create()
    session.use_role(os.getenv("FINOVA_SNOWFLAKE_ROLE", "SYSADMIN_CHILD"))
    session.use_warehouse(os.getenv("FINOVA_SNOWFLAKE_WAREHOUSE", "COMPUTE_WH_XS"))
    session.sql("USE SECONDARY ROLES NONE").collect()
    yield session
    session.close()


def payment_fixture_sql() -> str:
    return (view_body("PAYMENTS")
            .replace("METADATA_MIRROR.BRONZE.RAW_LOANS", LOAN_KEYS)
            .replace("METADATA_MIRROR.BRONZE.RAW_PAYMENTS", _values(PAY_COLS, PAYMENT_FIXTURE)))


def _payments(session) -> list[dict]:
    rows = session.sql(payment_fixture_sql() + "\nORDER BY payment_id, record_disposition").collect()
    return [r.as_dict() for r in rows]


def test_silver_payment_fixture_rules_and_dispositions(live_session):
    rows = _payments(live_session)
    assert len(rows) == len(PAYMENT_FIXTURE)  # nothing silently dropped
    by_id = {}
    for r in rows:
        by_id.setdefault(r["PAYMENT_ID"], []).append(r)

    def reasons(pid):
        return {x for r in by_id[pid] for x in (r["INVALID_REASON"] or "").split("; ") if x}

    assert by_id["P1"][0]["IS_VALID"] and by_id["P1"][0]["RECORD_DISPOSITION"] == "ACCEPTED"
    assert by_id["P2"][0]["IS_VALID"] and by_id["P2"][0]["DAYS_LATE"] < 0  # early payment valid, normalized
    assert by_id["P2"][0]["PAYMENT_METHOD"] == "UPI"
    assert "PAYMENT_ID_MISSING" in reasons(None)
    assert sorted(r["RECORD_DISPOSITION"] for r in by_id["P3"]) == ["ACCEPTED", "SUPERSEDED"]
    assert "LOAN_ID_ORPHAN" in reasons("P4")
    assert "DUE_DATE_INVALID" in reasons("P5")
    assert "UNSUCCESSFUL_COMPONENT_NONZERO" in reasons("P6")
    assert "COMPONENTS_NOT_EQUAL_AMOUNT_PAID" in reasons("P7")
    assert "LATE_FEE_ON_TIME_PAYMENT" in reasons("P8")
    assert "PAYMENT_STATUS_INVALID" in reasons("P9")
    assert "INTEREST_PAID_INVALID" in reasons("P10")


def test_equal_load_conflicts_follow_approved_disposition(live_session):
    first = [r for r in _payments(live_session) if r["PAYMENT_ID"] == "P3"]
    second = [r for r in _payments(live_session) if r["PAYMENT_ID"] == "P3"]
    winner = lambda rows: next(r["AMOUNT_PAID"] for r in rows if r["RECORD_DISPOSITION"] == "ACCEPTED")
    assert winner(first) == winner(second)  # deterministic across runs


def test_budget_grain_duplicate_fixture(live_session):
    cols = ["budget_id", "department", "budget_month", "budget_amount", "_source_file", "_loaded_at"]
    fixture = [("B1", "HR", "2026-01-01", "1000", "f", T), ("B2", "hr", "2026-01-01", "2000", "f", T),
               ("B3", "HR", "2026-01-15", "1000", "f", T)]
    sql = view_body("BUDGETS").replace("METADATA_MIRROR.BRONZE.RAW_BUDGETS", _values(cols, fixture))
    rows = {r["BUDGET_ID"]: r.as_dict() for r in live_session.sql(sql).collect()}
    assert sorted(r["RECORD_DISPOSITION"] for r in (rows["B1"], rows["B2"])) == ["ACCEPTED", "SUPERSEDED"]
    assert "BUDGET_MONTH_NOT_MONTH_START" in rows["B3"]["INVALID_REASON"]


def test_customer_rule_fixture(live_session):
    rows = live_session.sql(customer_fixture_sql()).collect()
    got = {(r["CUSTOMER_ID"], r["RECORD_DISPOSITION"]): r["INVALID_REASON"] for r in rows}
    assert got == EXPECTED_CUSTOMERS
    accepted = next(r for r in rows if r["RECORD_DISPOSITION"] == "ACCEPTED")
    assert accepted["EMAIL"] == "a@x.com" and accepted["CUSTOMER_SEGMENT"] == "RETAIL"


def test_expense_rule_fixture(live_session):
    rows = live_session.sql(expense_fixture_sql()).collect()
    assert {r["EXPENSE_ID"]: r["INVALID_REASON"] for r in rows} == EXPECTED_EXPENSES


def test_loan_orphan_customer_fixture(live_session):
    cols = ["loan_id", "customer_id", "loan_type", "principal_amount", "interest_rate", "tenure_months",
            "start_date", "status", "_source_file", "_loaded_at"]
    fixture = [("L1", "C1", "PERSONAL", "1000", "12", "12", "2026-01-01", "ACTIVE", "f", T),
               ("L2", "C9", "PERSONAL", "1000", "12", "12", "2026-01-01", "ACTIVE", "f", T)]
    sql = (view_body("LOANS")
           .replace("METADATA_MIRROR.BRONZE.RAW_CUSTOMERS", _values(["customer_id"], [("C1",)]))
           .replace("METADATA_MIRROR.BRONZE.RAW_LOANS", _values(cols, fixture)))
    rows = {r["LOAN_ID"]: r.as_dict() for r in live_session.sql(sql).collect()}
    assert rows["L1"]["IS_VALID"]
    assert rows["L2"]["INVALID_REASON"] == "CUSTOMER_ID_ORPHAN"
