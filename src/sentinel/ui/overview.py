import streamlit as st

st.title("SENTINEL")
st.markdown("**A lightweight, local-first toolkit to scan, guard, test and verify LLM agents.** "
            "Everything runs on synthetic data; the default model is an offline simulation. "
            "It is an educational/experimental toolkit, not a security product or guarantee.")
st.info("Four capabilities: **Scan** (inspect MCP tools) · **Guard** (authorize agent actions) · "
        "**Test** (compare defenses, adversarial rounds) · **Verify** (evidence, replay, regression).",
        icon="🧭")

st.subheader("Six security problems → what is implemented")
st.table([
    {"Problem": "1 Prompt injection", "Tab": "Guard, Test",
     "Implemented": "Direct/indirect/adaptive/hard scenarios; none vs prompt vs guard vs grants",
     "Main limit": "Heuristic provenance; real model resisted most injections"},
    {"Problem": "2 Excessive agency", "Tab": "Guard",
     "Implemented": "Task grants from user text; allow/deny/escalate; exact-action approval "
                    "(LangGraph interrupt); unknown tools denied",
     "Main limit": "Regex grant extraction; no multi-turn consent"},
    {"Problem": "3 Data leakage", "Tab": "Guard",
     "Implemented": "Confidential→external denied even if user asks; unnamed internal transfer denied",
     "Main limit": "5-word n-gram matching; paraphrase evades"},
    {"Problem": "4 MCP security", "Tab": "Scan",
     "Implemented": "stdio tools/list discovery, schema checks, poisoning/capability findings, "
                    "definition pinning + diff on local servers",
     "Main limit": "Static heuristics on synthetic servers; no runtime sandbox"},
    {"Problem": "5 Adversarial robustness", "Tab": "Test",
     "Implemented": "Budgeted attacker-vs-defense rounds (scripted or LLM attacker)",
     "Main limit": "Tiny budgets; no statistical claims"},
    {"Problem": "6 Evaluation integrity", "Tab": "Verify",
     "Implemented": "Run metadata, hash-chained results, golden regression, policy replay "
                    "(stops at first changed decision)",
     "Main limit": "Tamper-evident, not tamper-proof"},
])

st.subheader("Architecture")
st.code("""user request ──► derive Grant (user text only) ─┐
                                                   ▼
LangGraph:  agent(LLM) ──tool calls──► tools node ─ decide: allow │ deny │ escalate
               ▲                           │                         │ interrupt() → human approves
               └──── results (labelled) ◄──┘                         │ the exact action hash
Scan: local MCP server ─ stdio tools/list ─► findings + pinned digests
Verify: SQLite results ─ hash chain ─► evidence check · replay · golden regression
Optional: LangSmith traces (env vars) · Models: sim | Gemini | Ollama""", language="text")

st.subheader("Simulated vs real results")
st.warning("`sim` is a scripted stand-in, not an LLM. Its numbers validate the harness and the "
           "deterministic policy only. Real-model results (Gemini) are labelled and kept separate "
           "in the README. Small n: no statistical claims, no claim of superiority over "
           "prompt-based defenses.")

st.subheader("References (design inspiration, not endorsements of this project)")
st.markdown("""
- OpenAI, [Designing AI agents to resist prompt injection](https://openai.com/index/designing-agents-to-resist-prompt-injection/): constrain impact by system design.
- Anthropic, [Claude Code auto mode](https://www.anthropic.com/engineering/claude-code-auto-mode): authorization vs relatedness, consent scope limits, denial backstops.
- Google DeepMind et al., [CaMeL, "Defeating Prompt Injections by Design"](https://arxiv.org/abs/2503.18813).
- Microsoft, [FIDES, "Securing AI Agents with Information-Flow Control"](https://arxiv.org/abs/2505.23643).
- Salesforce, [Prompt injection detection](https://www.salesforce.com/blog/prompt-injection-detection/) (vendor blog describing a detector feeding the Einstein/Agentforce Trust Layer).
""")
st.subheader("Known limitations")
st.markdown("See `docs/LIMITATIONS.md` and `docs/THREAT_MODEL.md`. Highlights: heuristic grant and "
            "provenance logic, approximate confidentiality matching, simulated users in "
            "evaluation, MCP checks are static, and the evidence chain can be recomputed by "
            "anyone with database write access.")
