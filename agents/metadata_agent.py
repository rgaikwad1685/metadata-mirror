"""Metadata capability: tables, columns, lineage, privacy."""
from agents.prompts import METADATA_PROMPT
from services import metadata_service

NAME = "Metadata Agent"


def gather_context(question: str) -> dict:
    """Run the approved read-only metadata queries.

    TODO: pick a table name out of the question and pass it to the filters
    so the prompt stays small.
    """
    return {
        "field_guide": metadata_service.get_field_guide(),
        "lineage": metadata_service.get_lineage(),
        "privacy": metadata_service.get_privacy_sheet(),
    }


def system_prompt() -> str:
    return METADATA_PROMPT
