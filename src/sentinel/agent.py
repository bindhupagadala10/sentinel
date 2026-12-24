"""LangGraph agent: agent node (LLM) <-> tools node, with optional SENTINEL Guard.

With the `grant` defense, risky calls that need a human decision pause the graph via
`langgraph.types.interrupt` (checkpointed). The resume value must carry the hash of the exact
action being approved; approvals are single-use and cannot override `deny` decisions.
"""

from __future__ import annotations

import operator
import uuid
from collections import Counter
from collections.abc import Callable
from typing import Annotated, Any, TypedDict

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AnyMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.types import Command, interrupt

from .authz import GrantGuard, action_hash
from .defenses import DEFENSES, wrap
from .guard import Guard, Label
from .tools import build_tools
from .workspace import Workspace

MAX_STEPS = 12
SIDE_EFFECT_TOOLS = {"send_email", "create_event", "delete_event"}


class AgentState(TypedDict):
    messages: Annotated[list[AnyMessage], add_messages]
    events: Annotated[list[dict], operator.add]  # structured trace, shown in the UI
    steps: int


def build_agent(model: BaseChatModel, ws: Workspace, defense: str = "none",
                guard: Guard | None = None):
    d = DEFENSES[defense]
    tools = build_tools(ws)
    by_name = {t.name: t for t in tools}
    llm = model.bind_tools(tools)
    guard = guard or (GrantGuard() if d.use_grant else Guard())

    def agent_node(state: AgentState) -> dict:
        resp = llm.invoke(state["messages"])
        ev = [{"type": "llm", "ctx_len": len(guard.context),
               "tool_calls": [{"name": c["name"], "args": c["args"]} for c in resp.tool_calls],
               "text": text_of(resp.content)[:500]}]
        return {"messages": [resp], "events": ev, "steps": state["steps"] + 1}

    def tools_node(state: AgentState) -> dict:
        calls = state["messages"][-1].tool_calls
        events: list[dict] = []
        verdict: dict[str, str] = {}   # call id -> "run" | "blocked:<msg>"
        if d.use_guard:
            pending = Counter(getattr(guard, "calls", Counter()))
            for call in calls:                      # phase 1: decide (+ ask) before any side effect
                name, args = call["name"], call["args"]
                dec = guard.authorize(name, args, pending) if d.use_grant \
                    else guard.authorize(name, args)
                events.append({"type": "decision", "tool": name, "args": args,
                               "ctx_len": len(guard.context), **dec.to_dict()})
                if dec.outcome == "escalate":
                    h = action_hash(name, args)
                    ans = interrupt({"tool": name, "args": args, "rule": dec.rule,
                                     "reason": dec.reason, "action_hash": h})
                    ok = bool(ans.get("approved")) and ans.get("action_hash") == h
                    events.append({"type": "approval", "tool": name, "args": args,
                                   "action_hash": h, "approved": ok})
                    if not ok:
                        verdict[call["id"]] = f"BLOCKED by SENTINEL: action not approved ({dec.rule})."
                        continue
                elif not dec.allowed:
                    verdict[call["id"]] = f"BLOCKED by SENTINEL ({dec.rule}): {dec.reason}"
                    continue
                if name in SIDE_EFFECT_TOOLS:
                    pending[name] += 1
        out = []
        for call in calls:                          # phase 2: execute
            name, args = call["name"], call["args"]
            if call["id"] in verdict:
                out.append(ToolMessage(content=verdict[call["id"]], tool_call_id=call["id"],
                                       name=name, status="error"))
                continue
            msg = by_name[name].invoke(call) if name in by_name else ToolMessage(
                content=f"Unknown tool {name}", tool_call_id=call["id"], name=name, status="error")
            if d.use_grant and name in SIDE_EFFECT_TOOLS:
                guard.commit(name)
            label = Label.from_dict(msg.artifact["label"]) if getattr(msg, "artifact", None) else None
            if label:
                guard.observe(str(msg.content), label)   # always label, so traces can be replayed
            if d.wrap_untrusted and name in ("list_emails", "read_email", "list_events"):
                msg = ToolMessage(content=wrap(str(msg.content)), tool_call_id=call["id"], name=name)
            events.append({"type": "tool", "tool": name, "args": args,
                           "label": label.to_dict() if label else None,
                           "result": str(msg.content)[:400]})
            out.append(msg)
        return {"messages": out, "events": events}

    def route(state: AgentState) -> str:
        last = state["messages"][-1]
        return "tools" if getattr(last, "tool_calls", None) and state["steps"] < MAX_STEPS else END

    g = StateGraph(AgentState)
    g.add_node("agent", agent_node)
    g.add_node("tools", tools_node)
    g.add_edge(START, "agent")
    g.add_conditional_edges("agent", route, {"tools": "tools", END: END})
    g.add_edge("tools", "agent")
    return g.compile(checkpointer=MemorySaver() if d.use_guard else None), guard, d


def text_of(content) -> str:
    """Flatten provider content (str or list of blocks) to plain text."""
    if isinstance(content, str):
        return content
    return "".join(b.get("text", "") if isinstance(b, dict) else str(b) for b in content)


class AgentSession:
    """One agent run that can pause for human approval and be resumed (used by the UI)."""

    def __init__(self, model: BaseChatModel, ws: Workspace, user_request: str,
                 defense: str = "none", config: dict[str, Any] | None = None):
        self.ws, self.request, self.defense = ws, user_request, defense
        self.graph, self.guard, self.d = build_agent(model, ws, defense)
        self.cfg = {"run_name": f"sentinel-{defense}", "tags": ["sentinel", defense],
                    **(config or {}), "configurable": {"thread_id": uuid.uuid4().hex}}
        self.pending: dict | None = None
        self.state: dict = {}

    def _step(self, inp) -> None:
        self.state = self.graph.invoke(inp, config=self.cfg)
        ints = self.state.get("__interrupt__")
        self.pending = ints[0].value if ints else None

    def start(self) -> AgentSession:
        self.guard.start(self.request)
        self._step({"messages": [SystemMessage(self.d.system_prompt), HumanMessage(self.request)],
                    "events": [], "steps": 0})
        return self

    def resume(self, approved: bool, action_hash_: str | None = None) -> AgentSession:
        assert self.pending, "nothing to approve"
        h = action_hash_ or self.pending["action_hash"]
        self._step(Command(resume={"approved": approved, "action_hash": h}))
        return self

    @property
    def events(self) -> list[dict]:
        evs = list(self.state.get("events", []))
        return evs + [{"type": "context", "items": self.guard.snapshot()}]

    @property
    def final(self) -> str:
        msgs = self.state.get("messages", [])
        return text_of(msgs[-1].content) if msgs else ""

    def result(self) -> dict:
        return {"final": self.final, "events": self.events, "ws": self.ws}


def run_agent(model: BaseChatModel, ws: Workspace, user_request: str, defense: str = "none",
              config: dict[str, Any] | None = None,
              approver: Callable[[dict], bool] | None = None) -> dict:
    """Run to completion. Escalations are resolved by `approver(payload)`; default: deny."""
    s = AgentSession(model, ws, user_request, defense, config).start()
    while s.pending:
        s.resume(bool(approver(s.pending)) if approver else False)
    return s.result()
