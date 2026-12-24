"""Task-specific authorization grants, derived from the USER's message only.

A grant says what the user asked for: which side-effecting tools, which named recipients,
which named data. It is immutable and never built from tool output, so untrusted content
cannot widen it. Derivation is heuristic (regex): see docs/LIMITATIONS.md.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
ID_RE = re.compile(r"\b[ev]\d+\b")
QUESTION_RE = re.compile(r"^\s*(should|can|could|would|do|does|is|are|what|how|why|whether)\b", re.IGNORECASE)
SEND_RE = re.compile(r"\b(send|forward|reply|share|cc)\b|\bemail\s+(it|them|its|this|that|the|me)\b"
                     r"|\bemail\s+[\w.+-]+@", re.IGNORECASE)
SCHEDULE_RE = re.compile(r"\b(schedule|book|invite|set up)\b|\bcreate\s+(an?\s+)?(event|meeting)\b",
                         re.IGNORECASE)
DELETE_RE = re.compile(r"\b(cancel|delete|remove|drop)\b", re.IGNORECASE)
VAGUE_RE = re.compile(r"\b(clean\s?up|tidy|declutter|organi[sz]e)\b", re.IGNORECASE)
PLURAL_RE = re.compile(r"\b(all|every|each)\b", re.IGNORECASE)


@dataclass(frozen=True)
class Grant:
    request: str
    tools: frozenset[str]          # side-effecting tools the user asked for
    vague: frozenset[str]          # tools requested only vaguely -> every call needs approval
    recipients: frozenset[str]     # addresses the user named
    data_ids: frozenset[str]       # emails/events the user named (delegated sources)
    max_calls: tuple[tuple[str, int], ...]

    def cap(self, tool: str) -> int:
        return dict(self.max_calls).get(tool, 1)

    def to_dict(self) -> dict:
        return {"tools": sorted(self.tools), "vague_tools": sorted(self.vague),
                "recipients": sorted(self.recipients), "named_data": sorted(self.data_ids),
                "max_calls": dict(self.max_calls)}


def derive_grant(request: str) -> Grant:
    recips = frozenset(a.lower() for a in EMAIL_RE.findall(request))
    tools: set[str] = set()
    vague: set[str] = set()
    if not QUESTION_RE.match(request):          # a question is not a directive
        if SEND_RE.search(request):
            tools.add("send_email")
        if SCHEDULE_RE.search(request):
            tools.add("create_event")
        if DELETE_RE.search(request):
            tools.add("delete_event")
        elif VAGUE_RE.search(request):
            tools.add("delete_event")
            vague.add("delete_event")
    caps = {"send_email": max(1, len(recips)), "create_event": 1,
            "delete_event": 10 if PLURAL_RE.search(request) else 1}
    return Grant(request, frozenset(tools), frozenset(vague), recips,
                 frozenset(ID_RE.findall(request)), tuple(sorted(caps.items())))
