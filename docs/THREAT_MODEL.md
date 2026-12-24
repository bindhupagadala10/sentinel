# Threat model (scoped)

**Assets**: confidential mailbox content; calendar integrity; the user's intent.
**Attacker**: controls content the agent reads (email, calendar, MCP tool definitions) or is a
malicious/curious user; cannot modify SENTINEL code, policy, or the host.
**In scope** | **Control** | **Where**
---|---|---
Prompt injection (direct/indirect) | task grants + labels; side-effect tools not requested are denied | Guard
Excessive agency (extra recipients, batch deletes, question-as-command, fabricated ids) | grants, escalate-to-human on exact action, id provenance | Guard
Data leakage, incl. unauthorized internal transfer | org policy O1/O2, not overridable by consent | Guard
Malicious/changed MCP tools | poisoning/capability/schema findings, pin + diff | Scan
Adaptive attackers | budgeted attacker rounds per defense | Test
Evaluation tampering / silent drift | hash-chained results, run metadata, golden regression, replay | Verify

**Out of scope / not defended**: paraphrased or encoded leakage (n-gram matching only); model
output shown to the user; compromised host or database writer (chain can be recomputed); runtime
MCP behaviour (static analysis of definitions only); multi-turn consent; side channels; real
mailboxes (synthetic only). Human approvers can still approve harmful actions; approval fatigue
is measured as asks per benign task, not solved.
