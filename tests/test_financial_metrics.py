"""Tests for formatting helpers and the Window 3 trust score contract."""
import re
from pathlib import Path

import pandas as pd
import pytest

from services import trust_service
from services.trust_service import TRUST_WEIGHTS, calculate_trust_score, evaluate_table, trust_band
from utils.helpers import format_inr, format_pct

ROOT = Path(__file__).resolve().parents[1]
TRUST_SQL = (ROOT / "snowflake" / "07_trust_score.sql").read_text(encoding="utf-8")
QC_SQL = (ROOT / "snowflake" / "06_quality_checks.sql").read_text(encoding="utf-8")
ALL_PASS = {d: 1.0 for d in TRUST_WEIGHTS}


def expected_checks(table="SILVER.PAYMENTS", critical=()):
    return [{"check_name": f"{d.lower()}_check", "dimension": d, "is_critical": f"{d.lower()}_check" in critical}
            for d in TRUST_WEIGHTS]


def results(statuses: dict | None = None, drop=()):
    statuses = statuses or {}
    return [{"check_name": f"{d.lower()}_check", "status": statuses.get(d, "PASS")}
            for d in TRUST_WEIGHTS if d not in drop]


# --- AC7: weights and formula ---

def test_trust_weights_match_five_dimension_contract():
    assert TRUST_WEIGHTS == {"FRESHNESS": 0.25, "COMPLETENESS": 0.25, "VALIDITY": 0.20,
                             "RECONCILIATION": 0.20, "DUPLICATES": 0.10}
    assert sum(TRUST_WEIGHTS.values()) == pytest.approx(1.0)


def test_sql_python_trust_parity():
    formula = re.search(r"100 \* \((0\.25 \* p\.freshness.*?)\) AS raw_score", TRUST_SQL, re.S).group(1)
    sql_weights = {dim.upper(): float(w) for w, dim in re.findall(r"(0\.\d+) \* p\.(\w+)", formula)}
    assert sql_weights == TRUST_WEIGHTS


def test_trust_score_perfect_and_weighted():
    assert calculate_trust_score(ALL_PASS) == pytest.approx(100.0)
    rates = ALL_PASS | {"RECONCILIATION": 0.5, "DUPLICATES": 0.0}
    assert calculate_trust_score(rates) == pytest.approx(80.0)


def test_duplicates_dimension_rewards_duplicate_free_pass_rate():
    # Higher duplicate-free pass rate must raise the score, never lower it.
    assert calculate_trust_score(ALL_PASS | {"DUPLICATES": 1.0}) > calculate_trust_score(ALL_PASS | {"DUPLICATES": 0.0})


@pytest.mark.parametrize("bad", [-0.1, 1.1, float("nan"), float("inf")])
def test_invalid_rates_cannot_produce_valid_band(bad):
    with pytest.raises(ValueError):
        calculate_trust_score(ALL_PASS | {"VALIDITY": bad})


# --- AC8: bands ---

@pytest.mark.parametrize("score,band", [
    (0, "RED"), (79.9, "RED"), (80, "AMBER"), (94.9, "AMBER"), (95, "GREEN"), (100, "GREEN"),
])
def test_trust_band_boundaries(score, band):
    assert trust_band(score) == band


def test_band_classification_uses_approved_precision():
    # 94.96 displays as 95.0 but is classified unrounded (D5): AMBER, not GREEN.
    assert trust_band(94.96) == "AMBER"
    assert round(94.96, 1) == 95.0
    assert re.search(r"WHEN s\.raw_score >= 95 THEN 'GREEN'", TRUST_SQL)


# --- AC9: Not evaluated ---

def test_missing_dimension_not_evaluated():
    out = evaluate_table(expected_checks(), results(drop=("FRESHNESS",)))
    assert out["evaluation_status"] == "NOT_EVALUATED"
    assert out["trust_score"] is None and out["trust_band"] is None
    assert any("MISSING_RESULT" in r for r in out["not_evaluated_reasons"])


def test_missing_required_check_within_dimension_not_evaluated():
    expected = expected_checks() + [{"check_name": "validity_check_2", "dimension": "VALIDITY", "is_critical": False}]
    out = evaluate_table(expected, results())  # validity_check_2 has no result
    assert out["evaluation_status"] == "NOT_EVALUATED"
    assert out["rates"]["VALIDITY"] is None
    assert out["not_evaluated_reasons"] == ["validity_check_2: MISSING_RESULT"]


def test_absent_object_and_empty_history_not_evaluated():
    out = evaluate_table(expected_checks(), [])
    assert out["evaluation_status"] == "NOT_EVALUATED" and len(out["not_evaluated_reasons"]) == 5
    assert calculate_trust_score({}) is None


def test_missing_inputs_never_imply_pass():
    out = evaluate_table(expected_checks(), results({"FRESHNESS": "NOT_EVALUATED"}))
    assert out["trust_score"] is None and out["rates"]["FRESHNESS"] is None


def test_duplicate_check_results_rejected():
    out = evaluate_table(expected_checks(), results() + [{"check_name": "validity_check", "status": "PASS"}])
    assert out["evaluation_status"] == "NOT_EVALUATED"
    assert "validity_check: DUPLICATE_RESULT" in out["not_evaluated_reasons"]


def test_zero_row_table_not_evaluated_in_sql():
    assert "'TABLE_EMPTY'" in QC_SQL
    assert re.search(r"WHEN c\.reason IN \('TABLE_EMPTY', 'SNAPSHOT_AS_OF_NOT_CONFIGURED'\) THEN 'NOT_EVALUATED'", QC_SQL)


# --- AC10: critical failures ---

def test_critical_failure_visible_with_green_score():
    expected = expected_checks(critical=("reconciliation_check",))
    expected += [{"check_name": f"reconciliation_check_{i}", "dimension": "RECONCILIATION", "is_critical": False}
                 for i in range(20)]
    res = results({"RECONCILIATION": "FAIL"}) + [{"check_name": f"reconciliation_check_{i}", "status": "PASS"}
                                                 for i in range(20)]
    out = evaluate_table(expected, res)
    assert out["trust_band"] == "GREEN"  # 1 of 21 reconciliation checks failed: score stays >= 95
    assert out["critical_failure_count"] == 1 and out["critical_failures"] == ["reconciliation_check"]


def test_critical_failure_visible_with_missing_check():
    out = evaluate_table(expected_checks(critical=("reconciliation_check",)),
                         results({"RECONCILIATION": "FAIL"}, drop=("FRESHNESS",)))
    assert out["evaluation_status"] == "NOT_EVALUATED"
    assert out["critical_failure_count"] == 1


def test_critical_failure_not_lost_in_rollup_or_truncation():
    # Services sort critical failures first, so a LIMIT or head() cannot drop them.
    src = Path(trust_service.__file__).read_text(encoding="utf-8")
    assert "ORDER BY critical_failure_count DESC" in src
    assert "ORDER BY is_critical DESC" in src
    assert "COUNT_IF(is_critical AND status = 'FAIL') AS critical_failure_count" in TRUST_SQL


# --- AC11 / AC13: run coherence and honest fallbacks ---

def test_trust_outputs_share_run_and_as_of():
    src = Path(trust_service.__file__).read_text(encoding="utf-8")
    assert src.count("FROM {AUDIT}.QUALITY_RUNS WHERE status = 'COMPLETED')") >= 2
    assert "WHERE status = 'COMPLETED'" in TRUST_SQL
    for col in ("RUN_ID", "RULE_VERSION", "SNAPSHOT_AS_OF"):
        assert col in trust_service.TRUST_COLUMNS


def test_freshness_boundary_and_missing_load_time():
    assert "IFF(f.last_loaded_at >= :v_snapshot, 0, 1)" in QC_SQL  # at-or-after passes
    assert "'NO_LOAD_TIMESTAMP'" in QC_SQL and "'SNAPSHOT_AS_OF_NOT_CONFIGURED'" in QC_SQL


def test_query_error_never_becomes_live_demo_score(monkeypatch):
    monkeypatch.setattr(trust_service, "run_query", lambda *a, **k: None)
    monkeypatch.setattr(trust_service, "is_connected", lambda: True)
    df = trust_service.get_trust_scores()
    assert df.empty and list(df["DATA_LABEL"]) == []
    assert "DATA_LABEL" in df.columns


def test_trust_demo_schema_matches_live_contract(monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "true")
    df = trust_service.get_trust_scores()
    assert list(df.columns[:-1]) == trust_service.TRUST_COLUMNS
    assert (df["DATA_LABEL"] == trust_service.DEMO_LABEL).all()


def test_failed_record_filters_are_bound_and_bounded(monkeypatch):
    captured = {}

    def fake(sql, params=None):
        captured["sql"], captured["params"] = sql, params
        return pd.DataFrame()

    monkeypatch.setattr(trust_service, "run_query", fake)
    trust_service.get_failed_records("SILVER.PAYMENTS'; DROP TABLE x;--", None, limit=10_000)
    assert "DROP" not in captured["sql"]
    assert captured["params"][0] == "SILVER.PAYMENTS'; DROP TABLE x;--"
    assert f"LIMIT {trust_service.MAX_FAILED_RECORDS}" in captured["sql"]


def test_failed_record_payload_excludes_pii():
    block = re.search(r"CREATE TABLE IF NOT EXISTS QUALITY_FAILED_RECORDS \((.*?)\);", QC_SQL, re.S).group(1)
    for pii in ("full_name", "email", "phone", "pan_number", "date_of_birth"):
        assert pii not in block.lower()


def test_sql_has_no_destructive_table_operations():
    for path in (ROOT / "snowflake").glob("0[2-7]_*.sql"):
        text = re.sub(r"--[^\n]*", "", path.read_text(encoding="utf-8")).upper()
        assert "DROP " not in text and "TRUNCATE" not in text and "CREATE OR REPLACE TABLE" not in text, path.name


# --- AC14: definitions stay in sync ---

def test_window3_metadata_and_score_contracts_match():
    meta = (ROOT / "snowflake" / "05_metadata.sql").read_text(encoding="utf-8")
    arch = (ROOT / "docs" / "architecture.md").read_text(encoding="utf-8")
    weights = "25% freshness + 25% completeness + 20% validity + 20% reconciliation + 10% duplicates"
    assert weights in meta
    assert "0.25 freshness + 0.25 completeness + 0.20 validity + 0.20 reconciliation + 0.10 duplicates" in arch
    assert "'snapshot_as_of'" in meta
    for col in ("TOTAL_REVENUE", "PAYMENT_STATUS", "INTEREST_PAID", "LATE_FEE_PAID", "TRUST_BAND"):
        assert f"'{col}'" in meta
    prompts = (ROOT / "agents" / "prompts.py").read_text(encoding="utf-8")
    assert "freshness (25%)" in prompts and "uniqueness" not in prompts.lower()


# --- formatting (baseline) ---

@pytest.mark.parametrize("amount,expected", [
    (500, "₹500"),
    (250_000, "₹2.50 L"),
    (12_345_678, "₹1.23 Cr"),
    (None, "n/a"),
])
def test_format_inr(amount, expected):
    assert format_inr(amount) == expected


def test_format_pct():
    assert format_pct(92.456) == "92.5%"
    assert format_pct(None) == "n/a"
