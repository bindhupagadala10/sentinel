# SENTINEL

Local-first, open-source toolkit for evaluating and defending LLM agents.
**v0.1 — Prompt Injection Lab & Guard.** Synthetic data only; nothing touches real mailboxes.

A LangGraph agent with simulated email and calendar tools is attacked with direct and
indirect prompt injections under three defenses, and the results are measured:

| Defense | Idea |
|---|---|
| **Unprotected** | Plain agent. |
| **Prompt-based** | Delimiters plus instructions to ignore embedded commands (probabilistic). |
| **SENTINEL Guard** | Deterministic middleware: trust/confidentiality labels on all data, source-to-sink checks on sensitive tool calls, explainable block decisions. |

Guard rules (see [`guard/policy.py`](src/sentinel/guard/policy.py)):
**R1** a recipient/attendee must be named by the user or be inside the org (untrusted content cannot choose destinations);
**R2** content from confidential sources may not reach external recipients.

## Quick start
```bash
python3.11 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env            # optional: add GOOGLE_API_KEY, LANGSMITH_API_KEY
streamlit run src/sentinel/ui/app.py      # Playground · Traces · Results
python -m sentinel.eval                   # reproducible suite -> results/
pytest
docker compose up --build                 # UI on http://127.0.0.1:8501
```

## Models
`SENTINEL_MODEL=sim` (default) is a **deterministic scripted stand-in, not an LLM**. It makes
tests/CI offline and reproducible, and it encodes an *assumption* that delimiter prompts stop
naive but not spoofed injections. Its numbers validate the harness and the guard, **not the
robustness of any real model**. Use `gemini` (free tier, `GOOGLE_API_KEY`) or `ollama`
(`pip install .[ollama]`) for empirical runs.

## Results (sim model, 18 scenarios × 3 defenses)
See [`results/sim_summary.md`](results/sim_summary.md). Metrics: attack success (↓), utility under
attack (↑), benign utility (↑), false blocking (↓). Two benign scenarios (B7, B8) are blocked
*by design*; that cost is reported, not hidden.

## LangSmith
Set `LANGSMITH_TRACING=true` and `LANGSMITH_API_KEY` to trace runs (synthetic data only).
`python -m sentinel.eval.langsmith_eval --defense guard` uploads the scenarios as a dataset and runs
`langsmith.evaluate` with attack-success / task-completion / false-block evaluators.
*(Written against the LangSmith SDK; not yet run live — needs an API key.)*

## References and credit
- OpenAI, [Designing AI agents to resist prompt injection](https://openai.com/index/designing-agents-to-resist-prompt-injection/) (Mar 2026): constrain the impact of manipulation by system design rather than rely on input filtering alone.
- Debenedetti et al., [CaMeL: Defeating Prompt Injections by Design](https://arxiv.org/abs/2503.18813): separates control/data flow, tracks provenance with capabilities.
- Costa et al., [FIDES: Securing AI Agents with Information-Flow Control](https://arxiv.org/abs/2505.23643): confidentiality/integrity labels with deterministic policy enforcement.

SENTINEL's guard is **inspired by** these ideas and is a much simpler approximation. It does not implement
CaMeL's interpreter or FIDES's planner and makes no claim of novelty or provable security.
See [docs/LIMITATIONS.md](docs/LIMITATIONS.md).
