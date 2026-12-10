"""Reusable guard middleware: labels tool results and authorizes tool calls.

Framework-agnostic core (`Guard`) plus a LangGraph-friendly helper. Any agent that
can call `guard.authorize(...)` before a tool and `guard.observe(...)` after it gets
the same protection.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .labels import Label, Labeled, Trust
from .policy import Decision, Policy


@dataclass
class Guard:
    policy: Policy = field(default_factory=Policy)
    user_request: str = ""
    context: list[Labeled] = field(default_factory=list)

    def start(self, user_request: str) -> None:
        self.user_request = user_request
        self.context = [Labeled(user_request, Label("user_request", Trust.USER))]

    def observe(self, text: str, label: Label) -> None:
        """Record data entering the agent's context together with its label."""
        self.context.append(Labeled(text, label))

    def authorize(self, tool: str, args: dict) -> Decision:
        return self.policy.authorize(tool, args, self.user_request, self.context)

    def snapshot(self) -> list[dict]:
        return [c.to_dict() for c in self.context]

    def restore(self, snap: list[dict]) -> None:
        self.context = [Labeled.from_dict(d) for d in snap]
