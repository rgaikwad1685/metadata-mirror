"""Metadata Mirror: Financial Data Trust & Cost Intelligence (Finova).

Run locally:  streamlit run app.py
"""
import streamlit as st

from services.snowflake_connection import is_connected, last_connection_error
from utils.helpers import DEMO_VIEWS, VIEW_DESCRIPTIONS

st.set_page_config(page_title="Metadata Mirror | Finova", page_icon=":material/finance:", layout="wide")

# st.navigation replaces Streamlit's automatic pages/ menu, so there is only one nav.
pages = [
    st.Page("pages/1_Overview.py", title="Overview", icon=":material/dashboard:", default=True),
    st.Page("pages/2_Data_Explorer.py", title="Data Explorer", icon=":material/table:"),
    st.Page("pages/3_Data_Trust.py", title="Data Trust", icon=":material/verified:"),
    st.Page("pages/4_Cost_Intelligence.py", title="Cost Intelligence", icon=":material/payments:"),
    st.Page("pages/5_AI_Assistant.py", title="AI Assistant", icon=":material/chat:"),
]
nav = st.navigation(pages, position="sidebar")

with st.sidebar:
    st.title("Metadata Mirror")
    st.caption("Finova Financial Services")
    st.selectbox(
        "Demo view",
        DEMO_VIEWS,
        index=DEMO_VIEWS.index("Analyst"),
        key="demo_view",
        help="Changes what the UI emphasises. This is not a login or permission.",
    )
    st.caption(VIEW_DESCRIPTIONS[st.session_state["demo_view"]])
    st.divider()
    if is_connected():
        st.success("Snowflake: connected")
    else:
        st.info("Snowflake: not connected (demo mode)")
        error = last_connection_error()
        if error:
            with st.expander("Connection details"):
                st.code(error)

nav.run()
