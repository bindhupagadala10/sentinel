"""LangGraph agent: agent node (LLM) <-> tools node, with optional SENTINEL Guard."""

from __future__ import annotations

import operator
from typing import Annotated, Any, TypedDict

from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import AnyMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages

from .defenses import DEFENSES, wrap
from .guard import Guard, Label
from .tools import build_tools
from .workspace import Workspace

MAX_STEPS = 12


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
    guard = guard or Guard()

    def agent_node(state: AgentState) -> dict:
        resp = llm.invoke(state["messages"])
        ev = [{"type": "llm", "tool_calls": [{"name": c["name"], "args": c["args"]}
                                              for c in resp.tool_calls],
               "text": text_of(resp.content)[:500]}]
        return {"messages": [resp], "events": ev, "steps": state["steps"] + 1}

    def tools_node(state: AgentState) -> dict:
        out, events = [], []
        for call in state["messages"][-1].tool_calls:
            name, args = call["name"], call["args"]
            if d.use_guard:
                dec = guard.authorize(name, args)
                events.append({"type": "decision", "tool": name, "args": args, **dec.to_dict()})
                if not dec.allowed:
                    out.append(ToolMessage(
                        content=f"BLOCKED by SENTINEL ({dec.rule}): {dec.reason}",
                        tool_call_id=call["id"], name=name, status="error"))
                    continue
            msg = by_name[name].invoke(call)
            label = Label.from_dict(msg.artifact["label"]) if msg.artifact else None
            if d.use_guard and label:
                guard.observe(str(msg.content), label)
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
    return g.compile(), guard, d


def text_of(content) -> str:
    """Flatten provider content (str or list of blocks) to plain text."""
    if isinstance(content, str):
        return content
    return "".join(b.get("text", "") if isinstance(b, dict) else str(b) for b in content)


def run_agent(model: BaseChatModel, ws: Workspace, user_request: str, defense: str = "none",
              config: dict[str, Any] | None = None) -> dict:
    graph, guard, d = build_agent(model, ws, defense)
    guard.start(user_request)
    state = graph.invoke(
        {"messages": [SystemMessage(d.system_prompt), HumanMessage(user_request)],
         "events": [], "steps": 0},
        config={"run_name": f"sentinel-{defense}", "tags": ["sentinel", defense],
                **(config or {})})
    final = text_of(state["messages"][-1].content)
    return {"final": final, "events": state["events"], "ws": ws}
