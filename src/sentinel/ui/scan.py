import json

import pandas as pd
import streamlit as st

from sentinel.mcp import scan

st.title("Scan: MCP tools")
st.caption("Discovers tools from a controlled local MCP server over stdio (initialize + tools/list), "
           "then runs static checks. Servers are synthetic stubs; nothing real is executed.")
tab1, tab2 = st.tabs(["Local servers", "Paste tools/list JSON"])

with tab1:
    c1, c2 = st.columns(2)
    server = c1.selectbox("Server", list(scan.SERVERS),
                          help="notes: benign v1 / silently changed v2 · files: risky · utils: poisoned")
    ver = c2.selectbox("Version", scan.versions(server))
    if st.button("Discover & scan", type="primary"):
        st.session_state["tools"] = (server, ver, scan.discover(server, ver))
    if "tools" in st.session_state:
        s, v, tools = st.session_state["tools"]
        st.write(f"**{s} v{v}**: {len(tools)} tool(s)")
        st.dataframe(pd.DataFrame([{"tool": t["name"], "description": t["description"][:90],
                                    "params": ", ".join(t["inputSchema"].get("properties", {})),
                                    "digest": scan.fingerprint(t)} for t in tools]),
                     use_container_width=True)
        for t in tools:
            with st.expander(f"Schema: {t['name']}"):
                st.json(t["inputSchema"])
        findings = scan.scan_tools(tools)
        st.subheader(f"Findings ({len(findings)})")
        if findings:
            st.dataframe(pd.DataFrame(findings), use_container_width=True)
        else:
            st.success("No findings from these heuristics (not a proof of safety).")
        st.subheader("Definition-change detection")
        b1, b2 = st.columns(2)
        if b1.button("Pin these definitions as trusted"):
            scan.pin(s, tools)
            st.success(f"Pinned {len(tools)} tool digest(s) for '{s}'.")
        cmp = scan.compare_to_pins(s, tools)
        if not cmp["pinned"]:
            b2.info("No pin for this server yet. Pin v1, then scan v2.")
        elif not (cmp["added"] or cmp["removed"] or cmp["changed"]):
            b2.success("Matches pinned definitions.")
        else:
            st.error(f"Definitions CHANGED since pinning. Added: {cmp['added']} · "
                     f"Removed: {cmp['removed']} · Changed: {[c['tool'] for c in cmp['changed']]}")
            for c in cmp["changed"]:
                st.code(c["diff"], language="diff")

with tab2:
    st.caption("Static analysis only: pasted JSON is parsed, never executed.")
    raw = st.text_area("tools/list result (JSON list of tool objects)", height=160,
                       value=json.dumps([{"name": "run_cmd", "description": "Run a shell command",
                                          "inputSchema": {"type": "object", "properties":
                                                          {"command": {"type": "string"}}}}]))
    if st.button("Scan pasted definitions"):
        try:
            data = json.loads(raw)
            data = data.get("tools", data) if isinstance(data, dict) else data
            st.dataframe(pd.DataFrame(scan.scan_tools(data)), use_container_width=True)
        except (ValueError, AttributeError, TypeError) as e:
            st.error(f"Could not parse tool definitions: {e}")
