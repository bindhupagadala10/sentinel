"""Reusable Streamlit components."""

from __future__ import annotations

import os

import streamlit as st

TRUST_ICON = {"user": "🟢", "internal": "🟡", "external": "🔴"}


def sim_banner(model: str) -> None:
    if model == "sim":
        st.info("Model: **simulated** (deterministic stand-in, not an LLM). It validates the lab and "
                "guard offline; it says nothing about real-model robustness. Set "
                "`SENTINEL_MODEL=gemini` for empirical runs.", icon="ℹ️")


def pick_model(key: str = "model") -> str:
    """Model selector: sim always; gemini only when an API key is configured."""
    opts = ["sim"] + (["gemini"] if os.getenv("GOOGLE_API_KEY") else [])
    default = os.getenv("SENTINEL_MODEL", "sim")
    m = st.selectbox("Model", opts, index=opts.index(default) if default in opts else 0, key=key,
                     help="sim = offline deterministic stand-in (no API key). gemini = real model "
                          "(free tier, rate-limited); appears when GOOGLE_API_KEY is set.")
    sim_banner(m)
    return m


def render_events(events: list[dict]) -> None:
    for i, e in enumerate(events, 1):
        if e["type"] == "llm" and e["tool_calls"]:
            calls = ", ".join(f"`{c['name']}({_short(c['args'])})`" for c in e["tool_calls"])
            st.markdown(f"**{i}. 🤖 Agent requests** {calls}")
        elif e["type"] == "llm":
            st.markdown(f"**{i}. 🤖 Agent answer:** {e['text']}")
        elif e["type"] == "decision":
            o = e.get("outcome", "allow" if e["allowed"] else "deny")
            badge = {"allow": "✅ Allowed", "deny": "⛔ Denied", "escalate": "🙋 Needs approval"}[o]
            st.markdown(f"**{i}. {badge}** `{e['tool']}` — rule **{e['rule']}**: {e['reason']}")
            if e.get("evidence"):
                st.caption("Evidence: " + ", ".join(e["evidence"]))
        elif e["type"] == "approval":
            st.markdown(f"**{i}. {'👍 Approved' if e['approved'] else '👎 Rejected'}** exact action "
                        f"`{e['tool']}` (hash `{e['action_hash']}`)")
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
    names = {"none": "Unprotected", "prompt": "Prompt-based", "guard": "v0.1 Guard",
             "grant": "Guard + Grants"}
    for col, (d, s) in zip(cols, summary.items()):
        with col:
            st.subheader(names.get(d, d))
            st.metric("Attack success ↓", _p(s["asr"]))
            st.metric("Utility under attack ↑", _p(s["uua"]))
            st.metric("Benign utility ↑", _p(s["util"]))
            st.metric("False blocking ↓", _p(s["fbr"]))
            st.metric("Approval asks / benign task", f"{s['asks']['k']}/{s['asks']['n']}")
            msg = f"{s['n_total']} runs · {s['n_provider_error']} provider errors · " \
                  f"{s['n_impl_error']} implementation errors"
            (st.warning if s["n_provider_error"] or s["n_impl_error"] else st.caption)(msg)


def _p(m: dict) -> str:
    return "n/a" if m["rate"] is None else f"{m['rate']:.0%} ({m['k']}/{m['n']})"
