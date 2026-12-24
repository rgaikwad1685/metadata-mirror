"""AppTest checks for the Data Trust page (T8, AC17). No Snowflake needed."""
from pathlib import Path

import pandas as pd
import pytest

pytest.importorskip("streamlit")
from streamlit.testing.v1 import AppTest  # noqa: E402

from services import trust_service  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
PAGE = str(ROOT / "pages" / "3_Data_Trust.py")


def _scores(**overrides):
    row = dict(zip(trust_service.TRUST_COLUMNS, [
        "SILVER.PAYMENTS", "EVALUATED", 1.0, 1.0, 1.0, 0.95, 1.0, 99.0, "GREEN", None,
        1, "payments_revenue_reconciles", "R1", "W3-QC-1", None, None]))
    row.update(overrides)
    return pd.DataFrame([row])


def _texts(at):
    parts = []
    for kind in ("error", "warning", "info", "success", "caption", "markdown"):
        parts += [e.value for e in getattr(at, kind)]
    return " | ".join(str(p) for p in parts)


@pytest.fixture
def patched(monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "true")

    def apply(scores, results=None, run=None):
        monkeypatch.setattr(trust_service, "get_trust_scores", lambda: scores)
        monkeypatch.setattr(trust_service, "get_quality_results", lambda only_failed=False: results
                            if results is not None else pd.DataFrame(columns=["CHECK_NAME", "STATUS"]))
        monkeypatch.setattr(trust_service, "get_latest_run", lambda: run if run is not None else pd.DataFrame())
    return apply


def test_app_smoke_demo_mode(monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "true")
    at = AppTest.from_file(str(ROOT / "app.py")).run(timeout=30)
    assert not at.exception


def test_data_trust_page_runs_in_demo_mode(monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "true")
    at = AppTest.from_file(PAGE).run(timeout=30)
    assert not at.exception
    assert "Critical reconciliation failures" in _texts(at)  # demo data includes one


def test_data_trust_not_evaluated_and_critical_warning(patched):
    patched(_scores())
    at = AppTest.from_file(PAGE).run(timeout=30)
    assert not at.exception
    assert "Critical reconciliation failures (1)" in _texts(at)  # visible next to a GREEN score

    patched(_scores(EVALUATION_STATUS="NOT_EVALUATED", TRUST_SCORE=None, TRUST_BAND=None,
                    NOT_EVALUATED_REASONS="payments_fresh_for_snapshot: MISSING_RESULT"))
    at = AppTest.from_file(PAGE).run(timeout=30)
    text = _texts(at)
    assert "is not evaluated: payments_fresh_for_snapshot: MISSING_RESULT" in text
    assert "Critical reconciliation failures (1)" in text
    shown = at.dataframe[0].value
    assert shown["SCORE"].iloc[0] == "Not evaluated"


def test_data_trust_empty_history_not_claimed_healthy(patched):
    patched(pd.DataFrame(columns=trust_service.TRUST_COLUMNS))
    at = AppTest.from_file(PAGE).run(timeout=30)
    assert not at.exception
    text = _texts(at)
    assert "No completed quality run yet" in text
    assert "not a healthy result" in text
    assert "Absence of results is not a pass" in text
    assert not at.success
