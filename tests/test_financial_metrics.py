"""Tests for formatting helpers and the trust score formula."""
import pytest

from services.trust_service import TRUST_WEIGHTS, calculate_trust_score
from utils.helpers import format_inr, format_pct


def test_trust_weights_sum_to_one():
    assert sum(TRUST_WEIGHTS.values()) == pytest.approx(1.0)


def test_trust_score_perfect():
    assert calculate_trust_score({d: 1.0 for d in TRUST_WEIGHTS}) == 100.0


def test_trust_score_missing_dimension_counts_as_zero():
    rates = {"COMPLETENESS": 1.0, "VALIDITY": 1.0, "UNIQUENESS": 1.0}
    assert calculate_trust_score(rates) == 80.0


def test_trust_score_weighted():
    rates = {"COMPLETENESS": 0.5, "VALIDITY": 1.0, "UNIQUENESS": 1.0, "FRESHNESS": 0.0}
    assert calculate_trust_score(rates) == 65.0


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
