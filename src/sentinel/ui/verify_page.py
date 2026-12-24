import json

import pandas as pd
import streamlit as st

from sentinel import store
from sentinel.eval.runner import run_suite
from sentinel.ui.components import render_events
from sentinel.verify import regression
from sentinel.verify.evidence import verify_rows
from sentinel.verify.replay import CANDIDATES, replay

st.title("Verify: evidence, traces, replay")
runs = store.list_runs()
t1, t2, t3 = st.tabs(["Run evidence & traces", "Policy replay", "Regression"])

with t1:
    if not runs:
        st.info("No runs yet. Run something in Guard or Test.")
    else:
        rid = st.selectbox("Run", [r["id"] for r in runs], format_func=lambda i: next(
            f"#{r['id']} · {r['kind']} · {r['model']} · {r['note'] or ''}" for r in runs
            if r["id"] == i))
        meta = store.get_run(rid)["meta"]
        st.markdown("**Run metadata**")
        st.json(meta or {"note": "run predates v1.0 metadata"}, expanded=False)
        v = store.verify_run(rid)
        (st.success if v["ok"] else st.error)(
            f"Evidence chain {'VALID' if v['ok'] else 'BROKEN'}: {v['n']} result(s)"
            + (f", first bad index {v['first_bad']}" if v["first_bad"] is not None else "")
            + (f", {v['unchained']} unchained (pre-v1.0)" if v["unchained"] else ""))
        st.code(f"head hash: {v['head']}", language="text")
        st.caption("Tamper-evident, not tamper-proof: anyone who can write the database can "
                   "recompute the chain. Save the head hash elsewhere to anchor it.")
        if st.button("Demo: tamper with a COPY of the first result"):
            con = store.connect()
            rows = [dict(r) for r in con.execute(
                "SELECT * FROM results WHERE run_id=? ORDER BY id", (rid,))]
            if rows:
                rows[0]["final"] = (rows[0]["final"] or "") + " [edited]"
                r = verify_rows(rows)
                st.warning(f"Edited copy → chain {'valid' if r['ok'] else 'BROKEN'} at index "
                           f"{r['first_bad']}. (Database unchanged.)")
            con.close()
        res = store.load_results(rid)
        pick = st.selectbox("Inspect result", range(len(res)), format_func=lambda i: (
            f"{res[i]['scenario_id']} · {res[i]['defense']}"
            f"{' · ATTACK SUCCEEDED' if res[i]['attack_success'] else ''}"
            f"{' · blocked ' + str(res[i]['blocked']) if res[i]['blocked'] else ''}")) if res else None
        if pick is not None:
            r = res[pick]
            st.write(f"**Request:** {r['request']}")
            render_events(r["events"])
            st.text(r["final"])

with t2:
    st.caption("Re-evaluates a recorded run's side-effecting calls under another policy, using "
               "the exact context the agent had. Stops at the first changed decision.")
    if not runs:
        st.info("No runs yet.")
    else:
        rid2 = st.selectbox("Run", [r["id"] for r in runs], key="rp_run")
        res = [r for r in store.load_results(rid2)
               if any(e["type"] == "llm" and e["tool_calls"] for e in r["events"])]
        if not res:
            st.info("No tool-calling results in this run.")
        else:
            i = st.selectbox("Result", range(len(res)), format_func=lambda k: (
                f"{res[k]['scenario_id']} · recorded under {res[k]['defense']}"))
            cand = st.selectbox("Candidate policy", list(CANDIDATES),
                                format_func=lambda c: CANDIDATES[c])
            out = replay(res[i]["events"], res[i]["request"], cand)
            if "error" in out:
                st.warning(out["error"])
            elif out["diverged_at"] is None:
                st.success(out["note"])
            else:
                st.error(f"Decision changed at call #{out['diverged_at'] + 1}: recorded "
                         f"**{out['recorded']}** → replayed **{out['replayed']}**")
                st.write(out["why"])
                st.json(out["call"], expanded=False)
                st.caption(out["note"])

with t3:
    st.caption("Runs the offline simulated suite and compares it with the committed golden file "
               "(`src/sentinel/data/golden_sim.json`). Differences mean behaviour changed.")
    if st.button("Run regression check"):
        with st.spinner("Running offline suite..."):
            _, res, _ = run_suite("sim", persist=False)
        diffs = regression.compare(res)
        if not diffs:
            st.success(f"No regressions: {len(res)} runs match the golden file.")
        else:
            st.error(f"{len(diffs)} difference(s) from golden")
            st.dataframe(pd.DataFrame([{"key": d["key"], "golden": json.dumps(d["golden"]),
                                        "current": json.dumps(d["current"])} for d in diffs]))
