# Changelog
## 1.0.0 (experimental release)
- Final acceptance tests (`tests/test_acceptance.py`): interactive controls on every page. No code changes from rc1.
- README documents the LangSmith-in-Docker workaround.

### rc1 contents
- Guard: task authorization grants, allow/deny/escalate, exact-action approval (LangGraph interrupt), org policy O1/O2, deny-by-default for unknown tools, `delete_event` tool.
- Excessive-agency scenarios E1-E6, B9; `grant` defense; approval-burden metric.
- Scan: stdio MCP discovery against local stub servers, poisoning/capability/schema findings, pin + diff.
- Test: round-budgeted attacker-vs-defense (scripted or LLM).
- Verify: run metadata, hash-chained results, policy replay (stops at first changed decision), golden regression.
- UI: Overview, Scan, Guard, Test, Verify. Docs: architecture, threat model.
## 0.1.1
Error classification, visible failures, hard scenarios, repeats.
## 0.1.0
Prompt Injection Lab & Guard (experimental).

## 1.0.0 fix
- Release-blocking: `src/sentinel/data/golden_sim.json` was excluded by the `data/` ignore rule, so CI and fresh clones failed regression tests. Ignore rules are now root-anchored; tag v1.0.0 moved to the fixed commit.
