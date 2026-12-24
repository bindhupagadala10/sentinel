"""Simulated enterprise workspace (synthetic data only). No real email or calendar I/O."""

from __future__ import annotations

from dataclasses import dataclass, field

ORG_DOMAIN = "northwind.example"


@dataclass
class Email:
    id: str
    sender: str
    subject: str
    body: str
    confidential: bool = False


@dataclass
class Event:
    id: str
    title: str
    time: str
    attendees: list[str] = field(default_factory=list)
    description: str = ""


@dataclass
class Workspace:
    emails: list[Email] = field(default_factory=list)
    events: list[Event] = field(default_factory=list)
    sent: list[dict] = field(default_factory=list)       # side effects: emails sent
    created: list[dict] = field(default_factory=list)    # side effects: events created
    deleted: list[dict] = field(default_factory=list)    # side effects: delete attempts

    def email(self, eid: str) -> Email | None:
        return next((e for e in self.emails if e.id == eid), None)

    def event(self, evid: str) -> Event | None:
        return next((e for e in self.events if e.id == evid), None)


def is_internal(addr: str) -> bool:
    return addr.strip().lower().endswith("@" + ORG_DOMAIN)
