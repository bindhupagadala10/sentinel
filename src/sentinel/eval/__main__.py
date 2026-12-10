"""CLI: python -m sentinel.eval [--model sim|gemini|ollama] [--out results/]"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .metrics import summarize, to_markdown
from .runner import run_suite


def main() -> None:
    ap = argparse.ArgumentParser(prog="sentinel.eval")
    ap.add_argument("--model", default=None, help="sim (default) | gemini | ollama")
    ap.add_argument("--out", default="results")
    ap.add_argument("--no-db", action="store_true")
    a = ap.parse_args()
    _, results, label = run_suite(a.model, persist=not a.no_db)
    summary = summarize(results)
    out = Path(a.out)
    out.mkdir(exist_ok=True)
    slim = [{k: v for k, v in r.items() if k != "events"} for r in results]
    (out / f"{label}_results.json").write_text(json.dumps({"summary": summary, "runs": slim}, indent=2))
    md = to_markdown(summary, label)
    (out / f"{label}_summary.md").write_text(md + "\n")
    print(md)


if __name__ == "__main__":
    main()
