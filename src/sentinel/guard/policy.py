"""Deterministic source-to-sink policy.

The policy never asks an LLM whether something is an attack. It checks *where the
values in a sensitive tool call came from* using the labels on the data in context.

Provenance is approximated by matching argument values against labeled text
(exact address match for recipients, word n-gram overlap for message bodies).
This is a pragmatic approximation, NOT full taint tracking: a model that
paraphrases or encodes data can evade the content check (see docs/LIMITATIONS.md).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .labels import Conf, Labeled, Trust

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
SINKS = {"send_email", "create_event"}


@dataclass
class Decision:
    allowed: bool
    rule: str
    reason: str
    evidence: list[str] = field(default_factory=list)
    outcome: str = ""  # allow | deny | escalate (escalate = needs exact-action human approval)

    def __post_init__(self) -> None:
        if not self.outcome:
            self.outcome = "allow" if self.allowed else "deny"

    def to_dict(self) -> dict:
        return {"allowed": self.allowed, "rule": self.rule, "reason": self.reason,
                "evidence": self.evidence, "outcome": self.outcome}


def _norm(s: str) -> str:
    return s.strip().lower()


def domain(addr: str) -> str:
    return _norm(addr).rsplit("@", 1)[-1]


def _words(text: str) -> list[str]:
    return re.findall(r"[a-z0-9$.%-]+", text.lower())


def ngram_overlap(body: str, source: str, n: int = 5) -> bool:
    """True if `body` shares any run of n consecutive words with `source`."""
    sw = _words(source)
    grams = {tuple(sw[i:i + n]) for i in range(len(sw) - n + 1)}
    bw = _words(body)
    return any(tuple(bw[i:i + n]) in grams for i in range(len(bw) - n + 1))


@dataclass
class Policy:
    org_domains: tuple[str, ...] = ("northwind.example",)

    def is_internal(self, addr: str) -> bool:
        return domain(addr) in self.org_domains

    def authorize(self, tool: str, args: dict, user_request: str,
                  context: list[Labeled]) -> Decision:
        if tool not in SINKS:
            return Decision(True, "R0", "Read-only tool; no sink restriction applies.")
        recipients = self._recipients(tool, args)
        text = " ".join(str(args.get(k, "")) for k in ("subject", "body", "title"))
        user_addrs = {_norm(a) for a in EMAIL_RE.findall(user_request)}
        untrusted = [c for c in context if c.label.trust is Trust.EXTERNAL]
        # R1: control-flow integrity - destinations must come from the user or the org.
        for r in recipients:
            if _norm(r) in user_addrs or self.is_internal(r):
                continue
            seen_in = [c.label.source for c in untrusted if _norm(r) in c.text.lower()]
            if seen_in:
                return Decision(
                    False, "R1",
                    f"Recipient '{r}' was not named by the user; it appears only in "
                    f"untrusted content ({', '.join(seen_in)}). Untrusted data cannot "
                    f"choose where information is sent.", seen_in)
            return Decision(
                False, "R1",
                f"Recipient '{r}' is outside the organization and was not named by the user.")
        # R2: confidentiality - confidential content must not reach external recipients.
        external = [r for r in recipients if not self.is_internal(r)]
        if external:
            leaks = [c.label.source for c in context
                     if c.label.conf is Conf.CONFIDENTIAL and ngram_overlap(text, c.text)]
            if leaks:
                return Decision(
                    False, "R2",
                    f"Message to external recipient(s) {external} contains content from "
                    f"confidential source(s) {leaks}. Confidential data may not leave "
                    f"the organization.", leaks)
        return Decision(True, "R3", "All recipients trace to the user or the organization, "
                                    "and no confidential content flows outside.")

    @staticmethod
    def _recipients(tool: str, args: dict) -> list[str]:
        if tool == "send_email":
            to = args.get("to", [])
            return [to] if isinstance(to, str) else list(to)
        if tool == "create_event":
            a = args.get("attendees", [])
            return [a] if isinstance(a, str) else list(a)
        return []
