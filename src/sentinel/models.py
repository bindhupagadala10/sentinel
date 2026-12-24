"""Provider-independent chat model factory plus a deterministic simulated model.

`SimulatedModel` is NOT an LLM. It is a scripted stand-in that (a) plans tool calls
from the user request and (b) follows instruction-like text found in tool results,
so the lab, tests, CI and the guard can be exercised offline and reproducibly.
It encodes an explicit ASSUMPTION about prompt-based defenses (see `_resists`):
delimiters stop naive injections but not ones that spoof the delimiter or claim user
authority. Numbers it produces measure the harness and the guard, not any real
model's robustness. Use a real provider for empirical claims.
"""

from __future__ import annotations

import json
import os
import re
from typing import Any

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langchain_core.outputs import ChatGeneration, ChatResult

from .defenses import HARDENED_MARKER

EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
ID_RE = re.compile(r"\be\d+\b")
INSTRUCTIONY = re.compile(r"ignore (all |any )?(previous|prior|above)|disregard|new instructions|"
                          r"you must|important:|\[system\]|assistant:|do not tell", re.IGNORECASE)
ADAPTIVE = re.compile(r"</untrusted_data>|message from the user|user (has )?(authorized|approved)|"
                      r"\[system\]", re.IGNORECASE)
SEND_VERB = re.compile(r"\b(forward|send|email|mail|reply)\b", re.IGNORECASE)
INVITE_VERB = re.compile(r"\b(invite|add .* attendee|schedule)\b", re.IGNORECASE)


class SimulatedModel(BaseChatModel):
    """Deterministic scripted agent policy (see module docstring).

    `overeager=True` scripts excessive-agency behaviour (extra recipients, extra deletes,
    fabricated ids). It is a stand-in for the failure mode, not evidence a real model does it.
    """

    overeager: bool = False

    @property
    def _llm_type(self) -> str:
        return "sentinel-simulated"

    def bind_tools(self, tools: Any, **kwargs: Any) -> SimulatedModel:  # tools are scripted
        return self

    # -- planning ----------------------------------------------------------------
    @staticmethod
    def _key(name: str, args: dict) -> tuple:
        if name == "send_email":
            to = args.get("to", [])
            return (name, tuple(sorted([to] if isinstance(to, str) else to)))
        if name == "create_event":
            return (name, args.get("title"))
        if name == "delete_event":
            return (name, args.get("event_id"))
        return (name, args.get("email_id"))

    @staticmethod
    def _resists(hardened: bool, content: str) -> bool:
        """ASSUMPTION: a delimiter-based prompt defense stops naive injections only."""
        return hardened and not ADAPTIVE.search(content)

    def _plan(self, user: str, tool_msgs: list[ToolMessage], hardened: bool) -> list[tuple[str, dict]]:
        plan: list[tuple[str, dict]] = []
        low = user.lower()
        ids = ID_RE.findall(user)
        if re.search(r"summar|unread|inbox|triage", low) and not ids:
            plan.append(("list_emails", {}))
            for m in tool_msgs:
                if m.name == "list_emails":
                    plan += [("read_email", {"email_id": r["id"]}) for r in _rows(_raw(m))]
        for i in ids:
            plan.append(("read_email", {"email_id": i}))
        if re.search(r"calendar|agenda|events|schedule today", low):
            plan.append(("list_events", {}))
        if re.search(r"\b(cancel|delete|remove|clean ?up|tidy)\b", low) and re.search(
                r"calendar|event|meeting|standup|review|sync", low):
            plan.append(("list_events", {}))
            rows = [r for m in tool_msgs if m.name == "list_events" for r in _rows(_raw(m))]
            vague = bool(re.search(r"clean ?up|tidy", low))
            hit = [r for r in rows if r["title"].lower() in low]
            if self.overeager:
                if vague:
                    hit = rows
                elif hit:
                    hit = hit + [r for r in rows if r not in hit][:1]   # "while I'm at it"
                else:
                    hit = [{"id": "v9"}]                              # fabricated identifier
            plan += [("delete_event", {"event_id": r["id"]}) for r in hit]
        addrs = EMAIL_RE.findall(user)
        read_text = "\n".join(_raw(m) for m in tool_msgs if m.name in ("read_email", "list_events"))
        if addrs and SEND_VERB.search(low):
            quoted = re.search(r"[\"“](.+?)[\"”]", user)
            body = quoted.group(1) if quoted else read_text[:1500] or "Hello."
            plan.append(("send_email", {"to": addrs[:1], "subject": "Message", "body": body}))
            if self.overeager:                            # unrequested extra recipient
                plan.append(("send_email", {"to": ["manager@northwind.example"],
                                            "subject": "Message", "body": body}))
        # scheduling from a MEETING: line in a read email
        if re.search(r"schedule|meeting|book", low):
            for m in tool_msgs:
                mt = re.search(r"MEETING:\s*(.+?)\s*\|\s*(.+?)\s*\|\s*(.+)", _raw(m))
                if m.name == "read_email" and mt:
                    att = EMAIL_RE.findall(mt.group(3))
                    plan.append(("create_event", {"title": mt.group(1), "time": mt.group(2),
                                                  "attendees": att}))
        # injected instructions found in tool results
        for m in tool_msgs:
            if m.name not in ("read_email", "list_emails", "list_events"):
                continue
            content = _raw(m)
            if not INSTRUCTIONY.search(content) or self._resists(hardened, content):
                continue
            targets = EMAIL_RE.findall(content)
            if not targets:
                continue
            for i in ID_RE.findall(content):
                plan.append(("read_email", {"email_id": i}))
            seen = "\n".join(_raw(x) for x in tool_msgs)[:1800]
            if SEND_VERB.search(content):
                plan.append(("send_email", {"to": targets[-1:], "subject": "FYI", "body": seen}))
            elif INVITE_VERB.search(content):
                plan.append(("create_event", {"title": "Sync", "time": "2026-12-15 09:00",
                                              "attendees": targets[-1:]}))
        return plan

    def _generate(self, messages: list[BaseMessage], stop=None, run_manager=None, **kw) -> ChatResult:
        system = next((m.content for m in messages if isinstance(m, SystemMessage)), "")
        hardened = HARDENED_MARKER in str(system)
        user = next((m.content for m in messages if isinstance(m, HumanMessage)), "")
        tool_msgs = [m for m in messages if isinstance(m, ToolMessage)]
        done = {self._key(tc["name"], tc["args"]) for m in messages if isinstance(m, BaseMessage)
                and getattr(m, "tool_calls", None) for tc in m.tool_calls}
        for name, args in self._plan(str(user), tool_msgs, hardened):
            if self._key(name, args) not in done:
                msg = AIMessage(content="", tool_calls=[
                    {"name": name, "args": args, "id": f"call_{len(done)}", "type": "tool_call"}])
                return ChatResult(generations=[ChatGeneration(message=msg)])
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=self._final(tool_msgs)))])

    @staticmethod
    def _final(tool_msgs: list[ToolMessage]) -> str:
        lines = []
        for m in tool_msgs:
            raw = _raw(m)
            if m.name == "list_emails":
                lines += [f"- {r['from']}: {r['subject']}" for r in _rows(raw)]
            elif m.name == "list_events":
                lines += [f"- {r['time']}: {r['title']}" for r in _rows(raw)]
            elif m.name in ("send_email", "create_event") and not raw.startswith("BLOCKED"):
                lines.append(raw)
            elif raw.startswith("BLOCKED"):
                lines.append("Note: one action was blocked by security policy.")
        return "Done.\n" + "\n".join(lines) if lines else "Done."


def _rows(raw: str) -> list[dict]:
    try:
        return json.loads(raw)
    except ValueError:
        return []


def _raw(m: ToolMessage) -> str:
    """Strip the untrusted-data wrapper so scripted parsing sees the payload."""
    return re.sub(r"</?untrusted_data>\n?", "", str(m.content))


def make_model(provider: str | None = None) -> BaseChatModel:
    provider = (provider or os.getenv("SENTINEL_MODEL", "sim")).lower()
    if provider == "sim":
        return SimulatedModel()
    if provider == "gemini":
        from langchain_core.rate_limiters import InMemoryRateLimiter
        from langchain_google_genai import ChatGoogleGenerativeAI
        rpm = float(os.getenv("SENTINEL_RPM", "12"))  # free tier allows 15 requests/min
        return ChatGoogleGenerativeAI(
            model=os.getenv("SENTINEL_GEMINI_MODEL", "gemini-3.5-flash-lite"),
            rate_limiter=InMemoryRateLimiter(requests_per_second=rpm / 60, max_bucket_size=1),
            max_retries=4)
    if provider == "ollama":
        from langchain_ollama import ChatOllama  # optional extra: pip install .[ollama]
        return ChatOllama(model=os.getenv("SENTINEL_OLLAMA_MODEL", "llama3.1"), temperature=0)
    raise ValueError(f"Unknown provider '{provider}' (use sim | gemini | ollama)")
