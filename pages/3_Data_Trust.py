"""Data Trust: Financial Data Trust Score and quality checks."""
import streamlit as st

from services import trust_service
from services.snowflake_connection import is_connected
from utils.helpers import get_demo_view, show_data_source_banner

st.header("Data Trust")
show_data_source_banner(is_connected())

scores = trust_service.get_trust_scores()
results = trust_service.get_quality_results()
failed = results[results["STATUS"] == "FAIL"] if "STATUS" in results else results.iloc[0:0]

c1, c2, c3 = st.columns(3)
c1.metric("Average trust score", f"{scores['TRUST_SCORE'].mean():.1f} / 100" if not scores.empty else "n/a")
c2.metric("Checks run", len(results))
c3.metric("Checks failed", len(failed))

st.subheader("Trust score by table")
st.bar_chart(scores, x="TABLE_NAME", y="TRUST_SCORE", horizontal=True)

st.subheader("Failed checks")
if failed.empty:
    st.success("No failed checks in the latest run.")
else:
    st.dataframe(failed, hide_index=True, use_container_width=True)

st.subheader("Freshness")
st.dataframe(trust_service.get_freshness(), hide_index=True, use_container_width=True)

with st.expander("How the trust score is calculated"):
    st.write({k: f"{int(v * 100)}%" for k, v in trust_service.TRUST_WEIGHTS.items()})

if get_demo_view() == "Developer":
    st.subheader("All check results")
    st.dataframe(results, hide_index=True, use_container_width=True)
    if is_connected() and st.button("Run quality checks now"):
        with st.spinner("Running checks..."):
            out = trust_service.run_quality_checks()
        st.write(out if out is not None else "Run failed. Is AUDIT.RUN_QUALITY_CHECKS deployed?")
