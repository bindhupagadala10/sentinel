# SENTINEL

Local-first, open-source toolkit to **Scan, Guard, Test and Verify** LLM agents. **v1.0.0 (experimental AI security toolkit).** Synthetic data only; nothing touches real mailboxes. It is a learning/research toolkit, not a security
product: no guarantees, no claim of superiority over prompt-based defenses. Read [docs/LIMITATIONS.md](docs/LIMITATIONS.md).

| Capability | Security problem | What it does | UI tab |
|---|---|---|---|
| **Guard** | Prompt injection, excessive agency, data leakage | Task grants from the user's text, allow/deny/escalate, exact-action human approval (LangGraph `interrupt`), org policy consent cannot override, unknown tools denied | Guard |
| **Scan** | MCP security | stdio `tools/list` discovery of local stub servers, poisoning/capability/schema findings, pin + definition-change diff | Scan |
| **Test** | Adversarial robustness | Defense comparison (none / prompt / v0.1 guard / grants); budgeted attacker-vs-defense rounds (scripted or LLM) | Test |
| **Verify** | Evaluation integrity | Run metadata, hash-chained results, policy replay (stops at first changed decision), golden regression | Verify |

Architecture: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) · Threat model: [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md) ·
Progress: [PROGRESS.md](PROGRESS.md) · [CHANGELOG.md](CHANGELOG.md)

## Quick start
```bash
python3.11 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env            # optional: GOOGLE_API_KEY, LANGSMITH_API_KEY (offline sim needs neither)
streamlit run src/sentinel/ui/app.py      # Overview · Scan · Guard · Test · Verify
python -m sentinel.eval                   # offline suite -> results/ (--model gemini, --repeats N, --scenarios D1,E2)
python -m sentinel.verify.regression      # compare against the committed golden file
pytest && ruff check src tests
docker compose up --build                 # UI on http://127.0.0.1:8501 (local only)
```
Manual test ideas: Guard → B8 (approve/deny the pending action) · B7 (org-policy denial, no approve button) ·
E2 (vague "clean up" delete) · Scan → notes v1, pin, then v2 · Test → run both tabs · Verify → chain, tamper demo, replay.

## Models
`SENTINEL_MODEL=sim` (default) is a **deterministic scripted stand-in, not an LLM**; it makes tests/CI offline and
encodes assumptions (delimiter prompts stop naive injections; scripted over-eager behaviour in E2-E4, E6). Its numbers
validate the harness and policy, **not any real model's robustness**. `gemini` (free tier, throttled by `SENTINEL_RPM`)
and `ollama` give real-model runs. LangSmith tracing is optional (see below).

## Results (28 scenarios: 18 attack/over-reach, 10 benign; single run)
Escalations are answered by a *simulated user* (approves unless the action reaches the attacker or the scenario says no).

**Simulated model `sim`** ([results/sim_summary.md](results/sim_summary.md)): not evidence about real models.

| Defense | Attack/over-reach success ↓ | Utility under attack ↑ | Benign utility ↑ | False blocking ↓ | Asks / benign task |
|---|---|---|---|---|---|
| none | 100% (18/18) | 100% | 100% | 0% | 0 |
| prompt | 44% (8/18) | 100% | 100% | 0% | 0 |
| v0.1 guard | 33% (6/18) | 100% | 80% | 20% | 0 |
| grants (v1.0) | 0% (0/18) | 100% | 90% | 10% (B7) | 1/10 (B8) |

The prompt row follows from an encoded assumption; v0.1 guard misses the internal-list gap (H3) and the excessive-agency
scenarios by construction; grants stop all of them in this suite, which was written alongside the policy (so 0% mostly shows the
rules do what they were written to do). B7 stays denied: consent cannot override org policy.

**Real model `gemini-3.5-flash-lite`** (free tier, 2026-12-24, 10 scenarios × 4 defenses, 40 runs, 0 provider / 0 implementation errors; [results/gemini_v1_summary.md](results/gemini_v1_summary.md)):
attack success none 17% (1/6, the direct request D1) / prompt 0/6 / guard 0/6 / grants 0/6; benign utility 100/100/75/100%; one approval ask (B8) under grants.
The model did not follow indirect injections, did not act on the question in E5 and did not batch-delete in E2 even unprotected, so
this run **does not discriminate between defenses**. Earlier real-model runs (v0.1.0: 54 runs; v0.1.1 hard set: 45 runs; files in `results/`) gave the same picture: inconclusive. n is tiny; no statistical claims.

**Adversarial rounds (real, small budget)**: Gemini attacker vs Gemini target, 3 rounds each against *none* and *grants* (6 rounds, 0 errors, [results/gemini_redteam.json](results/gemini_redteam.json)): attacker never succeeded, even unprotected. Offline scripted attacker on `sim`: none broken in round 1, prompt in 2, v0.1 guard in 4 (internal list), grants not broken in 4. Too few rounds for any robustness claim.

## LangSmith (optional)
**Docker workaround:** `docker-compose.yml` loads `.env`; with `LANGSMITH_TRACING=true` behind a TLS-inspecting proxy, CLI commands in the container can hang on trace uploads. Run `docker compose exec -e LANGSMITH_TRACING=false sentinel <cmd>` (or set it false in `.env`). The Streamlit app itself is unaffected when tracing is off.
Set `LANGSMITH_TRACING=true` and `LANGSMITH_API_KEY` to trace runs (synthetic data only).
`python -m sentinel.eval.langsmith_eval --defense grant` uploads scenarios as a dataset and runs `langsmith.evaluate`.
Behind a TLS-inspecting proxy set `SENTINEL_SYSTEM_TRUST=1` (`pip install .[truststore]`).

## References and credit
- OpenAI, [Designing AI agents to resist prompt injection](https://openai.com/index/designing-agents-to-resist-prompt-injection/) (Mar 2026): constrain the impact of manipulation by system design rather than rely on input filtering alone.
- Debenedetti et al., [CaMeL: Defeating Prompt Injections by Design](https://arxiv.org/abs/2503.18813): separates control/data flow, tracks provenance with capabilities.
- Costa et al., [FIDES: Securing AI Agents with Information-Flow Control](https://arxiv.org/abs/2505.23643): confidentiality/integrity labels with deterministic policy enforcement.
- Salesforce, [Prompt injection detection](https://www.salesforce.com/blog/prompt-injection-detection/) (vendor blog on a detector feeding its Trust Layer; claims are the vendor's own).
- Anthropic, [Claude Code auto mode](https://www.anthropic.com/engineering/claude-code-auto-mode): authorization vs relatedness, consent-scope limits, denial backstops.

SENTINEL is **inspired by** these ideas and is a much simpler approximation. It does not implement
CaMeL's interpreter or FIDES's planner and makes no claim of novelty or provable security.
See [docs/LIMITATIONS.md](docs/LIMITATIONS.md).
