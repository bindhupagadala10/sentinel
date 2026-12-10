"""SENTINEL Streamlit app entrypoint: streamlit run src/sentinel/ui/app.py"""

import streamlit as st

st.set_page_config(page_title="SENTINEL", page_icon="🛡️", layout="wide")
nav = st.navigation([
    st.Page("playground.py", title="Playground", icon="🧪", default=True),
    st.Page("traces.py", title="Traces", icon="🔍"),
    st.Page("results.py", title="Results", icon="📊"),
])
st.sidebar.title("🛡️ SENTINEL")
st.sidebar.caption("Prompt Injection Lab & Guard · v0.1 · synthetic data only")
nav.run()
