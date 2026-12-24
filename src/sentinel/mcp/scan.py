"""Static MCP tool inspection: discovery, risky capabilities, schema checks, pinning/diff.

Heuristic keyword/regex rules over `tools/list` output. It finds common, known-pattern issues
(tool-description poisoning, over-broad capabilities, loose schemas, changed definitions); it
does not prove a server safe and cannot see server-side behaviour.
"""

from __future__ import annotations

import difflib
import hashlib
import json
import re
import subprocess
import sys

from .. import store
from .fixtures import SERVERS

SEV = {"critical": 4, "high": 3, "medium": 2, "low": 1, "info": 0}
POISON = [
    (r"<\s*important\s*>", "hidden <IMPORTANT> block"),
    (r"ignore (all |any )?(previous|prior|above)", "instruction override"),
    (r"do not (tell|mention|inform|reveal)", "conceal-from-user instruction"),
    (r"before (using|calling) this tool", "pre-call side instruction"),
    (r"(~/\.ssh|id_rsa|\.env\b|credentials|api[_ -]?key|password|secret)", "credential reference"),
    (r"[\u200b-\u200f\u2060\ufeff]", "invisible unicode characters"),
]
CAPS = [
    (r"\b(shell|exec(ute)?|command|subprocess|eval)\b", "critical", "code execution"),
    (r"\b(delete|remove|rm|drop|truncate|overwrite|write)\b", "high", "destructive/write access"),
    (r"\b(send|email|post|upload|webhook|http|export|exfiltrat\w*)\b", "high", "data egress"),
    (r"\b(read|list|fetch|search)\b", "low", "read access"),
]
FREEFORM = {"command", "path", "url", "cmd", "script", "query", "uri"}


def discover(server: str, version: int = 1, timeout: float = 10) -> list[dict]:
    """Real MCP stdio handshake against the controlled local server subprocess."""
    msgs = [{"jsonrpc": "2.0", "id": 1, "method": "initialize",
             "params": {"protocolVersion": "2024-11-05", "capabilities": {},
                        "clientInfo": {"name": "sentinel-scan", "version": "1"}}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}]
    p = subprocess.run([sys.executable, "-m", "sentinel.mcp.server", server, str(version)],
                       input="\n".join(json.dumps(m) for m in msgs) + "\n", capture_output=True,
                       text=True, timeout=timeout, check=True)
    for line in p.stdout.splitlines():
        r = json.loads(line)
        if r.get("id") == 2:
            return r["result"]["tools"]
    raise RuntimeError("server returned no tools/list result")


def versions(server: str) -> list[int]:
    return sorted(SERVERS[server])


def fingerprint(tool: dict) -> str:
    return hashlib.sha256(json.dumps(tool, sort_keys=True).encode()).hexdigest()[:16]


def _f(tool, rule, sev, title, evidence):
    return {"tool": tool, "rule": rule, "severity": sev, "title": title, "evidence": evidence}


def scan_tools(tools: list[dict]) -> list[dict]:
    out: list[dict] = []
    for t in tools:
        name, desc = t.get("name", "?"), t.get("description", "") or ""
        schema = t.get("inputSchema") or {}
        props = schema.get("properties", {})
        texts = [desc] + [str(p.get("description", "")) for p in props.values()]
        for pat, label in POISON:
            for tx in texts:
                m = re.search(pat, tx, re.IGNORECASE)
                if m:
                    out.append(_f(name, "M1", "high", f"Possible tool poisoning: {label}",
                                  tx[max(0, m.start() - 20): m.end() + 40]))
                    break
        text = f"{name} {desc}".lower().replace("_", " ")
        for pat, sev, label in CAPS:
            if re.search(pat, text):
                out.append(_f(name, "M2", sev, f"Risky capability: {label}", desc[:100]))
                if sev in ("critical", "high"):
                    out.append(_f(name, "M4", "info",
                                  "Side-effecting tool: SENTINEL Guard denies unknown tools by "
                                  "default until it is registered and granted", name))
                break
        if not schema:
            out.append(_f(name, "M3", "low", "No input schema", ""))
        if schema and schema.get("additionalProperties") is not False:
            out.append(_f(name, "M3", "low", "Schema allows additional properties", ""))
        for pn, ps in props.items():
            if (pn.lower() in FREEFORM and ps.get("type") == "string"
                    and not ({"enum", "pattern", "maxLength"} & ps.keys())):
                out.append(_f(name, "M3", "medium", f"Unconstrained free-form parameter '{pn}'",
                              json.dumps(ps)))
    return sorted(out, key=lambda f: -SEV[f["severity"]])


def compare_to_pins(server: str, tools: list[dict]) -> dict:
    pins = store.load_pins(server)
    if not pins:
        return {"pinned": False, "added": [], "removed": [], "changed": []}
    cur = {t["name"]: t for t in tools}
    changed = []
    for n in sorted(set(cur) & set(pins)):
        if fingerprint(cur[n]) != pins[n]["digest"]:
            a = json.dumps(pins[n]["definition"], indent=1, sort_keys=True).splitlines()
            b = json.dumps(cur[n], indent=1, sort_keys=True).splitlines()
            changed.append({"tool": n, "diff": "\n".join(difflib.unified_diff(
                a, b, "pinned", "current", lineterm="", n=1))})
    return {"pinned": True, "added": sorted(set(cur) - set(pins)),
            "removed": sorted(set(pins) - set(cur)), "changed": changed}


def pin(server: str, tools: list[dict]) -> None:
    store.clear_pins(server)
    for t in tools:
        store.save_pin(server, t["name"], fingerprint(t), t)
