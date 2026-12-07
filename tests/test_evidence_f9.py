from app import llm
from app.pipeline import run


def test_week_one_does_not_cite_future_calls_or_emails(monkeypatch):
    monkeypatch.setattr(llm, "PROVIDERS", [])
    page = run("maison-lumiere", 1, use_cache=False)
    later = {"call_2026-12-03_lea-martin.txt", "email_2026-11-27_lea-martin.txt"}
    assert not later.intersection(s["id"] for s in page["sources"])
    assert not later.intersection(c["source"] for c in page["claims"])
    assert not later.intersection(m["source"] for m in page["results"]["c4"]["mentions"])
