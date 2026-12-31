"""Data Explorer: Metadata Field Guide, Lineage Explorer and Privacy Sheet."""
import streamlit as st

from services import finance_service, metadata_service
from services.snowflake_connection import is_connected
from utils.helpers import get_demo_view, show_data_source_banner

st.header("Data Explorer")
show_data_source_banner(is_connected())


def _label_note(df):
    """Show the data label (demo or unavailable) above a table instead of hiding it."""
    if df is not None and "DATA_LABEL" in df:
        labels = df["DATA_LABEL"].dropna()
        st.warning(str(labels.iloc[0]) if len(labels) else metadata_service.UNAVAILABLE_LABEL)


guide_tab, lineage_tab, privacy_tab, preview_tab = st.tabs(
    ["Field Guide", "Lineage", "Privacy Sheet", "Table Preview"]
)

with guide_tab:
    st.subheader("Metadata Field Guide")
    catalog = metadata_service.get_table_catalog()
    _label_note(catalog)
    st.dataframe(catalog, hide_index=True, width="stretch")
    schema = st.selectbox("Schema", ["All", *metadata_service.CATALOG_SCHEMAS])
    columns = metadata_service.get_column_catalog(None if schema == "All" else schema)
    guide = metadata_service.build_field_guide(columns, metadata_service.get_field_guide())
    _label_note(columns)
    documented = (guide["DESCRIPTION_SOURCE"] != "NOT_DOCUMENTED").sum() if not guide.empty else 0
    st.caption(f"{documented} of {len(guide)} columns have a description. "
               "Undocumented columns are shown as NOT_DOCUMENTED, never guessed.")
    st.dataframe(guide, hide_index=True, width="stretch")

with lineage_tab:
    st.subheader("Data Lineage Explorer")
    st.caption("Object-level lineage only. Edges are checked against SNOWFLAKE.ACCOUNT_USAGE.OBJECT_DEPENDENCIES "
               "(can lag about 3 hours). Dashed = not found in recorded dependencies.")
    deps = metadata_service.get_object_dependencies()
    _label_note(deps)
    verified = metadata_service.verify_lineage(metadata_service.pipeline_edges(), deps)
    pipeline = st.selectbox("Pipeline", ["All", *metadata_service.PIPELINE_LINEAGE])
    if pipeline != "All":
        chain = metadata_service.PIPELINE_LINEAGE[pipeline]
        verified = verified[verified["SOURCE_OBJECT"].isin(chain) & verified["TARGET_OBJECT"].isin(chain)]
    st.graphviz_chart(metadata_service.lineage_to_dot(verified))
    st.dataframe(verified, hide_index=True, width="stretch")
    if get_demo_view() == "Developer":
        st.markdown("**Declared lineage (GOVERNANCE.LINEAGE_MAP)**")
        search = st.text_input("Filter by table name", placeholder="e.g. LOANS")
        st.dataframe(metadata_service.get_lineage(search.strip().upper() or None), hide_index=True, width="stretch")
        st.markdown("**All recorded dependencies**")
        st.dataframe(deps, hide_index=True, width="stretch")

with privacy_tab:
    st.subheader("Privacy Sheet")
    st.caption("Roles shown are direct grants visible to the current role; inherited access is not expanded. "
               "This sheet does not claim any user can or cannot view a column beyond these verified grants.")
    sheet = metadata_service.get_privacy_sheet()
    _label_note(sheet)
    unmasked = sheet[sheet["MASKING_POLICY"] == "None applied"] if not sheet.empty else sheet
    if len(unmasked):
        st.error(f"{len(unmasked)} sensitive columns have no masking policy.")
    st.dataframe(sheet, hide_index=True, width="stretch")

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
            st.dataframe(df, hide_index=True, width="stretch")
