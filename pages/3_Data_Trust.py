"""Data Trust: Financial Data Trust Score, critical failures and quality checks."""
import pandas as pd
import streamlit as st

from services import trust_service
from services.snowflake_connection import is_connected
from utils.helpers import get_demo_view, show_data_source_banner

BAND_ICON = {"GREEN": ":green[GREEN]", "AMBER": ":orange[AMBER]", "RED": ":red[RED]"}

st.header("Data Trust")
show_data_source_banner(is_connected())

scores = trust_service.get_trust_scores()
results = trust_service.get_quality_results()
run = trust_service.get_latest_run()

for frame in (scores, results, run):
    if "DATA_LABEL" in frame and frame.empty and len(frame.columns):
        st.error("Live trust data is unavailable (query failed). Nothing below is a live result.")
        break

# Critical failures first, always visible regardless of score, band or evaluation state.
critical = scores[scores.get("CRITICAL_FAILURE_COUNT", pd.Series(dtype=int)).fillna(0) > 0] if not scores.empty else scores
if not critical.empty:
    names = "; ".join(f"{r.TABLE_NAME}: {r.CRITICAL_FAILURES}" for r in critical.itertuples())
    st.error(f"Critical reconciliation failures ({int(critical['CRITICAL_FAILURE_COUNT'].sum())}): {names}")

if run.empty:
    st.warning("No completed quality run yet. Trust is not evaluated.")
else:
    r = run.iloc[0]
    st.caption(f"Quality run {r['RUN_ID']} ({r['RULE_VERSION']}), {r['OBSERVED_CHECKS']} of "
               f"{r['EXPECTED_CHECKS']} checks, snapshot as-of: {r['SNAPSHOT_AS_OF'] or 'not configured'}")

evaluated = scores[scores["EVALUATION_STATUS"] == "EVALUATED"] if "EVALUATION_STATUS" in scores else scores.iloc[0:0]
not_evaluated = scores[scores["EVALUATION_STATUS"] != "EVALUATED"] if "EVALUATION_STATUS" in scores else scores.iloc[0:0]
failed = results[results["STATUS"] == "FAIL"] if "STATUS" in results else results.iloc[0:0]

c1, c2, c3, c4 = st.columns(4)
c1.metric("Tables evaluated", f"{len(evaluated)} of {len(scores)}")
c2.metric("Not evaluated", len(not_evaluated))
c3.metric("Checks failed", len(failed))
c4.metric("Critical failures", int(scores["CRITICAL_FAILURE_COUNT"].fillna(0).sum()) if "CRITICAL_FAILURE_COUNT" in scores else 0)

st.subheader("Trust score by table")
if scores.empty:
    st.warning("No trust scores available. This is not a healthy result; run the quality checks.")
else:
    view = scores.assign(
        SCORE=scores["TRUST_SCORE"].map(lambda v: "Not evaluated" if pd.isna(v) else f"{v:.1f} / 100"),
        BAND=scores["TRUST_BAND"].map(lambda b: BAND_ICON.get(b, "Not evaluated") if isinstance(b, str) else "Not evaluated"),
    )
    st.dataframe(view[["TABLE_NAME", "SCORE", "BAND", "EVALUATION_STATUS", "CRITICAL_FAILURE_COUNT",
                       "NOT_EVALUATED_REASONS"] + (["DATA_LABEL"] if "DATA_LABEL" in view else [])],
                 hide_index=True, width="stretch")
    for row in not_evaluated.itertuples():
        st.info(f"{row.TABLE_NAME} is not evaluated: {row.NOT_EVALUATED_REASONS}")

st.subheader("Failed checks")
if results.empty:
    st.warning("No check results for the latest run. Absence of results is not a pass.")
elif failed.empty:
    st.success("No failed checks in the latest completed run.")
else:
    st.dataframe(failed, hide_index=True, width="stretch")

st.subheader("Failed records")
if not failed.empty:
    check = st.selectbox("Check", sorted(failed["CHECK_NAME"].unique()))
    st.dataframe(trust_service.get_failed_records(check_name=check, limit=200), hide_index=True, width="stretch")
else:
    st.caption("No failed records in the latest completed run.")

st.subheader("Freshness")
st.dataframe(trust_service.get_freshness(), hide_index=True, width="stretch")

with st.expander("How the trust score is calculated"):
    st.write({k: f"{int(v * 100)}%" for k, v in trust_service.TRUST_WEIGHTS.items()})
    st.write("Green 95 to 100, Amber 80 to below 95, Red below 80 (unrounded score). "
             "Any missing required check means Not evaluated. Critical failures are always shown.")

if get_demo_view() == "Developer":
    st.subheader("All check results")
    st.dataframe(results, hide_index=True, width="stretch")
    if is_connected() and st.button("Run quality checks now"):
        with st.spinner("Running checks..."):
            out = trust_service.run_quality_checks()
        st.write(out if out is not None else "Run failed. Is AUDIT.RUN_QUALITY_CHECKS deployed?")
