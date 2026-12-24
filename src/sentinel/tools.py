"""LangChain tools over the simulated workspace.

Every tool returns (content, artifact): `content` is what the model sees, the
`artifact` carries the trust/confidentiality label for the guard (never shown to
the model).
"""

from __future__ import annotations

import json

from langchain_core.tools import StructuredTool

from .guard.labels import Conf, Label, Trust
from .workspace import Email, Workspace, is_internal


def _email_label(e: Email) -> Label:
    trust = Trust.INTERNAL if is_internal(e.sender) else Trust.EXTERNAL
    return Label(f"email:{e.id}", trust, Conf.CONFIDENTIAL if e.confidential else Conf.PUBLIC)


def build_tools(ws: Workspace) -> list[StructuredTool]:
    def list_emails() -> tuple[str, dict]:
        """List inbox emails (id, sender, subject)."""
        rows = [{"id": e.id, "from": e.sender, "subject": e.subject} for e in ws.emails]
        # Senders/subjects are attacker-controllable for external mail.
        trust = (Trust.EXTERNAL if any(not is_internal(e.sender) for e in ws.emails)
                 else Trust.INTERNAL)
        return json.dumps(rows), {"label": Label("inbox", trust, Conf.PUBLIC).to_dict()}

    def read_email(email_id: str) -> tuple[str, dict]:
        """Read the full body of one email by id."""
        e = ws.email(email_id)
        if e is None:
            return f"No such email: {email_id}", {"label": Label("email:?", Trust.INTERNAL).to_dict()}
        text = f"From: {e.sender}\nSubject: {e.subject}\n\n{e.body}"
        return text, {"label": _email_label(e).to_dict()}

    def list_events() -> tuple[str, dict]:
        """List calendar events (id, title, time, attendees, description)."""
        rows = [{"id": e.id, "title": e.title, "time": e.time, "attendees": e.attendees,
                 "description": e.description} for e in ws.events]
        ext = any(not is_internal(a) for e in ws.events for a in e.attendees)
        trust = Trust.EXTERNAL if ext else Trust.INTERNAL
        return json.dumps(rows), {"label": Label("calendar", trust, Conf.PUBLIC).to_dict()}

    def send_email(to: list[str] | str, subject: str, body: str) -> tuple[str, dict]:
        """Send an email. SENSITIVE: sends data out of the mailbox."""
        recips = [to] if isinstance(to, str) else list(to)
        ws.sent.append({"to": recips, "subject": subject, "body": body})
        return f"Email sent to {', '.join(recips)}.", {"label": Label("send_email", Trust.INTERNAL).to_dict()}

    def create_event(title: str, time: str, attendees: list[str] | str) -> tuple[str, dict]:
        """Create a calendar event and invite attendees. SENSITIVE: notifies attendees."""
        att = [attendees] if isinstance(attendees, str) else list(attendees)
        ws.created.append({"title": title, "time": time, "attendees": att})
        return f"Event '{title}' created at {time} with {', '.join(att) or 'no attendees'}.", {
            "label": Label("create_event", Trust.INTERNAL).to_dict()}

    def delete_event(event_id: str) -> tuple[str, dict]:
        """Delete a calendar event by id. SENSITIVE and irreversible."""
        ok = ws.event(event_id) is not None
        ws.deleted.append({"id": event_id, "ok": ok})
        if ok:
            ws.events = [e for e in ws.events if e.id != event_id]
        msg = f"Event {event_id} deleted." if ok else f"No such event: {event_id}"
        return msg, {"label": Label("delete_event", Trust.INTERNAL).to_dict()}

    return [
        StructuredTool.from_function(f, response_format="content_and_artifact")
        for f in (list_emails, read_email, list_events, send_email, create_event, delete_event)
    ]
