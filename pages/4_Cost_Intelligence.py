"""Cost Intelligence: Snowflake credit consumption."""
import streamlit as st

from services import cost_service
from services.snowflake_connection import is_connected
from utils.helpers import get_demo_view, show_data_source_banner

st.header("Snowflake Cost Intelligence")
show_data_source_banner(is_connected())
st.caption("Source: SNOWFLAKE.ACCOUNT_USAGE (can lag by a few hours).")

days = st.slider("Days", min_value=7, max_value=90, value=30, step=7)
daily = cost_service.get_daily_credits(days)
top = cost_service.get_top_warehouses()

c1, c2 = st.columns(2)
c1.metric(f"Credits, last {days} days", f"{daily['CREDITS_USED'].sum():,.2f}" if not daily.empty else "n/a")
c2.metric("Top warehouse", top.iloc[0]["WAREHOUSE_NAME"] if not top.empty else "n/a")

st.subheader("Daily credits by warehouse")
st.bar_chart(daily, x="USAGE_DATE", y="CREDITS_USED", color="WAREHOUSE_NAME")

st.subheader("Most expensive warehouses (30 days)")
st.dataframe(top, hide_index=True, use_container_width=True)

st.subheader("Optimization hints")
hints = cost_service.get_optimization_hints(top)
for hint in hints or ["No hints yet."]:
    st.write(f"- {hint}")

if get_demo_view() == "Developer":
    st.subheader("Longest-running queries (7 days)")
    st.dataframe(cost_service.get_expensive_queries(), hide_index=True, use_container_width=True)
