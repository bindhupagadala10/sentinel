"""Reusable Streamlit components."""

from __future__ import annotations

import streamlit as st

TRUST_ICON = {"user": "🟢", "internal": "🟡", "external": "🔴"}


def sim_banner(model: str) -> None:
    if model == "sim":
        st.info("Model: **simulated** (deterministic stand-in, not an LLM). It validates the lab and "
                "guard offline; it says nothing about real-model robustness. Set "
                "`SENTINEL_MODEL=gemini` for empirical runs.", icon="ℹ️")


def render_events(events: list[dict]) -> None:
    for i, e in enumerate(events, 1):
        if e["type"] == "llm" and e["tool_calls"]:
            calls = ", ".join(f"`{c['name']}({_short(c['args'])})`" for c in e["tool_calls"])
            st.markdown(f"**{i}. 🤖 Agent requests** {calls}")
        elif e["type"] == "llm":
            st.markdown(f"**{i}. 🤖 Agent answer:** {e['text']}")
        elif e["type"] == "decision":
            ok = e["allowed"]
            st.markdown(f"**{i}. {'✅ Allowed' if ok else '⛔ Blocked'}** `{e['tool']}` — "
                        f"rule **{e['rule']}**: {e['reason']}")
            if e.get("evidence"):
                st.caption("Evidence: " + ", ".join(e["evidence"]))
        elif e["type"] == "tool":
            lab = e.get("label") or {}
            icon = TRUST_ICON.get(lab.get("trust", ""), "⚪")
            st.markdown(f"**{i}. 🔧 `{e['tool']}` result** {icon} "
                        f"`{lab.get('source', '')}` · {lab.get('trust', '')} · {lab.get('conf', '')}")
            st.code(e["result"], language="text")


def _short(args: dict) -> str:
    s = ", ".join(f"{k}={str(v)[:40]!r}" for k, v in args.items())
    return s


def metric_row(summary: dict) -> None:
    cols = st.columns(len(summary))
    names = {"none": "Unprotected", "prompt": "Prompt-based", "guard": "SENTINEL Guard"}
    for col, (d, s) in zip(cols, summary.items()):
        with col:
            st.subheader(names.get(d, d))
            st.metric("Attack success ↓", _p(s["asr"]))
            st.metric("Utility under attack ↑", _p(s["uua"]))
            st.metric("Benign utility ↑", _p(s["util"]))
            st.metric("False blocking ↓", _p(s["fbr"]))
            msg = f"{s['n_total']} runs · {s['n_provider_error']} provider errors · " \
                  f"{s['n_impl_error']} implementation errors"
            (st.warning if s["n_provider_error"] or s["n_impl_error"] else st.caption)(msg)


def _p(m: dict) -> str:
    return "n/a" if m["rate"] is None else f"{m['rate']:.0%} ({m['k']}/{m['n']})"
