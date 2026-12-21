"""Overview: Financial Overview Dashboard."""
import streamlit as st

from services import finance_service
from services.snowflake_connection import is_connected
from utils.helpers import format_inr, format_pct, get_demo_view, show_data_source_banner

st.header("Financial Overview")
show_data_source_banner(is_connected())

kpis = finance_service.get_financial_kpis()
if kpis.get("label"):
    st.caption(kpis["label"])

c1, c2, c3, c4 = st.columns(4)
c1.metric("Total disbursed", format_inr(kpis.get("total_disbursed")))
c2.metric("Active loans", f"{int(kpis.get('active_loans') or 0):,}")
c3.metric("Collection rate", format_pct(kpis.get("collection_rate_pct")))
c4.metric("Default rate", format_pct(kpis.get("default_rate_pct")))

left, right = st.columns(2)
with left:
    st.subheader("Portfolio by loan type")
    portfolio = finance_service.get_portfolio_by_type()
    st.bar_chart(portfolio, x="LOAN_TYPE", y="TOTAL_PRINCIPAL", color="STATUS")
with right:
    st.subheader("Monthly collections")
    collections = finance_service.get_monthly_collections()
    st.line_chart(collections, x="PAYMENT_MONTH", y=["AMOUNT_DUE", "AMOUNT_COLLECTED"])

if get_demo_view() in ("CFO", "Analyst"):
    st.subheader("Budget vs actual")
    st.dataframe(finance_service.get_budget_vs_actual(), hide_index=True, use_container_width=True)

if get_demo_view() == "Developer":
    with st.expander("Raw portfolio data"):
        st.dataframe(portfolio, hide_index=True, use_container_width=True)
