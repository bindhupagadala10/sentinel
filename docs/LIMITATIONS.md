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
