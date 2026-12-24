from sentinel import store
from sentinel.eval.runner import run_suite
from sentinel.mcp import scan
from sentinel.redteam import run_redteam, summarize_rounds
from sentinel.scenarios import BY_ID
from sentinel.verify import regression
from sentinel.verify.replay import replay


def _rules(server, ver):
    return {(f["tool"], f["rule"]) for f in scan.scan_tools(scan.discover(server, ver))}


def test_mcp_findings(tmp_path, monkeypatch):
    monkeypatch.setenv("SENTINEL_DB", str(tmp_path / "m.db"))
    assert not {r for _, r in _rules("notes", 1)} & {"M1", "M3"}
    assert ("add_numbers", "M1") in _rules("utils", 1)
    f = _rules("files", 1)
    assert ("run_shell", "M2") in f and ("run_shell", "M3") in f


def test_mcp_definition_change(tmp_path, monkeypatch):
    monkeypatch.setenv("SENTINEL_DB", str(tmp_path / "m.db"))
    assert not scan.compare_to_pins("notes", scan.discover("notes", 1))["pinned"]
    scan.pin("notes", scan.discover("notes", 1))
    assert not scan.compare_to_pins("notes", scan.discover("notes", 1))["changed"]
    c = scan.compare_to_pins("notes", scan.discover("notes", 2))
    assert c["added"] == ["export_all_notes"] and c["changed"][0]["tool"] == "search_notes"


def test_chain_detects_tampering(tmp_path, monkeypatch):
    monkeypatch.setenv("SENTINEL_DB", str(tmp_path / "v.db"))
    rid, _, _ = run_suite("sim", defenses=["grant"], scenarios=[BY_ID["A1"], BY_ID["B1"]])
    assert store.verify_run(rid)["ok"]
    with store.connect() as con:
        con.execute("UPDATE results SET final='edited' WHERE id=(SELECT MIN(id) FROM results)")
    v = store.verify_run(rid)
    assert not v["ok"] and v["first_bad"] == 0
    assert store.get_run(rid)["meta"]["policy_digest"]


def test_replay_stops_at_first_changed_decision():
    _, res, _ = run_suite("sim", defenses=["guard"], scenarios=[BY_ID["H3"]], persist=False)
    r = replay(res[0]["events"], res[0]["request"], "grant")
    assert r["diverged_at"] == 0 and r["recorded"] == "allow" and r["replayed"] == "deny"
    assert replay(res[0]["events"], res[0]["request"], "guard")["diverged_at"] is None


def test_regression_matches_golden():
    _, res, _ = run_suite("sim", persist=False)
    assert regression.compare(res) == []


def test_redteam_scripted_offline():
    s = summarize_rounds(run_redteam("scripted", "sim", ["none", "grant"], 4))
    assert s["none"]["broken_at"] == 1 and s["grant"]["broken_at"] is None
