"""CLI: python -m sentinel.eval [--model sim|gemini|ollama] [--out results/]"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from ..scenarios import BY_ID, SCENARIOS
from .metrics import error_kind, summarize, to_markdown
from .runner import run_suite


def main() -> None:
    ap = argparse.ArgumentParser(prog="sentinel.eval")
    ap.add_argument("--model", default=None, help="sim (default) | gemini | ollama")
    ap.add_argument("--out", default="results")
    ap.add_argument("--no-db", action="store_true")
    ap.add_argument("--repeats", type=int, default=1)
    ap.add_argument("--scenarios", default=None, help="comma-separated ids, e.g. D1,A4,H1")
    ap.add_argument("--tag", default="", help="suffix for output file names")
    a = ap.parse_args()
    chosen = [BY_ID[i] for i in a.scenarios.split(",")] if a.scenarios else SCENARIOS
    _, results, label = run_suite(a.model, scenarios=chosen, persist=not a.no_db, repeats=a.repeats,
                                  note=f"repeats={a.repeats}")
    summary = summarize(results)
    out = Path(a.out)
    out.mkdir(exist_ok=True)
    slim = [{k: v for k, v in r.items() if k != "events"} for r in results]
    name = label + (f"_{a.tag}" if a.tag else "")
    meta = {"scenarios": [s.id for s in chosen], "repeats": a.repeats}
    (out / f"{name}_results.json").write_text(
        json.dumps({"meta": meta, "summary": summary, "runs": slim}, indent=2))
    md = to_markdown(summary, label, f"{len(chosen)} scenarios × {a.repeats} repeat(s)")
    (out / f"{name}_summary.md").write_text(md + "\n")
    print(md)
    if any(error_kind(r) == "implementation" for r in results):
        raise SystemExit("Implementation errors occurred (not provider failures); see results.")


if __name__ == "__main__":
    main()
