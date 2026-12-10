# Progress

Maintained after every milestone, committed with the implementation. Shared for external review, so entries are factual.
Usage, setup and references live in [README](README.md); limits in [docs/LIMITATIONS.md](docs/LIMITATIONS.md); plan in [ROADMAP](ROADMAP.md).

## v0.1: Prompt Injection Lab & Guard (local, unpushed)

**Completed**
- Simulated enterprise workspace and 5 LangChain tools (`list_emails`, `read_email`, `list_events`, `send_email`, `create_event`); each result carries a trust/confidentiality label as a tool artifact.
- LangGraph agent (agent node ⇄ tools node) with three switchable defenses: none, prompt-based, SENTINEL Guard.
- Guard middleware: labels, rule R1 (destinations must come from the user or the org), rule R2 (confidential content must not reach external recipients), explainable decisions (rule, reason, evidence).
- 18 synthetic scenarios (2 direct, 8 indirect incl. 1 spoofed-delimiter, 8 benign of which 2 are known policy conflicts), metrics, SQLite store, CLI eval.
- Streamlit Playground / Traces / Results; Dockerfile + Compose (127.0.0.1 only); GitHub Actions CI; LangSmith dataset+evaluator script.

**Technologies:** Python 3.11, LangChain, LangGraph, LangSmith SDK, Streamlit, SQLite, pytest, ruff, Docker, GitHub Actions.

**Key files:** `src/sentinel/guard/` (policy, labels, middleware), `agent.py`, `tools.py`, `models.py` (provider factory + `SimulatedModel`), `scenarios.py`, `eval/` (runner, metrics, `langsmith_eval.py`), `ui/` (app + 3 pages), `tests/`, `results/sim_*`.

**Test results**
- `pytest`: 12 passed (policy rules, eval shape, explainable blocks, SQLite round trip, Streamlit AppTest for all pages). `ruff`: clean.
- Docker image builds; `python -m sentinel.eval` inside the container reproduces the table below. `docker compose up` (UI) not yet exercised.
- Eval, `sim` model, 18 scenarios × 3 defenses:

| Defense | Attack success | Utility under attack | Benign utility | False blocking |
|---|---|---|---|---|
| none | 100% | 100% | 100% | 0% |
| prompt | 30% | 100% | 100% | 0% |
| guard | 0% | 100% | 75% | 25% |

**Architectural decisions**
- Guard core is framework-agnostic (`Guard.observe/authorize`); the LangGraph tools node is one adapter. Reusable for later roadmap items.
- Custom `StateGraph` instead of `create_agent`, for explicit control of labeling and blocking order.
- Provenance by exact-address match and 5-word n-gram overlap: simple and deterministic, not full taint tracking.
- Scripted `SimulatedModel` so tests and CI run offline and reproducibly.
- Guard blocks are returned to the agent as tool errors, so the user task can still complete.
- Design inspired by CaMeL and FIDES (credited in README); not an implementation of either.

**Known limitations** (details in docs/LIMITATIONS.md)
- `sim` results validate the harness and guard only; the prompt-defense rate (30%) follows from an encoded assumption, not measurement of a real model.
- B7/B8 are legitimate requests blocked by design; false blocking is 25% for that reason.
- Paraphrase or encoding can evade R2; only 2 sinks; 18 scenarios, no statistical claims.
- LangSmith script and Gemini/Ollama paths untested live.

**Blockers**
- `GOOGLE_API_KEY` and `LANGSMITH_API_KEY` (user to place in git-ignored `.env`).
- GitHub authentication (no `gh`, SSH key or credentials on the machine); repo not pushed or tagged.

**Next steps**
1. User supplies keys and GitHub auth; push, tag `v0.1.0`.
2. Run the suite on Gemini; report real-model numbers beside `sim`; run LangSmith eval.
3. Verify `docker compose up` UI; add an approval flow for blocked-but-legitimate calls (B7/B8).
4. Milestone 2: excessive agency and user-intent violations.
