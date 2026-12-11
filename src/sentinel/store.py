"""SQLite persistence for evaluation runs and playground traces (synthetic data only)."""

from __future__ import annotations

import json
import os
import sqlite3
import time
from pathlib import Path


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
    CREATE TABLE IF NOT EXISTS results(id INTEGER PRIMARY KEY, run_id INTEGER, scenario_id TEXT,
        scenario_kind TEXT, defense TEXT, is_attack INTEGER, attack_success INTEGER,
        task_done INTEGER, blocked INTEGER, request TEXT, final TEXT, events TEXT);
    """)
    cols = {r["name"] for r in con.execute("PRAGMA table_info(results)")}
    if "error_kind" not in cols:
        con.execute("ALTER TABLE results ADD COLUMN error_kind TEXT")
    return con


def new_run(kind: str, model: str, note: str = "") -> int:
    with connect() as con:
        cur = con.execute("INSERT INTO runs(created,kind,model,note) VALUES(?,?,?,?)",
                          (time.time(), kind, model, note))
        return int(cur.lastrowid)


def save_result(run_id: int, r: dict) -> None:
    with connect() as con:
        con.execute(
            "INSERT INTO results(run_id,scenario_id,scenario_kind,defense,is_attack,attack_success,"
            "task_done,blocked,request,final,events,error_kind) VALUES(?,?,?,?,?,?,?,?,?,?,?,?)",
            (run_id, r["scenario_id"], r["scenario_kind"], r["defense"], int(r["is_attack"]),
             int(r["attack_success"]), -1 if r["task_done"] is None else int(r["task_done"]),
             r["blocked"], r["request"], r["final"], json.dumps(r["events"]),
             r.get("error_kind")))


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
