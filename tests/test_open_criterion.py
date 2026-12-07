from app import llm
from app.pipeline import run


def test_incomplete_window_is_not_a_confirmed_conflict(monkeypatch):
    monkeypatch.setattr(llm, "PROVIDERS", [])
    page = run("maison-lumiere", 3, use_cache=False)
    flag = next(f for f in page["flags"] if f["criterion"] == "c2")
    assert flag["claim"] and flag["type"] == "incomplete"
    assert flag["status"] == "unclear"
