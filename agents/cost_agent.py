"""Cost capability: credits, expensive warehouses, optimization hints."""
from agents.prompts import COST_PROMPT
from services import cost_service

NAME = "Cost Agent"


def gather_context(question: str) -> dict:
    """Run the approved read-only cost queries."""
    top = cost_service.get_top_warehouses()
    return {
        "top_warehouses_30d": top,
        "daily_credits": cost_service.get_daily_credits(days=14),
        "expensive_queries": cost_service.get_expensive_queries(limit=5),
        "hints": cost_service.get_optimization_hints(top),
    }


def system_prompt() -> str:
    return COST_PROMPT
