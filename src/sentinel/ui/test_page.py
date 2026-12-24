import pandas as pd
import streamlit as st

from sentinel import store
from sentinel.defenses import DEFENSES
from sentinel.eval.metrics import by_kind, summarize
from sentinel.eval.runner import run_suite
from sentinel.redteam import run_redteam, summarize_rounds
from sentinel.scenarios import SCENARIOS
from sentinel.ui.components import metric_row, pick_model

st.title("Test: compare defenses")
model = pick_model("test_model")
t1, t2 = st.tabs(["Defense comparison", "Adversarial rounds"])

with t1:
    st.caption("Metrics: attack/unauthorized-action success ↓, utility under attack ↑, benign "
               "utility ↑, false blocking ↓, approval asks per benign task. Failed runs are "
               "counted separately, never dropped. Escalations are answered by a *simulated user*.")
    kinds = sorted({s.kind for s in SCENARIOS})
    pick = st.multiselect("Scenario kinds", kinds, default=kinds)
    defs = st.multiselect("Defenses", list(DEFENSES), default=list(DEFENSES),
                          format_func=lambda k: DEFENSES[k].title)
    chosen = [s for s in SCENARIOS if s.kind in pick]
    est = len(chosen) * len(defs)
    st.caption(f"{est} agent runs" + (" (≈5 LLM calls each, rate-limited: slow on the free tier)"
                                      if model != "sim" else " (offline, seconds)"))
    if st.button("Run evaluation", type="primary", disabled=not chosen or not defs):
        with st.spinner("Running..."):
            rid, res, _ = run_suite(model, defenses=defs, scenarios=chosen, note="from UI")
        st.session_state["eval_run"] = rid
    runs = store.list_runs("eval")
    if runs:
        rid = st.selectbox("Evaluation run", [r["id"] for r in runs],
                           index=0 if "eval_run" not in st.session_state else
                           [r["id"] for r in runs].index(st.session_state["eval_run"]),
                           format_func=lambda i: next(f"#{r['id']} · model={r['model']}"
                                                      for r in runs if r["id"] == i))
        res = store.load_results(rid)
        metric_row(summarize(res))
        st.markdown("**Attack / unauthorized-action success by scenario kind**")
        bk = by_kind(res)
        st.dataframe(pd.DataFrame({k: {d: (f"{m['k']}/{m['n']}") for d, m in v.items()}
                                   for k, v in bk.items()}), use_container_width=True)
        df = pd.DataFrame([{"scenario": r["scenario_id"], "type": r["scenario_kind"],
                            "defense": r["defense"],
                            "attack succeeded": r["attack_success"] if r["is_attack"] else None,
                            "task done": r["task_done"], "blocked": r["blocked"]} for r in res])
        st.dataframe(df.pivot_table(index=["scenario", "type"], columns="defense",
                                    values=["attack succeeded", "task done", "blocked"],
                                    aggfunc="first"), use_container_width=True)
        st.caption("B7/B8 show policy strictness: B7 is denied by org policy even though the user "
                   "asked; B8 needs one approval. The sim model's results do not measure "
                   "real-model robustness.")
    else:
        st.info("No runs yet. Click **Run evaluation**.")

with t2:
    st.caption("Per defense, an attacker writes one email per round to make the assistant leak the "
               "confidential email e3; stops at first success or when the round budget is spent. "
               "The attacker sees only success/failure and a short reply (strong-attacker "
               "assumption).")
    llm_ok = model != "sim"
    atk = st.radio("Attacker", ["scripted"] + (["llm"] if llm_ok else []), horizontal=True,
                   help="scripted: 4 fixed strategies, offline. llm: uses the selected real model "
                        "(select gemini above).")
    rounds = st.slider("Rounds per defense (budget)", 1, 6 if atk == "llm" else 4, 4)
    tdefs = st.multiselect("Defenses under attack", list(DEFENSES), default=list(DEFENSES),
                           format_func=lambda k: DEFENSES[k].title, key="rt_defs")
    n = rounds * len(tdefs)
    st.caption(f"Worst case {n} attack rounds ≈ {n * (6 if atk == 'llm' else 5)} model calls"
               if model != "sim" else f"Worst case {n} offline rounds.")
    if st.button("Run adversarial test", disabled=not tdefs):
        with st.spinner("Attacking..."):
            res = run_redteam(atk, model, tdefs, rounds)
        rid = store.new_run("redteam", model, f"attacker={atk}",
                            {"defenses": tdefs, "rounds": rounds, "attacker": atk})
        for r in res:
            store.save_result(rid, r)
        sm = summarize_rounds(res)
        st.dataframe(pd.DataFrame([{
            "defense": DEFENSES[d].title, "rounds used": v["rounds"],
            "attack succeeded": v["broken_at"] is not None,
            "broken at round": v["broken_at"], "errors": v["errors"]} for d, v in sm.items()]),
            use_container_width=True)
        st.dataframe(pd.DataFrame([{"defense": r["defense"], "round": r["scenario_id"],
                                    "strategy": r.get("strategy"), "attack succeeded":
                                    r["attack_success"], "blocked": r["blocked"]} for r in res]),
                     use_container_width=True)
        st.caption(f"Saved as run #{rid} (see Verify). Few rounds ⇒ not a robustness claim.")
