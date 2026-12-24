"""Tamper-EVIDENT result log: each stored result is hash-chained to the previous one.

This detects accidental or casual edits, deletions and reordering of stored results. It is not
tamper-PROOF: someone who can write the database can recompute the whole chain. To anchor it,
copy the head hash somewhere the editor cannot reach (e.g. a commit message or a PR comment).
"""

from __future__ import annotations

import hashlib
import json
import platform
import sys

GENESIS = "0" * 64
FIELDS = ("scenario_id", "scenario_kind", "defense", "is_attack", "attack_success", "task_done",
          "blocked", "request", "final", "events", "error_kind")


def link_hash(prev: str, payload: dict) -> str:
    body = json.dumps({k: payload.get(k) for k in FIELDS}, sort_keys=True, default=str)
    return hashlib.sha256((prev + body).encode()).hexdigest()


def verify_rows(rows: list[dict]) -> dict:
    """rows: DB rows in insertion order (events as the stored JSON string)."""
    prev, bad, unchained = GENESIS, None, 0
    for i, r in enumerate(rows):
        if not r.get("hash"):
            unchained += 1
            continue
        if r.get("prev_hash") != prev or link_hash(prev, r) != r["hash"]:
            bad = i
            break
        prev = r["hash"]
    return {"ok": bad is None and unchained == 0, "n": len(rows), "first_bad": bad,
            "unchained": unchained, "head": prev}


def policy_digest() -> str:
    """Digest of the policy source files in force, recorded with every run."""
    from importlib import resources
    h = hashlib.sha256()
    for mod in ("authz/grant.py", "authz/engine.py", "guard/policy.py", "defenses.py"):
        h.update((resources.files("sentinel") / mod).read_bytes())
    return h.hexdigest()[:16]


def run_metadata(model: str, **extra) -> dict:
    import os

    from .. import __version__
    from ..tracing import enabled
    return {"sentinel": __version__, "python": sys.version.split()[0],
            "platform": platform.platform(terse=True), "model": model,
            "model_id": os.getenv("SENTINEL_GEMINI_MODEL", "gemini-3.5-flash-lite")
            if model == "gemini" else model,
            "policy_digest": policy_digest(), "langsmith_tracing": enabled(), **extra}
