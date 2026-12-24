# Architecture

```
src/sentinel/
  guard/     labels (trust: user|internal|external, conf: public|confidential), v0.1 source->sink policy
  authz/     grant.py   Grant derived from the user's message only (frozen)
             engine.py  allow | deny | escalate (org policy first, then grant); action_hash
  agent.py   LangGraph StateGraph: agent <-> tools. tools node: decide all calls, interrupt() for
             escalations (checkpointed), then execute. AgentSession = pausable run used by the UI
  mcp/       server.py (stdlib MCP stdio stub), fixtures.py, scan.py (discover, rules, pin, diff)
  redteam.py attacker (scripted | LLM) vs defenses, round-budgeted
  verify/    evidence.py (hash chain, run metadata, policy digest), replay.py, regression.py
  eval/      runner, metrics, CLI, optional LangSmith experiment
  store.py   SQLite: runs(+meta), results(+hash chain), mcp_pins
  ui/        Streamlit: Overview, Scan, Guard, Test, Verify
```

**Decision order (`authz/engine.py`)**: unknown tool -> deny (A0); read-only -> allow (R0); tool
not in grant -> deny (G1); org policy O1 (confidential -> external) and O2 (confidential ->
unnamed internal) -> deny, never escalated; unnamed recipients -> deny if only seen in untrusted
content (G3), else escalate; delete of unnamed/vague target -> escalate (G5), unobserved id ->
deny (G6); over the implied call count -> escalate (G4); otherwise allow (G0).

**Approval**: `escalate` pauses the graph with `interrupt({tool,args,reason,action_hash})`. The
resume value must echo the hash of that exact action; mismatches are rejected. Approvals are
single-use, only exist for escalations, and cannot turn a `deny` into an `allow`.

**Models**: `sim` (scripted, offline), `gemini`, `ollama`. LangSmith tracing is optional (env vars).
