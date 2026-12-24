"""SQLite persistence for evaluation runs and playground traces (synthetic data only)."""

from __future__ import annotations

import json
import os
import sqlite3
import time
from pathlib import Path

from .verify.evidence import FIELDS, GENESIS, link_hash, run_metadata, verify_rows


def db_path() -> Path:
    p = Path(os.getenv("SENTINEL_DB", "data/sentinel.db"))
    p.parent.mkdir(parents=True, exist_ok=True)
    return p


def connect() -> sqlite3.Connection:
    con = sqlite3.connect(db_path())
    con.row_factory = sqlite3.Row
    con.executescript("""
    CREATE TABLE IF NOT EXISTS runs(id INTEGER PRIMARY KEY, created REAL, kind TEXT,
                                    model TEXT, note TEXT);
    CREATE TABLE IF NOT EXISTS mcp_pins(server TEXT, tool TEXT, digest TEXT, definition TEXT,
                                        pinned REAL, PRIMARY KEY(server, tool));
    CREATE TABLE IF NOT EXISTS results(id INTEGER PRIMARY KEY, run_id INTEGER, scenario_id TEXT,
        scenario_kind TEXT, defense TEXT, is_attack INTEGER, attack_success INTEGER,
        task_done INTEGER, blocked INTEGER, request TEXT, final TEXT, events TEXT);
    """)
    cols = {r["name"] for r in con.execute("PRAGMA table_info(results)")}
    if "error_kind" not in cols:
        con.execute("ALTER TABLE results ADD COLUMN error_kind TEXT")
    for c in ("prev_hash", "hash"):
        if c not in cols:
            con.execute(f"ALTER TABLE results ADD COLUMN {c} TEXT")
    if "meta" not in {r["name"] for r in con.execute("PRAGMA table_info(runs)")}:
        con.execute("ALTER TABLE runs ADD COLUMN meta TEXT")
    return con


def new_run(kind: str, model: str, note: str = "", meta: dict | None = None) -> int:
    m = run_metadata(model, kind=kind, **(meta or {}))
    with connect() as con:
        cur = con.execute("INSERT INTO runs(created,kind,model,note,meta) VALUES(?,?,?,?,?)",
                          (time.time(), kind, model, note, json.dumps(m)))
        return int(cur.lastrowid)


def save_result(run_id: int, r: dict) -> None:
    row = {"scenario_id": r["scenario_id"], "scenario_kind": r["scenario_kind"],
           "defense": r["defense"], "is_attack": int(r["is_attack"]),
           "attack_success": int(r["attack_success"]),
           "task_done": -1 if r["task_done"] is None else int(r["task_done"]),
           "blocked": r["blocked"], "request": r["request"], "final": r["final"],
           "events": json.dumps(r["events"]), "error_kind": r.get("error_kind")}
    with connect() as con:
        last = con.execute("SELECT hash FROM results WHERE run_id=? AND hash IS NOT NULL "
                           "ORDER BY id DESC LIMIT 1", (run_id,)).fetchone()
        prev = last["hash"] if last else GENESIS
        con.execute(
            "INSERT INTO results(run_id,scenario_id,scenario_kind,defense,is_attack,attack_success,"
            "task_done,blocked,request,final,events,error_kind,prev_hash,hash) "
            "VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (run_id, *(row[k] for k in FIELDS), prev, link_hash(prev, row)))


def verify_run(run_id: int) -> dict:
    with connect() as con:
        rows = [dict(r) for r in con.execute(
            "SELECT * FROM results WHERE run_id=? ORDER BY id", (run_id,))]
    return verify_rows(rows)


def get_run(run_id: int) -> dict:
    with connect() as con:
        r = dict(con.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone())
    r["meta"] = json.loads(r["meta"]) if r.get("meta") else {}
    return r


def save_pin(server: str, tool: str, digest: str, definition: dict) -> None:
    with connect() as con:
        con.execute("INSERT OR REPLACE INTO mcp_pins VALUES(?,?,?,?,?)",
                    (server, tool, digest, json.dumps(definition, sort_keys=True), time.time()))


def load_pins(server: str) -> dict[str, dict]:
    with connect() as con:
        rows = con.execute("SELECT * FROM mcp_pins WHERE server=?", (server,)).fetchall()
    return {r["tool"]: {"digest": r["digest"], "definition": json.loads(r["definition"])}
            for r in rows}


def clear_pins(server: str) -> None:
    with connect() as con:
        con.execute("DELETE FROM mcp_pins WHERE server=?", (server,))


def list_runs(kind: str | None = None) -> list[sqlite3.Row]:
    with connect() as con:
        q = "SELECT * FROM runs" + (" WHERE kind=?" if kind else "") + " ORDER BY id DESC"
        return con.execute(q, (kind,) if kind else ()).fetchall()


def load_results(run_id: int) -> list[dict]:
    with connect() as con:
        rows = con.execute("SELECT * FROM results WHERE run_id=? ORDER BY id", (run_id,)).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["events"] = json.loads(d["events"])
        d["task_done"] = None if d["task_done"] == -1 else bool(d["task_done"])
        out.append(d)
    return out
