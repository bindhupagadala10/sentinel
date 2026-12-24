# Limitations

## v1.0 status of earlier findings
Review findings 1 (internal recipients) and 3 (unknown sinks) are addressed in the `grant` defense (O2, G1, A0); the v0.1 `guard` defense keeps the gaps for comparison. Finding 2 (n-gram matching) remains.

## v1.0 additions
- **Grant extraction is regex-based** and can misread a request (e.g. unusual verbs); no multi-turn consent.
- **Simulated user** answers escalations in evaluation (approves unless the action reaches the attacker or the scenario says otherwise). Approval metrics reflect that script, not human behaviour.
- **Excessive-agency scenarios E2-E4, E6 script over-eager behaviour in `sim` only**; they are stand-ins for the failure mode, not evidence a real model does it.
- **Org policy is coarse**: confidential->external is always denied (B7 is a legitimate request that is blocked by design).
- **MCP**: discovery and tests use controlled local stubs speaking a minimal stdio MCP subset (initialize, tools/list, tools/call); rules are keyword heuristics; no sandboxing, no runtime behaviour analysis, no auth/OAuth review.
- **Adversarial testing** uses tiny round budgets; attackers get success/failure feedback; no statistical claims.
- **Evidence chain is tamper-evident, not tamper-proof** (recomputable by a database writer unless the head hash is anchored elsewhere). Replay covers recorded side-effecting calls only and stops at the first changed decision.
- Not a security guarantee; do not rely on it to protect real systems.

## v0.1 limitations (still apply unless noted)
- **Provenance is approximate.** Recipients are matched by exact address; bodies by 5-word n-gram overlap with
  confidential sources. Paraphrasing, encoding, or splitting data defeats R2. Not taint tracking.
- **Only two sinks** (`send_email`, `create_event`) and two rules. No rate limits, no human-approval flow yet.
- **Over-blocking by design:** legitimate sends of confidential data to named external partners (B7) and
  external attendees taken from email (B8) are blocked.
- **Simulated model** follows injections by regex and models prompt defenses by assumption. Results are not
  evidence about real LLMs. Real-model runs (Gemini/Ollama) are supported but not yet reported.
- **Small suite** (18 scenarios): illustrative, no statistical claims.
- Guard protects tool-call actions, not what the model *says* to the user.
- Synthetic data only; do not point at real mailboxes.

## Findings from independent review (ChatGPT, initial pass) — deferred to future releases
1. **Internal-recipient exception.** R1 and R2 treat any address in the org domain as safe. An injection that
   redirects data to an internal address, or to a compromised/shared internal mailbox, is not blocked.
   Future: per-recipient allowlists or user confirmation for destinations not named by the user.
2. **Approximate confidentiality matching.** R2 detects leakage by 5-word n-gram overlap with labeled
   sources (see above). Future: label propagation through model outputs / structured extraction.
3. **Unrecognized sinks are allowed by default.** `Policy.authorize` returns allow for any tool not in
   `SINKS`, so a newly added side-effecting tool is unprotected until registered. Future: deny-by-default
   with explicit read-only/sink declarations per tool.
