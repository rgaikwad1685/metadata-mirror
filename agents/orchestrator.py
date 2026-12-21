"""One AI assistant with three capabilities: metadata, data trust, cost.

Flow: route the question -> run that capability's approved read-only queries
-> send question + results to Snowflake Cortex COMPLETE -> return the answer.
"""
import json
import os

from agents import cost_agent, metadata_agent, trust_agent
from agents.prompts import BASE_PROMPT
from services.snowflake_connection import run_query

CAPABILITIES = {
    "metadata": metadata_agent,
    "trust": trust_agent,
    "cost": cost_agent,
}

ROUTING_KEYWORDS = {
    "cost": ["cost", "credit", "warehouse", "spend", "expensive", "optimi", "bill"],
    "trust": ["trust", "quality", "check", "fresh", "stale", "complete", "fail", "null", "duplicate"],
    "metadata": ["table", "column", "field", "lineage", "source", "privacy", "pii", "mean", "definition"],
}

MAX_ROWS_PER_TABLE = 25


def route(question: str) -> str:
    """Pick a capability by keyword count. Defaults to metadata.

    TODO: replace with a Cortex classification call if keywords prove too crude.
    """
    text = question.lower()
    scores = {name: sum(word in text for word in words) for name, words in ROUTING_KEYWORDS.items()}
    best = max(scores, key=scores.get)
    return best if scores[best] > 0 else "metadata"


def _context_to_text(context: dict) -> str:
    parts = []
    for key, value in context.items():
        if hasattr(value, "head"):  # DataFrame
            value = value.head(MAX_ROWS_PER_TABLE).to_dict("records")
        parts.append(f"## {key}\n{json.dumps(value, default=str)}")
    return "\n\n".join(parts)


def build_prompt(question: str, capability: str, context: dict) -> str:
    agent = CAPABILITIES[capability]
    return (
        f"{BASE_PROMPT}\n\n{agent.system_prompt()}\n\n"
        f"# Data from approved queries\n{_context_to_text(context)}\n\n"
        f"# Question\n{question}"
    )


def call_cortex(prompt: str) -> str | None:
    """Call SNOWFLAKE.CORTEX.COMPLETE. Returns None when Snowflake is unavailable."""
    model = os.getenv("CORTEX_MODEL", "mistral-large2")
    df = run_query("SELECT SNOWFLAKE.CORTEX.COMPLETE(?, ?) AS answer", params=[model, prompt])
    if df is None or df.empty:
        return None
    return str(df.iloc[0, 0])


def answer(question: str) -> dict:
    """Answer one question. Returns capability, answer text and the raw context."""
    capability = route(question)
    agent = CAPABILITIES[capability]
    context = agent.gather_context(question)
    reply = call_cortex(build_prompt(question, capability, context))
    if reply is None:
        reply = (
            f"[Demo mode] Snowflake Cortex is not connected, so {agent.NAME} can't "
            "write an answer. The data it would use is shown below."
        )
    return {"capability": capability, "agent": agent.NAME, "answer": reply, "context": context}
