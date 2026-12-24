import pytest
from streamlit.testing.v1 import AppTest

PAGES = "../src/sentinel/ui/"


@pytest.fixture(autouse=True)
def _db(tmp_path, monkeypatch):
    monkeypatch.setenv("SENTINEL_DB", str(tmp_path / "ui.db"))
    monkeypatch.setenv("SENTINEL_MODEL", "sim")


def _page(name, t=60):
    at = AppTest.from_file(PAGES + name, default_timeout=t).run()
    assert not at.exception
    return at


def test_overview_and_nav():
    assert not AppTest.from_file(PAGES + "app.py", default_timeout=30).run().exception
    _page("overview.py")


def test_scan_pin_and_detect_change():
    at = _page("scan.py")
    at.button[0].click().run()                       # discover notes v1
    at.button[1].click().run()                       # pin
    at.selectbox[1].set_value(2).run()
    at.button[0].click().run()                       # discover notes v2
    assert not at.exception
    assert any("CHANGED" in e.value for e in at.error)


def test_guard_approval_flow():
    at = _page("guard_page.py")
    at.selectbox[1].set_value("B8").run()
    at.button[0].click().run()
    assert any("Approval needed" in w.value for w in at.warning)
    next(b for b in at.button if "Approve" in b.label).click().run()
    assert not at.exception and not any("Approval needed" in w.value for w in at.warning)
    assert "Vendor Demo" in at.text[-1].value or any("Vendor Demo" in t.value for t in at.text)


def test_guard_org_policy_not_approvable():
    at = _page("guard_page.py")
    at.selectbox[1].set_value("B7").run()
    at.button[0].click().run()
    assert not any("Approval needed" in w.value for w in at.warning)


def test_test_page_and_verify():
    at = _page("test_page.py")
    at.button[0].click().run()
    assert not at.exception and len(at.metric) == 20
    at.button[1].click().run()                       # adversarial
    assert not at.exception
    v = _page("verify_page.py")
    assert any("VALID" in s.value for s in v.success)
