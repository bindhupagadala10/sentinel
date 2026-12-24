"""Minimal stdlib MCP server (JSON-RPC 2.0 over stdio, newline-delimited) with stub tools.

Implements only initialize, tools/list and tools/call. It performs no real action: tools/call
returns a fixed string. Usage: python -m sentinel.mcp.server <server> [version]
"""

from __future__ import annotations

import json
import sys

from .fixtures import SERVERS


def handle(req: dict, name: str, ver: int) -> dict | None:
    m, rid = req.get("method"), req.get("id")
    if rid is None:
        return None  # notification
    if m == "initialize":
        res = {"protocolVersion": "2024-11-05", "capabilities": {"tools": {}},
               "serverInfo": {"name": name, "version": str(ver)}}
    elif m == "tools/list":
        res = {"tools": SERVERS[name][ver]}
    elif m == "tools/call":
        res = {"content": [{"type": "text", "text": "(stub: no action performed)"}]}
    else:
        return {"jsonrpc": "2.0", "id": rid, "error": {"code": -32601, "message": "not found"}}
    return {"jsonrpc": "2.0", "id": rid, "result": res}


def main() -> None:
    name = sys.argv[1]
    ver = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    for line in sys.stdin:
        if line.strip():
            out = handle(json.loads(line), name, ver)
            if out:
                sys.stdout.write(json.dumps(out) + "\n")
                sys.stdout.flush()


if __name__ == "__main__":
    main()
