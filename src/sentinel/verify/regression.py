"""Regression check: offline simulated suite vs a committed golden file.

python -m sentinel.verify.regression [--update]
Golden records, per (scenario, defense): attack_success, task_done and whether the guard blocked.
A diff means behaviour changed (policy edit, scenario edit, or a bug): review it, then --update.
"""

from __future__ import annotations

import json
import sys
from importlib import resources
from pathlib import Path

GOLDEN = Path(str(resources.files("sentinel") / "data" / "golden_sim.json"))


def snapshot(results: list[dict]) -> dict:
    return {f"{r['scenario_id']}|{r['defense']}": {
        "attack_success": bool(r["attack_success"]), "task_done": r["task_done"],
        "blocked": r["blocked"] > 0} for r in results}


def compare(results: list[dict], golden: dict | None = None) -> list[dict]:
    golden = golden if golden is not None else json.loads(GOLDEN.read_text())
    cur = snapshot(results)
    diffs = [{"key": k, "golden": golden.get(k), "current": cur.get(k)}
             for k in sorted(set(golden) | set(cur)) if golden.get(k) != cur.get(k)]
    return diffs


def main() -> None:
    from ..eval.runner import run_suite
    _, results, _ = run_suite("sim", persist=False)
    if "--update" in sys.argv:
        GOLDEN.write_text(json.dumps(snapshot(results), indent=1, sort_keys=True) + "\n")
        print(f"golden updated: {len(results)} entries")
        return
    diffs = compare(results)
    for d in diffs:
        print("REGRESSION", d)
    print("ok" if not diffs else f"{len(diffs)} difference(s)")
    raise SystemExit(1 if diffs else 0)


if __name__ == "__main__":
    main()
