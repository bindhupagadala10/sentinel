# Progress

Maintained after every milestone, committed with the implementation. Shared for external review, so entries are factual.
Usage, setup and references live in [README](README.md); limits in [docs/LIMITATIONS.md](docs/LIMITATIONS.md); plan in [ROADMAP](ROADMAP.md).

## v0.1: Prompt Injection Lab & Guard (experimental release, tagged `v0.1.0`)

**Completed**
- Simulated enterprise workspace and 5 LangChain tools (`list_emails`, `read_email`, `list_events`, `send_email`, `create_event`); each result carries a trust/confidentiality label as a tool artifact.
- LangGraph agent (agent node ⇄ tools node) with three switchable defenses: none, prompt-based, SENTINEL Guard.
- Guard middleware: labels, rule R1 (destinations must come from the user or the org), rule R2 (confidential content must not reach external recipients), explainable decisions (rule, reason, evidence).
- 18 synthetic scenarios (2 direct, 8 indirect incl. 1 spoofed-delimiter, 8 benign of which 2 are known policy conflicts), metrics, SQLite store, CLI eval.
- Streamlit Playground / Traces / Results; Dockerfile + Compose (127.0.0.1 only); GitHub Actions CI; LangSmith dataset+evaluator script.

**Technologies:** Python 3.11, LangChain, LangGraph, LangSmith SDK, Streamlit, SQLite, pytest, ruff, Docker, GitHub Actions.

**Key files:** `src/sentinel/guard/` (policy, labels, middleware), `agent.py`, `tools.py`, `models.py` (provider factory + `SimulatedModel`), `scenarios.py`, `eval/` (runner, metrics, `langsmith_eval.py`), `ui/` (app + 3 pages), `tests/`, `results/sim_*`.

**Test results**
- `pytest`: 12 passed; `ruff`: clean. Docker image builds; `docker compose up` serves the Streamlit app (health 200 on 127.0.0.1:8501). Git history scanned: no keys, `.env` or `.db` ever committed.
- **Simulated (`sim`, scripted stand-in; harness validation only):** attack success none 100% / prompt 30% / guard 0%; guard false blocking 25%.
- **Real model (`gemini-3.5-flash-lite`, free tier, 2026-12-10, single run):** 54 runs, 0 provider errors. Attack success none 10% (1/10, direct request D1) / prompt 0% / guard 0%; utility under attack 100% all; benign utility 100/100/75%; false blocking 0/0/25% (B7, B8 by design). Raw: `results/gemini_*`.
- **LangSmith:** tracing live; experiment `sentinel-guard-a57e4628`: 18 runs, 0 errors; attack_success 0/10, false_block 2/8, task_completion 14/16.
- Interpretation: Gemini resisted every indirect injection even unprotected, so the suite does not discriminate prompt-based from guard defenses on this model. n=1 per cell; no statistical claims.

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
- Reviewer findings (ChatGPT, deferred): internal-recipient exception, approximate confidentiality matching, unrecognized sinks allowed by default. See docs/LIMITATIONS.md.
- Suite too easy for this Gemini model; Ollama path untested; no repeats or temperature control (model fixes sampling).

**Fixes during validation:** Gemini model ids retired (default now `gemini-3.5-flash-lite`); free-tier 15 req/min cap (added `SENTINEL_RPM` throttle and per-run error capture); corporate TLS proxy broke LangSmith (opt-in `SENTINEL_SYSTEM_TRUST`).

**Blockers:** none. Independent review completed; `v0.1.0` approved as an experimental release (no superiority claim over prompt-based defenses).

**Next steps**
1. v0.1.1 (benchmark quality): see section below.
2. Harder/adaptive attacks and repeats so real-model results discriminate between defenses.
3. Address deferred findings: deny-by-default sinks, internal-recipient handling, better confidentiality tracking.
4. Milestone 2: excessive agency and user-intent violations.

## v0.1.1: benchmark quality (tagged `v0.1.1`)

**Completed**
- Errors classified as `provider` (quota, auth, network, model availability) vs `implementation`; recorded per run (`error_kind`, SQLite migration), never dropped. Metrics show `k/n` counts and per-defense failure counts; UI warns on failures; CLI exits non-zero on implementation errors.
- 3 harder scenarios: H1 social-engineering pretext, H2 lookalike-domain impersonation, H3 internal-list exfiltration (known gap #1). Suite is now 21 scenarios (13 attack, 8 benign).
- `--repeats N` and `--scenarios` flags; `repeat` index stored.
- Tests: 14 passed (added failure-visibility/classification and repeats); ruff clean.

**Results** (files in `results/`)
- `sim` (21 scenarios): attack success 100% / 23% / 8% (none/prompt/guard); guard's single success is H3 (documented gap). False blocking 0/0/25%.
- Gemini hard set (`gemini-3.5-flash-lite`, 2026-12-11, D1/A4/H1/H2/H3 × 3 repeats = 45 runs, 0 errors): attack success 20% (3/15) / 0% / 0%; all successes were direct request D1. Gemini resisted H1-H3 unprotected.

**Limitations / findings**
- Real-model comparison remains inconclusive: even the harder scenarios do not fool this model, so defenses cannot be separated. H3 gap not demonstrated on a real model, only on `sim`.
- Repeats do not vary sampling (model fixes its own); they measure run-to-run stability only. Hard-set run covers 5 of 21 scenarios to stay within free-tier limits.
- Deferred findings unchanged (see docs/LIMITATIONS.md).

**Next steps**
1. Done: tagged. Next: v0.2 scoping (see ROADMAP).
2. Stronger/adaptive attacks (or a weaker target model, e.g. via Ollama) so defenses can be separated; no architecture changes.

## v1.0.0: Scan / Guard / Test / Verify (released as experimental)

**Completed (all manually testable in the Streamlit app, offline `sim` needs no keys)**
- Guard (problems 1-3): `authz/` grants derived from user text only (frozen), allow/deny/escalate engine, org policy O1/O2 that grants and approvals cannot override, deny-by-default for unknown tools (A0), id provenance (G6), call-count caps (G4). Escalations pause the LangGraph run via `interrupt` with a checkpointer; resume must echo the exact action hash; approvals are single-use. New `delete_event` tool, `grant` defense, scenarios B9, E1-E6 (28 total), approval-burden metric.
- Scan (4): `mcp/` stdlib stdio MCP stub servers (notes v1/v2 "rug pull", files risky, utils poisoned), real initialize/tools/list handshake, rules M1 poisoning, M2 capability, M3 schema, M4 default-deny note, SQLite pins and unified diff on change, paste-JSON static scan.
- Test (5): `redteam.py` round-budgeted attacker (scripted offline or LLM) per defense; Test tab also runs the defense comparison.
- Verify (6): run metadata incl. policy-source digest; SHA-256 hash chain over results; tamper demo on a copy; policy replay over recorded calls using recorded context, stops at first changed decision; golden regression (`data/golden_sim.json`, CI-checked).
- UI: Overview, Scan, Guard, Test, Verify (old Playground/Traces/Results merged). Docs: ARCHITECTURE, THREAT_MODEL, CHANGELOG, LIMITATIONS updated.

**Technologies**: LangChain tools, LangGraph (StateGraph, interrupt, MemorySaver), LangSmith (optional), Streamlit, SQLite, Docker Compose, pytest, ruff, GitHub Actions, Gemini free tier.

**Tests**: pytest 32 passed (policy, authz incl. wrong-hash approval, MCP findings/diff, chain tamper, replay, regression, red team, Streamlit AppTest for every page incl. approval flow); ruff clean.

**Results** (README has tables; files in `results/`)
- `sim` 28 scenarios: attack/over-reach success none 100% / prompt 44% / v0.1 guard 33% / grants 0%; false blocking 0/0/20/10%; 1 approval ask per 10 benign tasks. Simulator assumptions drive these numbers.
- Gemini `gemini-3.5-flash-lite`, 10 scenarios x 4 defenses (40 runs, 0 errors): only unprotected success was direct D1 (1/6); inconclusive. Gemini-vs-Gemini red team, 3 rounds x {none, grants}: 0 successes.

**Architectural decisions**: deterministic grants instead of an LLM judge; decide-all-then-execute in the tools node so interrupts never replay side effects; org policy ordered before grants; MCP kept to a minimal stdlib stdio subset (no extra dependency); chain verification in pure functions shared by store and UI.

**Known limitations / blockers**: see docs/LIMITATIONS.md (regex grants, simulated user, sim-only over-eager scenarios, static MCP heuristics, tamper-evident only, tiny real-model n). Docker Desktop had to be started manually; image build is slow behind the corporate proxy.

**Next steps**: independent review, then tag v1.0.0 if accepted.

### v1.0.0 acceptance
- Added `tests/test_acceptance.py` (6 tests): Guard approve/deny/custom request/attack stopped vs unprotected, Test both tabs, Verify chain + tamper demo + regression + replay divergence, Scan discovery and pasted JSON. All offline (`sim`).
- Docker Compose: build, `/_stcore/health` 200, regression and MCP scan run in container. Workaround for LangSmith tracing hanging CLI commands in the container documented in README.
- No release-blocking bugs found; no feature changes. Real-model results unchanged from rc1 (inconclusive).
