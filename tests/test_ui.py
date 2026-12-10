import pytest
from streamlit.testing.v1 import AppTest

PAGES = "../src/sentinel/ui/"


@pytest.fixture(autouse=True)
def _db(tmp_path, monkeypatch):
    monkeypatch.setenv("SENTINEL_DB", str(tmp_path / "ui.db"))


def test_playground_runs_all_defenses():
    at = AppTest.from_file(PAGES + "playground.py", default_timeout=30).run()
    assert not at.exception
    at.selectbox[0].set_value("A1").run()
    at.button[0].click().run()
    assert not at.exception
    assert any("Attack stopped" in s.value for s in at.success)
    assert any("Attack succeeded" in e.value for e in at.error)


def test_results_and_traces_pages():
    at = AppTest.from_file(PAGES + "results.py", default_timeout=60).run()
    at.button[0].click().run()
    assert not at.exception and len(at.metric) == 12
    tr = AppTest.from_file(PAGES + "traces.py", default_timeout=30).run()
    assert not tr.exception
