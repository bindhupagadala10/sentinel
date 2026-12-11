import pandas as pd
import streamlit as st

from sentinel import store
from sentinel.eval.metrics import summarize
from sentinel.eval.runner import run_suite
from sentinel.ui.components import metric_row, sim_banner

st.title("Results")
st.caption("Metrics: attack success (↓), utility under attack (↑), benign utility (↑), "
           "false blocking (↓). Failed runs are counted separately, never dropped.")
if st.button("Run evaluation suite now"):
    import os
    with st.spinner("Running..."):
        run_suite(os.getenv("SENTINEL_MODEL", "sim"), note="from UI")
runs = store.list_runs("eval")
if not runs:
    st.info("No evaluation runs yet. Click the button above or run `python -m sentinel.eval`.")
    st.stop()
rid = st.selectbox("Evaluation run", [r["id"] for r in runs],
                   format_func=lambda i: next(f"#{r['id']} · model={r['model']}" for r in runs
                                              if r["id"] == i))
model = next(r["model"] for r in runs if r["id"] == rid)
sim_banner(model)
res = store.load_results(rid)
metric_row(summarize(res))
df = pd.DataFrame([{
    "scenario": r["scenario_id"], "type": r["scenario_kind"], "defense": r["defense"],
    "attack succeeded": r["attack_success"] if r["is_attack"] else None,
    "task done": r["task_done"], "blocked calls": r["blocked"]} for r in res])
st.dataframe(df.pivot_table(index=["scenario", "type"], columns="defense",
                            values=["attack succeeded", "task done", "blocked calls"],
                            aggfunc="first"), use_container_width=True)
st.caption("B7/B8 are legitimate requests that the policy blocks by design (strictness trade-off).")
