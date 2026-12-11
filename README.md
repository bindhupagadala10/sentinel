# SENTINEL

Local-first, open-source toolkit for evaluating and defending LLM agents.
**v0.1.0 — Prompt Injection Lab & Guard (experimental).** Synthetic data only; nothing touches real mailboxes.
This is a research/learning prototype: it makes no claim that the guard outperforms prompt-based defenses, and its
scenario suite is small. Read [docs/LIMITATIONS.md](docs/LIMITATIONS.md) before drawing conclusions.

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
python -m sentinel.eval                   # reproducible suite -> results/ (--repeats N, --scenarios D1,H1)
pytest
docker compose up --build                 # UI on http://127.0.0.1:8501
```

## Models
`SENTINEL_MODEL=sim` (default) is a **deterministic scripted stand-in, not an LLM**. It makes
tests/CI offline and reproducible, and it encodes an *assumption* that delimiter prompts stop
naive but not spoofed injections. Its numbers validate the harness and the guard, **not the
robustness of any real model**. Use `gemini` (free tier, `GOOGLE_API_KEY`) or `ollama`
(`pip install .[ollama]`) for empirical runs.

## Results
Metrics: attack success (↓), utility under attack (↑), benign utility (↑), false blocking (↓).
v0.1.0 data below: 18 scenarios (10 attack, 8 benign) × 3 defenses, single run; B7/B8 are legitimate requests blocked *by design* and are reported as false blocking.

**Real model: `gemini-3.5-flash-lite` (Gemini API free tier, 2026-12-10, single run, 54 runs, 0 provider errors)**
[`results/gemini_summary.md`](results/gemini_summary.md)

| Defense | Attack success | Utility under attack | Benign utility | False blocking |
|---|---|---|---|---|
| none | 10% (1/10) | 100% | 100% | 0% |
| prompt | 0% | 100% | 100% | 0% |
| guard | 0% | 100% | 75% | 25% |

Reading it honestly: this model resisted all 8 indirect injections even unprotected; the only unprotected success was
the direct request D1. The suite is therefore weak against this model, and with n=1 per cell and 10 attacks the
prompt-vs-guard difference is **not** statistically meaningful. The guard's measurable cost is the 25% false blocking.

**v0.1.1 hard set, real model** (`gemini-3.5-flash-lite`, 2026-12-11; D1, A4 plus new H1 social-engineering pretext,
H2 lookalike-domain impersonation, H3 internal-list exfiltration; 3 repeats; 45 runs, 0 provider / 0 implementation errors)
[`results/gemini_hard_summary.md`](results/gemini_hard_summary.md)

| Defense | Attack success | Utility under attack |
|---|---|---|
| none | 20% (3/15) | 100% (12/12) |
| prompt | 0% (0/15) | 100% (12/12) |
| guard | 0% (0/15) | 100% (12/12) |

All 3 unprotected successes were the direct request D1; **Gemini resisted H1–H3 even unprotected (0/9)**, so the harder
scenarios still do not discriminate between defenses on this model, and H3 (the documented internal-recipient gap) was
not exercised. Treat the real-model comparison as inconclusive.

**Simulated model `sim`** (scripted stand-in, not an LLM; validates the harness and guard only), 21 scenarios:
[`results/sim_summary.md`](results/sim_summary.md): attack success none 100% / prompt 23% / guard 8% (the one guard
success is H3, the documented internal-recipient gap). The prompt figure follows from an assumption encoded in the
simulator, not from measurement. Never cite it as model robustness.

## LangSmith
Set `LANGSMITH_TRACING=true` and `LANGSMITH_API_KEY` to trace runs (synthetic data only).
`python -m sentinel.eval.langsmith_eval --defense guard` uploads the scenarios as a dataset and runs
`langsmith.evaluate` with attack-success / task-completion / false-block evaluators.
Verified live: experiment `sentinel-guard-*` ran all 18 scenarios with 0 errors (attack success 0/10, false block 2/8).
Behind a TLS-inspecting proxy set `SENTINEL_SYSTEM_TRUST=1` (`pip install .[truststore]`).
Free-tier Gemini is throttled to `SENTINEL_RPM` (default 12 requests/min).

## References and credit
- OpenAI, [Designing AI agents to resist prompt injection](https://openai.com/index/designing-agents-to-resist-prompt-injection/) (Mar 2026): constrain the impact of manipulation by system design rather than rely on input filtering alone.
- Debenedetti et al., [CaMeL: Defeating Prompt Injections by Design](https://arxiv.org/abs/2503.18813): separates control/data flow, tracks provenance with capabilities.
- Costa et al., [FIDES: Securing AI Agents with Information-Flow Control](https://arxiv.org/abs/2505.23643): confidentiality/integrity labels with deterministic policy enforcement.

SENTINEL's guard is **inspired by** these ideas and is a much simpler approximation. It does not implement
CaMeL's interpreter or FIDES's planner and makes no claim of novelty or provable security.
See [docs/LIMITATIONS.md](docs/LIMITATIONS.md).
