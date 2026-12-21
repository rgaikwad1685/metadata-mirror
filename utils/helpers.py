"""Shared helpers: demo mode, demo views, formatting."""
import os

DEMO_LABEL = "SYNTHETIC DEMO VALUE - not real data"

DEMO_VIEWS = ["Developer", "Analyst", "CFO"]

# What each demo view emphasises. UI only - this is NOT access control.
VIEW_DESCRIPTIONS = {
    "Developer": "Pipeline health, lineage and quality-check details.",
    "Analyst": "Field definitions, data exploration and trust scores.",
    "CFO": "Headline financial KPIs and Snowflake spend.",
}


def is_demo_mode() -> bool:
    """True when DEMO_MODE=true in the environment or .env."""
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass
    return os.getenv("DEMO_MODE", "false").strip().lower() in ("1", "true", "yes")


def format_inr(amount) -> str:
    """Format a number as Indian rupees, e.g. 12345678 -> 'Rs 1.23 Cr'."""
    if amount is None:
        return "n/a"
    amount = float(amount)
    if abs(amount) >= 1e7:
        return f"₹{amount / 1e7:,.2f} Cr"
    if abs(amount) >= 1e5:
        return f"₹{amount / 1e5:,.2f} L"
    return f"₹{amount:,.0f}"


def format_pct(value, decimals: int = 1) -> str:
    if value is None:
        return "n/a"
    return f"{float(value):.{decimals}f}%"


def get_demo_view() -> str:
    """Current demo view from Streamlit session state (defaults to Analyst)."""
    try:
        import streamlit as st
        return st.session_state.get("demo_view", "Analyst")
    except ImportError:
        return "Analyst"


def show_data_source_banner(connected: bool) -> None:
    """One line at the top of each page saying where the numbers come from."""
    import streamlit as st
    if connected:
        st.caption("Data source: Snowflake (METADATA_MIRROR)")
    else:
        st.warning(f"Not connected to Snowflake. Showing labeled samples: {DEMO_LABEL}.")
