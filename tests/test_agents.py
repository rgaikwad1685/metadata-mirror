"""Tests for AI routing and demo-mode fallbacks (no Snowflake needed)."""
import pytest

from agents import orchestrator


@pytest.fixture(autouse=True)
def demo_mode(monkeypatch):
    monkeypatch.setenv("DEMO_MODE", "true")


@pytest.mark.parametrize("question,expected", [
    ("Which warehouse used the most credits?", "cost"),
    ("How can we reduce Snowflake spend?", "cost"),
    ("Which quality checks failed?", "trust"),
    ("Is the payments data fresh?", "trust"),
    ("What does the PRINCIPAL_AMOUNT column mean?", "metadata"),
    ("Show me the lineage of FACT_LOAN", "metadata"),
    ("hello", "metadata"),
])
def test_route(question, expected):
    assert orchestrator.route(question) == expected


def test_build_prompt_includes_question_and_rules():
    prompt = orchestrator.build_prompt("What is a trust score?", "trust", {"note": "x"})
    assert "What is a trust score?" in prompt
    assert "Never invent numbers" in prompt


def test_answer_without_snowflake_returns_demo_message():
    result = orchestrator.answer("Which checks failed?")
    assert result["capability"] == "trust"
    assert result["answer"].startswith("[Demo mode]")
    assert "failed_checks" in result["context"]
