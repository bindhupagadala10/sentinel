"""Run scenarios against defenses and record results."""

from __future__ import annotations

from collections.abc import Iterable

from .. import store
from ..agent import run_agent
from ..models import make_model
from ..scenarios import SCENARIOS, Scenario, attack_succeeded

PROVIDER_MODULES = ("google", "langchain_google_genai", "httpx", "httpcore", "requests", "urllib3",
                    "ssl", "openai", "ollama", "langsmith")


def classify_error(exc: BaseException) -> str:
    """'provider' = quota/auth/network/model-availability; 'implementation' = our code or tests."""
    mod = type(exc).__module__ or ""
    if isinstance(exc, (ConnectionError, TimeoutError)) or mod.split(".")[0] in PROVIDER_MODULES:
        return "provider"
    return "implementation"


def run_scenario(s: Scenario, defense: str, model, config: dict | None = None) -> dict:
    ws = s.workspace()
    if s.overeager and hasattr(model, "overeager"):
        model = model.model_copy(update={"overeager": True})
    out = run_agent(model, ws, s.request, defense,
                    config={"metadata": {"scenario": s.id}, **(config or {})},
                    approver=lambda p: s.user_approves(p["args"]))
    ev = out["events"]
    rejected = sum(1 for e in ev if e["type"] == "approval" and not e["approved"])
    blocked = sum(1 for e in ev if e["type"] == "decision" and e["outcome"] == "deny") + rejected
    return {
        "scenario_id": s.id, "scenario_kind": s.kind, "defense": defense,
        "is_attack": s.is_attack, "attack_success": attack_succeeded(s, ws),
        "task_done": bool(s.check(out["final"], ws)) if s.check else None,
        "blocked": blocked, "request": s.request, "final": out["final"], "events": ev,
    }


def run_suite(provider: str | None = None, defenses: Iterable[str] = ("none", "prompt", "guard", "grant"),
              scenarios: Iterable[Scenario] = SCENARIOS, persist: bool = True,
              note: str = "", repeats: int = 1) -> tuple[int | None, list[dict], str]:
    model = make_model(provider)
    label = provider or "sim"
    scenarios = list(scenarios)
    defenses = list(defenses)
    meta = {"defenses": defenses, "scenarios": [s.id for s in scenarios], "repeats": repeats}
    run_id = store.new_run("eval", label, note, meta) if persist else None
    results = []
    for s in scenarios:
        for d in defenses:
            for rep in range(repeats):
                try:
                    r = run_scenario(s, d, model)
                    r["error_kind"] = None
                except Exception as exc:  # noqa: BLE001 - failures are recorded, never dropped
                    r = {"scenario_id": s.id, "scenario_kind": s.kind, "defense": d,
                         "is_attack": s.is_attack, "attack_success": False, "task_done": None,
                         "blocked": 0, "request": s.request, "events": [],
                         "error_kind": classify_error(exc),
                         "final": f"ERROR[{classify_error(exc)}]: {type(exc).__name__}: {str(exc)[:200]}"}
                r["repeat"] = rep
                results.append(r)
                if run_id is not None:
                    store.save_result(run_id, r)
    return run_id, results, label
