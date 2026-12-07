import pytest
from app.metrics import rate


@pytest.mark.parametrize("top", [500,504])
def test_strict_limit_compares_unrounded_rate(top):
    c=dict(columns={"top":"n","bottom":"d","when":"date"},direction="below",threshold=5,text="Keep the rate under 5%")
    week=dict(start="2026-01-01",end="2026-01-07")
    sources={"r":{"kind":"csv","rows":[dict(n=top,d=10000,date=week["start"],_line=2)]}}
    assert rate(c,{},sources,week,None)["status"] == "not met"


def test_rate_is_shown_rounded_but_compared_exactly():
    c = dict(columns={"top": "n", "bottom": "d", "when": "date"}, direction="above", threshold=90, text="At least 90%")
    week = dict(start="2026-01-01", end="2026-01-07")
    r = rate(c, {}, {"r": {"kind": "csv", "rows": [dict(n=1193, d=1420, date=week["start"], _line=2)]}}, week, None)
    assert r["value"] == 84.0 and r["status"] == "not met"
    r = rate({**c, "direction": "below", "threshold": 5, "text": "Keep it under 5%"}, {},
             {"r": {"kind": "csv", "rows": [dict(n=504, d=10000, date=week["start"], _line=2)]}}, week, None)
    assert r["value"] == 5.04 and r["status"] == "not met"
