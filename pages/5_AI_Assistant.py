"""AI Assistant: chat over metadata, trust and cost data via Snowflake Cortex."""
import streamlit as st

from agents import orchestrator
from services.snowflake_connection import is_connected
from utils.helpers import show_data_source_banner

st.header("AI Assistant")
show_data_source_banner(is_connected())
st.caption("Answers come only from approved read-only queries. Try: "
           "\"Which tables have the lowest trust score?\" or \"What does PRINCIPAL_AMOUNT mean?\"")

if "messages" not in st.session_state:
    st.session_state.messages = []

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])

question = st.chat_input("Ask about tables, data trust or Snowflake cost")
if question:
    st.session_state.messages.append({"role": "user", "content": question})
    with st.chat_message("user"):
        st.markdown(question)

    with st.chat_message("assistant"):
        with st.spinner("Thinking..."):
            result = orchestrator.answer(question)
        st.caption(f"Answered by: {result['agent']}")
        st.markdown(result["answer"])
        with st.expander("Data used"):
            for name, value in result["context"].items():
                st.write(f"**{name}**")
                if hasattr(value, "head"):
                    st.dataframe(value, hide_index=True)
                else:
                    st.write(value)

    st.session_state.messages.append({"role": "assistant", "content": result["answer"]})
