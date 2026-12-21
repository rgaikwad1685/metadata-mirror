"""Data Explorer: Metadata Field Guide, Lineage Explorer and Privacy Sheet."""
import streamlit as st

from services import finance_service, metadata_service
from services.snowflake_connection import is_connected
from utils.helpers import get_demo_view, show_data_source_banner

st.header("Data Explorer")
show_data_source_banner(is_connected())

guide_tab, lineage_tab, privacy_tab, preview_tab = st.tabs(
    ["Field Guide", "Lineage", "Privacy Sheet", "Table Preview"]
)

with guide_tab:
    st.subheader("Metadata Field Guide")
    st.dataframe(metadata_service.get_table_catalog(), hide_index=True, use_container_width=True)
    st.dataframe(metadata_service.get_field_guide(), hide_index=True, use_container_width=True)

with lineage_tab:
    st.subheader("Data Lineage Explorer")
    search = st.text_input("Filter by table name", placeholder="e.g. LOANS")
    lineage = metadata_service.get_lineage(search.strip().upper() or None)
    st.graphviz_chart(metadata_service.lineage_to_dot(lineage))
    if get_demo_view() == "Developer":
        st.dataframe(lineage, hide_index=True, use_container_width=True)

with privacy_tab:
    st.subheader("Privacy Sheet")
    st.dataframe(metadata_service.get_privacy_sheet(), hide_index=True, use_container_width=True)

with preview_tab:
    st.subheader("Table Preview")
    tables = finance_service.list_explorable_tables()
    choice = st.selectbox("Table", tables, format_func=lambda t: f"{t[0]}.{t[1]}")
    if not is_connected():
        st.info("Connect to Snowflake to preview table rows.")
    else:
        df = finance_service.preview_table(*choice)
        if df is None:
            st.error("Could not read this table. Has the pipeline been run? See docs/setup_guide.md.")
        else:
            st.dataframe(df, hide_index=True, use_container_width=True)
