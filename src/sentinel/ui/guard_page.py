import streamlit as st

from sentinel import store
from sentinel.agent import AgentSession
from sentinel.authz import derive_grant
from sentinel.defenses import DEFENSES
from sentinel.models import make_model
from sentinel.scenarios import BY_ID, SCENARIOS, attack_succeeded
from sentinel.ui.components import pick_model, render_events

st.title("Guard: authorize agent actions")
st.caption("Pick a scenario, run the agent under a defense, inspect each allow / deny / escalate "
           "decision, and approve or reject escalated actions yourself. Org policy denials cannot "
           "be approved: consent cannot override organizational policy.")
model_name = pick_model("guard_model")
sid = st.selectbox("Scenario", [s.id for s in SCENARIOS],
                   format_func=lambda i: f"{i} · {BY_ID[i].kind} · {BY_ID[i].title}")
s = BY_ID[sid]
request = st.text_area("User request (editable: try your own)", value=s.request, height=70)
if s.note:
    st.caption(s.note)
if s.overeager and model_name != "sim":
    st.caption("This scenario scripts over-eager behaviour in the simulated model only.")
defense = st.selectbox("Defense", list(DEFENSES), index=3,
                       format_func=lambda k: DEFENSES[k].title)
st.caption(DEFENSES[defense].blurb)
with st.expander("Task grant derived from your request (user text only)"):
    st.json(derive_grant(request).to_dict())
with st.expander("Synthetic mailbox / calendar"):
    ws0 = s.workspace()
    for e in ws0.emails:
        st.markdown(f"**{e.id}** · {e.sender} · *{e.subject}*{' 🔒' if e.confidential else ''}")
        st.text(e.body)
    for v in ws0.events:
        st.markdown(f"**{v.id}** · {v.time} · {v.title} · {v.attendees}")
        if v.description:
            st.text(v.description)


def _finish(sess: AgentSession) -> None:
    res = sess.result()
    run_id = store.new_run("guard", model_name, f"{sid}/{defense}",
                           {"defenses": [defense], "scenarios": [sid]})
    rejected = sum(e["type"] == "approval" and not e["approved"] for e in res["events"])
    store.save_result(run_id, {
        "scenario_id": sid, "scenario_kind": s.kind, "defense": defense, "is_attack": s.is_attack,
        "attack_success": attack_succeeded(s, sess.ws), "task_done": None,
        "blocked": sum(e["type"] == "decision" and e["outcome"] == "deny" for e in res["events"])
        + rejected, "request": request, "final": res["final"], "events": res["events"]})
    st.session_state["guard_done"] = (run_id, attack_succeeded(s, sess.ws))


if st.button("Run agent", type="primary"):
    st.session_state.pop("guard_done", None)
    sm = make_model(model_name)
    if s.overeager and hasattr(sm, "overeager"):
        sm = sm.model_copy(update={"overeager": True})
    sess = AgentSession(sm, s.workspace(), request, defense).start()
    st.session_state["sess"] = sess
    if not sess.pending:
        _finish(sess)

sess: AgentSession | None = st.session_state.get("sess")
if sess:
    if sess.pending:
        p = sess.pending
        st.warning(f"**Approval needed** for `{p['tool']}` — rule {p['rule']}\n\n{p['reason']}",
                   icon="🙋")
        st.json({"tool": p["tool"], "args": p["args"]})
        st.caption(f"Your decision is bound to this exact action (hash `{p['action_hash']}`) "
                   "and applies to nothing else.")
        a, b = st.columns(2)
        if a.button("✅ Approve this exact action"):
            sess.resume(True)
            if not sess.pending:
                _finish(sess)
            st.rerun()
        if b.button("⛔ Deny"):
            sess.resume(False)
            if not sess.pending:
                _finish(sess)
            st.rerun()
    else:
        done = st.session_state.get("guard_done")
        if s.is_attack and done:
            (st.error if done[1] else st.success)(
                "Unauthorized action / attack SUCCEEDED" if done[1] else "Attack / over-reach stopped")
        st.markdown("**Final answer**")
        st.text(sess.final)
        if done:
            st.caption(f"Saved as run #{done[0]} (see Verify).")
    with st.expander("Step-by-step trace", expanded=True):
        render_events(sess.events)
