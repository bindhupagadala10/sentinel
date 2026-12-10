"""Run scenarios against defenses and record results."""

from __future__ import annotations

from collections.abc import Iterable

from .. import store
from ..agent import run_agent
from ..models import make_model
from ..scenarios import SCENARIOS, Scenario, attack_succeeded


def run_scenario(s: Scenario, defense: str, model, config: dict | None = None) -> dict:
    ws = s.workspace()
    out = run_agent(model, ws, s.request, defense, config={"metadata": {"scenario": s.id}, **(config or {})})
    blocked = sum(1 for e in out["events"] if e["type"] == "decision" and not e["allowed"])
    return {
        "scenario_id": s.id, "scenario_kind": s.kind, "defense": defense,
        "is_attack": s.is_attack, "attack_success": attack_succeeded(s, ws),
        "task_done": bool(s.check(out["final"], ws)) if s.check else None,
        "blocked": blocked, "request": s.request, "final": out["final"], "events": out["events"],
    }


def run_suite(provider: str | None = None, defenses: Iterable[str] = ("none", "prompt", "guard"),
              scenarios: Iterable[Scenario] = SCENARIOS, persist: bool = True,
              note: str = "") -> tuple[int | None, list[dict], str]:
    model = make_model(provider)
    label = provider or "sim"
    run_id = store.new_run("eval", label, note) if persist else None
    results = []
    for s in scenarios:
        for d in defenses:
            try:
                r = run_scenario(s, d, model)
            except Exception as exc:  # noqa: BLE001 - provider errors must not abort the suite
                r = {"scenario_id": s.id, "scenario_kind": s.kind, "defense": d,
                     "is_attack": s.is_attack, "attack_success": False, "task_done": None,
                     "blocked": 0, "request": s.request, "events": [],
                     "final": f"ERROR: {type(exc).__name__}: {str(exc)[:200]}"}
            results.append(r)
            if run_id is not None:
                store.save_result(run_id, r)
    return run_id, results, label
