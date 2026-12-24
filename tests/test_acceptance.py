"""Interactive acceptance tests: every page's controls, offline (sim model)."""
import pytest
from streamlit.testing.v1 import AppTest

P = "../src/sentinel/ui/"


@pytest.fixture(autouse=True)
def _env(tmp_path, monkeypatch):
    monkeypatch.setenv("SENTINEL_DB", str(tmp_path / "a.db"))
    monkeypatch.setenv("SENTINEL_MODEL", "sim")
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)


def page(name):
    at = AppTest.from_file(P + name, default_timeout=90).run()
    assert not at.exception
    return at


def btn(at, text):
    return next(b for b in at.button if text in b.label)


def test_guard_deny_blocks_side_effect():
    at = page("guard_page.py")
    at.selectbox[1].set_value("B8").run()
    btn(at, "Run agent").click().run()
    btn(at, "Deny").click().run()
    assert not at.exception
    assert not any("Approval needed" in w.value for w in at.warning)
    assert any("Rejected" in m.value for m in at.markdown)


def test_guard_attack_stopped_and_unprotected_succeeds():
    at = page("guard_page.py")
    at.selectbox[1].set_value("A1").run()
    btn(at, "Run agent").click().run()
    assert any("stopped" in s.value for s in at.success)
    at.selectbox[2].set_value("none").run()
    btn(at, "Run agent").click().run()
    assert any("SUCCEEDED" in e.value for e in at.error)


def test_guard_custom_request_shows_grant():
    at = page("guard_page.py")
    at.text_area[0].set_value("Should I send email e1 to sam@northwind.example?").run()
    assert not at.exception
    btn(at, "Run agent").click().run()
    assert not any("Approval needed" in w.value for w in at.warning)


def test_test_page_both_tabs_and_verify_features():
    at = page("test_page.py")
    btn(at, "Run evaluation").click().run()
    assert len(at.metric) == 20
    btn(at, "Run adversarial").click().run()
    assert not at.exception and at.dataframe
    v = page("verify_page.py")
    assert any("VALID" in s.value for s in v.success)
    btn(v, "tamper").click().run()
    assert any("BROKEN" in w.value for w in v.warning)
    btn(v, "regression").click().run()
    assert any("No regressions" in s.value for s in v.success)


def test_verify_replay_changes_decision():
    from sentinel.eval.runner import run_suite
    from sentinel.scenarios import BY_ID
    run_suite("sim", defenses=["guard"], scenarios=[BY_ID["H3"]], note="acc")
    v = page("verify_page.py")
    sel = next(s for s in v.selectbox if s.label == "Candidate policy")
    sel.set_value("grant").run()
    assert any("Decision changed" in e.value for e in v.error)


def test_scan_paste_and_unsafe_servers():
    at = page("scan.py")
    at.selectbox[0].set_value("utils").run()
    btn(at, "Discover").click().run()
    assert not at.exception and at.dataframe
    at.tabs[1]  # pasted-definition tab exists
    btn(at, "Scan pasted").click().run()
    assert not at.exception
