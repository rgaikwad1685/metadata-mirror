"""Cost Intelligence: Snowflake credit consumption (not billing)."""
import streamlit as st

from services import cost_service
from services.snowflake_connection import is_connected
from utils.helpers import get_demo_view, show_data_source_banner

st.header("Snowflake Cost Intelligence")
show_data_source_banner(is_connected())
st.caption(f"Source: SNOWFLAKE.ACCOUNT_USAGE. {cost_service.CREDITS_NOTE}")


def _label_note(df, what: str):
    if df is not None and "DATA_LABEL" in df:
        labels = df["DATA_LABEL"].dropna()
        label = str(labels.iloc[0]) if len(labels) else cost_service.UNAVAILABLE_LABEL
        st.warning(f"{what}: {label}")


st.subheader("Data availability")
status = cost_service.get_source_status()
st.dataframe(status, hide_index=True, width="stretch")
for _, row in status.iterrows():
    if row["STATUS"] == "DELAYED":
        st.info(f"{row['SOURCE']} is delayed: {row['DETAIL']}.")

days = st.slider("Days", min_value=7, max_value=90, value=30, step=7)
daily = cost_service.get_daily_credits(days)
monthly = cost_service.get_monthly_credits(3)
top = cost_service.get_top_warehouses()
metered = cost_service.get_metered_credits_daily(days)
idle = cost_service.idle_by_warehouse(metered if "DATA_LABEL" not in metered else None)

c1, c2, c3 = st.columns(3)
c1.metric(f"Query-attributed credits, {days} days",
          f"{daily['ATTRIBUTED_CREDITS'].sum():,.2f}" if not daily.empty else "n/a")
c2.metric("Top warehouse (attributed)", top.iloc[0]["WAREHOUSE_NAME"] if not top.empty else "n/a")
c3.metric(f"Metered warehouse credits, {days} days",
          f"{metered['CREDITS_USED'].sum():,.2f}" if not metered.empty else "Unavailable")
st.caption("Attributed credits exclude warehouse idle time, cloud services and queries under about 100 ms. "
           "Metered credits need the USAGE_VIEWER database role.")

st.subheader("Daily query-attributed credits by warehouse")
_label_note(daily, "Daily credits")
if not daily.empty:
    st.bar_chart(daily, x="USAGE_DATE", y="ATTRIBUTED_CREDITS", color="WAREHOUSE_NAME")

st.subheader("Monthly query-attributed credits")
_label_note(monthly, "Monthly credits")
st.dataframe(monthly, hide_index=True, width="stretch")

st.subheader("Most expensive warehouses (30 days, attributed)")
st.dataframe(top, hide_index=True, width="stretch")

st.subheader("Idle warehouse consumption")
if "DATA_LABEL" in metered and metered.empty:
    reason = next((r["DETAIL"] for _, r in status.iterrows() if r["SOURCE"] == "WAREHOUSE_METERING_HISTORY"), "")
    st.warning(f"Unavailable: idle time needs WAREHOUSE_METERING_HISTORY. {reason}")
else:
    _label_note(metered, "Metered credits")
    st.dataframe(idle, hide_index=True, width="stretch")

expensive = cost_service.get_expensive_queries()
settings = cost_service.get_warehouse_settings()
st.subheader("Recommendations")
st.caption("Recommendations only. This app never changes warehouse settings.")
hints = cost_service.get_optimization_hints(settings, top, idle, expensive)
for hint in hints or ["No recommendations from the available data."]:
    st.write(f"- {hint}")

if get_demo_view() == "Developer":
    st.subheader("Most expensive queries (7 days, attributed credits)")
    _label_note(expensive, "Expensive queries")
    st.dataframe(expensive, hide_index=True, width="stretch")
