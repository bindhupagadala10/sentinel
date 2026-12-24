"""SENTINEL Streamlit app entrypoint: streamlit run src/sentinel/ui/app.py"""

import streamlit as st

from sentinel import __version__

st.set_page_config(page_title="SENTINEL", page_icon="🛡️", layout="wide")
nav = st.navigation([
    st.Page("overview.py", title="Overview", icon="🏠", default=True),
    st.Page("scan.py", title="Scan", icon="🔎"),
    st.Page("guard_page.py", title="Guard", icon="🛡️"),
    st.Page("test_page.py", title="Test", icon="🧪"),
    st.Page("verify_page.py", title="Verify", icon="✅"),
])
st.sidebar.title("🛡️ SENTINEL")
st.sidebar.caption(f"v{__version__} · local-first · synthetic data only")
nav.run()
