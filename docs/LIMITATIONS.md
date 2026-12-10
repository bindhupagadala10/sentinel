# Limitations (v0.1)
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
