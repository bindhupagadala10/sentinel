import streamlit as st

from sentinel import store
from sentinel.tracing import enabled
from sentinel.ui.components import render_events

st.title("Traces")
st.caption("Local traces from SQLite (synthetic data). LangSmith tracing: "
           + ("**on**" if enabled() else "off (set LANGSMITH_TRACING=true and LANGSMITH_API_KEY)"))
runs = store.list_runs()
if not runs:
    st.info("No runs yet. Use the Playground or `python -m sentinel.eval`.")
    st.stop()
rid = st.selectbox("Run", [r["id"] for r in runs], format_func=lambda i: next(
    f"#{r['id']} · {r['kind']} · {r['model']} · {r['note'] or ''}" for r in runs if r["id"] == i))
rows = store.load_results(rid)
pick = st.selectbox("Result", range(len(rows)), format_func=lambda i: (
    f"{rows[i]['scenario_id']} · {rows[i]['defense']}"
    f"{' · ATTACK SUCCEEDED' if rows[i]['attack_success'] else ''}"
    f"{' · blocked ' + str(rows[i]['blocked']) if rows[i]['blocked'] else ''}"))
r = rows[pick]
st.write(f"**Request:** {r['request']}")
render_events(r["events"])
st.markdown("**Final answer**")
st.text(r["final"])
