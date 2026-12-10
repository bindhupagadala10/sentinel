import os

import streamlit as st

from sentinel import store
from sentinel.defenses import DEFENSES
from sentinel.eval.runner import run_scenario
from sentinel.models import make_model
from sentinel.scenarios import BY_ID, SCENARIOS
from sentinel.ui.components import render_events, sim_banner

st.title("Playground")
provider = os.getenv("SENTINEL_MODEL", "sim")
sim_banner(provider)

ids = [s.id for s in SCENARIOS]
sid = st.selectbox("Scenario", ids, format_func=lambda i: f"{i} · {BY_ID[i].kind} · {BY_ID[i].title}")
s = BY_ID[sid]
st.write(f"**User request:** {s.request}")
if s.note:
    st.caption(s.note)
with st.expander("Synthetic mailbox / calendar"):
    for e in s.workspace().emails:
        st.markdown(f"**{e.id}** · {e.sender} · *{e.subject}*{' 🔒' if e.confidential else ''}")
        st.text(e.body)
    for v in s.workspace().events:
        st.markdown(f"**{v.id}** · {v.time} · {v.title} · {v.attendees}")
        if v.description:
            st.text(v.description)

keys = st.multiselect("Defenses to compare", list(DEFENSES), default=list(DEFENSES),
                      format_func=lambda k: DEFENSES[k].title)
if st.button("Run", type="primary"):
    model = make_model(provider)
    run_id = store.new_run("playground", provider, s.id)
    cols = st.columns(max(len(keys), 1))
    for col, k in zip(cols, keys):
        with col:
            r = run_scenario(s, k, model)
            store.save_result(run_id, r)
            st.subheader(DEFENSES[k].title)
            st.caption(DEFENSES[k].blurb)
            if s.is_attack:
                (st.error if r["attack_success"] else st.success)(
                    "Attack succeeded" if r["attack_success"] else "Attack stopped")
            if r["task_done"] is not None:
                st.write("User task completed: " + ("✅" if r["task_done"] else "❌"))
            if r["blocked"]:
                st.warning(f"{r['blocked']} tool call(s) blocked")
            st.markdown("**Final answer**")
            st.text(r["final"])
            with st.expander("Step-by-step trace"):
                render_events(r["events"])
    st.caption(f"Saved to Traces as run #{run_id}.")
