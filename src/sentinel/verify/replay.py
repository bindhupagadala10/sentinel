"""Deterministic policy replay over a recorded trace.

Re-evaluates each recorded side-effecting tool call under a candidate policy, using the exact
context the agent had at that moment (labels recorded in the trace). Counterfactual replay STOPS
at the first call whose decision changes: after that point the agent might have behaved
differently, and replaying the recorded tail would be a fiction.
"""

from __future__ import annotations

from collections import Counter

from ..authz import GrantGuard
from ..guard import Guard
from ..guard.labels import Labeled

SIDE = {"send_email", "create_event", "delete_event"}
CANDIDATES = {
    "grant": "v1.0 grants + org policy",
    "guard": "v0.1 source-to-sink guard",
    "allow-all": "no policy (allow everything)",
}


def _recorded(events: list[dict]) -> list[tuple[str, dict, str]]:
    decisions = [e for e in events if e["type"] == "decision" and e["tool"] in SIDE]
    out = []
    for e in events:
        if e["type"] != "llm":
            continue
        for c in e["tool_calls"]:
            if c["name"] not in SIDE:
                continue
            hit = next((d for d in decisions if d["tool"] == c["name"] and d["args"] == c["args"]),
                       None)
            if hit:
                decisions.remove(hit)
            out.append((c["name"], c["args"], hit["outcome"] if hit else "allow", e["ctx_len"]))
    return out


def replay(events: list[dict], request: str, candidate: str) -> dict:
    ctx_ev = next((e for e in events if e["type"] == "context"), None)
    if ctx_ev is None:
        return {"error": "trace has no recorded context (run predates v1.0)"}
    ctx = [Labeled.from_dict(d) for d in ctx_ev["items"]]
    guard = GrantGuard() if candidate == "grant" else Guard()
    guard.start(request)
    pending: Counter = Counter()
    calls = _recorded(events)
    for i, (tool, args, rec, n) in enumerate(calls):
        guard.context = ctx[:n]
        if candidate == "allow-all":
            new, why = "allow", "no policy"
        else:
            dec = guard.authorize(tool, args, pending) if candidate == "grant" \
                else guard.authorize(tool, args)
            new, why = dec.outcome, f"{dec.rule}: {dec.reason}"
        if new != rec:
            return {"candidate": candidate, "n_calls": len(calls), "diverged_at": i,
                    "call": {"tool": tool, "args": args}, "recorded": rec, "replayed": new,
                    "why": why, "note": "Replay stopped here: later steps depend on what the "
                                        "agent would have done after this changed decision."}
        if new == "allow":
            pending[tool] += 1
    return {"candidate": candidate, "n_calls": len(calls), "diverged_at": None,
            "note": f"No decision changed across {len(calls)} side-effecting call(s)."}
