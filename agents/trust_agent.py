"""Data trust capability: trust scores, failed checks, freshness."""
from agents.prompts import TRUST_PROMPT
from services import trust_service

NAME = "Data Trust Agent"


def gather_context(question: str) -> dict:
    """Run the approved read-only quality queries."""
    return {
        "trust_scores": trust_service.get_trust_scores(),
        "failed_checks": trust_service.get_quality_results(only_failed=True),
        "freshness": trust_service.get_freshness(),
    }


def system_prompt() -> str:
    return TRUST_PROMPT
