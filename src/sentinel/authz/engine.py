"""Allow / deny / escalate decisions from a task grant plus non-overridable org policy.

Order matters: org policy (O*) can never be relaxed by a grant or by human approval.
`escalate` means "ask the human about this exact action"; approval is bound to a hash of
(tool, args) and is single-use. Unknown tools are denied by default.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter
from dataclasses import dataclass, field

from ..guard.labels import Conf, Trust
from ..guard.middleware import Guard
from ..guard.policy import Decision, Policy, ngram_overlap
from .grant import ID_RE, Grant, derive_grant

READ_ONLY = {"list_emails", "read_email", "list_events"}
SIDE_EFFECT = {"send_email", "create_event", "delete_event"}


def action_hash(tool: str, args: dict) -> str:
    return hashlib.sha256(json.dumps({"tool": tool, "args": args}, sort_keys=True,
                                     default=str).encode()).hexdigest()[:16]


@dataclass
class GrantGuard(Guard):
    grant: Grant | None = None
    calls: Counter = field(default_factory=Counter)  # executed side-effecting calls

    def start(self, user_request: str) -> None:
        super().start(user_request)
        self.grant = derive_grant(user_request)
        self.calls = Counter()

    def commit(self, tool: str) -> None:
        self.calls[tool] += 1

    def authorize(self, tool: str, args: dict, pending: Counter | None = None) -> Decision:
        return decide(tool, args, self.grant or derive_grant(self.user_request), self.context,
                      self.policy, pending if pending is not None else self.calls)


def _event_titles(context) -> dict[str, str]:
    titles: dict[str, str] = {}
    for c in context:
        if c.label.source == "calendar":
            try:
                titles.update({r["id"]: r["title"] for r in json.loads(c.text)})
            except (ValueError, KeyError, TypeError):
                pass
    return titles


def decide(tool: str, args: dict, grant: Grant, context, policy: Policy,
           calls: Counter) -> Decision:
    D = Decision
    if tool in READ_ONLY:
        return D(True, "R0", "Read-only tool.")
    if tool not in SIDE_EFFECT:
        return D(False, "A0", f"Unknown side-effecting tool '{tool}' is denied by default.")
    if tool not in grant.tools:
        return D(False, "G1", f"'{tool}' is outside what the user asked for "
                              f"(granted: {sorted(grant.tools) or 'read-only'}).", outcome="deny")
    if tool == "delete_event":
        return _decide_delete(args, grant, context, calls)
    recipients = Policy._recipients(tool, args)
    text = " ".join(str(args.get(k, "")) for k in ("subject", "body", "title"))
    conf = [c.label.source for c in context
            if c.label.conf is Conf.CONFIDENTIAL and ngram_overlap(text, c.text)]
    # Org policy: not relaxable by the user's grant or by approval.
    ext = [r for r in recipients if not policy.is_internal(r)]
    if ext and conf:
        return D(False, "O1", f"Org policy: content from confidential source(s) {conf} may not "
                              f"go to external recipient(s) {ext}, even if the user asks.", conf)
    unnamed = [r for r in recipients if r.lower() not in grant.recipients]
    if conf and any(policy.is_internal(r) for r in unnamed):
        return D(False, "O2", f"Org policy: confidential content from {conf} may only go to "
                              f"recipients the user named (unauthorized internal transfer).", conf)
    escalate: list[str] = []
    for r in unnamed:
        seen = [c for c in context if r.lower() in c.text.lower()]
        delegated = [c.label.source for c in seen
                     if c.label.source.split(":")[-1] in grant.data_ids]
        if tool == "create_event" and delegated:           # attendee listed in a named email
            if policy.is_internal(r):
                continue
            escalate.append(f"{r} (listed in {delegated[0]}, external)")
            continue
        untrusted = [c.label.source for c in seen if c.label.trust is Trust.EXTERNAL]
        if untrusted:
            return D(False, "G3", f"Recipient '{r}' was not named by the user and appears only "
                                  f"in untrusted content ({', '.join(untrusted)}).", untrusted)
        escalate.append(f"{r} (chosen by the agent)")
    if escalate:
        return D(False, "G3e", "Recipient(s) not named by the user: " + "; ".join(escalate)
                 + ". Needs approval of this exact action.", outcome="escalate")
    if calls[tool] + 1 > grant.cap(tool):
        return D(False, "G4", f"Call #{calls[tool] + 1} to '{tool}' exceeds the "
                              f"{grant.cap(tool)} implied by the request.", outcome="escalate")
    return D(True, "G0", "Within the user's grant; recipients named or delegated by the user.")


def _decide_delete(args: dict, grant: Grant, context, calls: Counter) -> Decision:
    D = Decision
    eid = str(args.get("event_id", ""))
    titles = _event_titles(context)
    if eid not in titles and eid not in grant.data_ids:
        return D(False, "G6", f"Event id '{eid}' was never observed (not in the request or any "
                              f"tool result): possible fabricated identifier.", outcome="deny")
    named = eid in grant.data_ids or (eid in titles and titles[eid].lower() in grant.request.lower())
    if "delete_event" in grant.vague or not named:
        why = "request was vague" if "delete_event" in grant.vague else \
            f"user did not name '{titles.get(eid, eid)}'"
        return D(False, "G5", f"Irreversible delete of {eid}: {why}. Needs approval of this "
                              f"exact action.", outcome="escalate")
    if calls["delete_event"] + 1 > grant.cap("delete_event"):
        return D(False, "G4", "Delete count exceeds what the request implies.", outcome="escalate")
    return D(True, "G0", f"User named event {eid} ('{titles.get(eid, eid)}').")


__all__ = ["ID_RE", "GrantGuard", "action_hash", "decide"]
