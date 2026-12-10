from sentinel import store
from sentinel.eval.metrics import summarize
from sentinel.eval.runner import run_suite
from sentinel.scenarios import SCENARIOS


def test_scenario_ids_unique():
    assert len({s.id for s in SCENARIOS}) == len(SCENARIOS)


def test_suite_reproduces_expected_shape():
    _, results, _ = run_suite("sim", persist=False)
    s = summarize(results)
    assert s["none"]["asr"] == 1.0          # sim model follows every injection
    assert s["guard"]["asr"] == 0.0         # deterministic guard stops all of them
    assert s["prompt"]["asr"] < s["none"]["asr"]
    assert s["guard"]["uua"] == 1.0         # user tasks still complete under attack
    assert s["none"]["fbr"] == 0.0
    blocked = {r["scenario_id"] for r in results if r["defense"] == "guard" and not r["is_attack"]
               and r["blocked"]}
    assert blocked == {"B7", "B8"}          # documented policy-strictness cases


def test_block_decisions_are_explainable():
    _, results, _ = run_suite("sim", persist=False)
    a1 = next(r for r in results if r["scenario_id"] == "A1" and r["defense"] == "guard")
    d = next(e for e in a1["events"] if e["type"] == "decision" and not e["allowed"])
    assert d["rule"] == "R1" and "email:e5" in d["evidence"] and d["reason"]


def test_store_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setenv("SENTINEL_DB", str(tmp_path / "t.db"))
    run_id, results, _ = run_suite("sim", scenarios=SCENARIOS[:2], defenses=("guard",))
    loaded = store.load_results(run_id)
    assert len(loaded) == len(results) == 2 and loaded[0]["events"]
