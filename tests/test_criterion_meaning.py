"""H20: a real quote and a matching number can still back a different criterion. Each criterion is split into its
target, what counts and how often; whatever the quote doesn't cover must be confirmed before the pilot can be locked."""
import pytest

from app import setup
from test_setup import NOTES

T = lambda before, n, after: [before, {"k": "a", "v": n}, after]
INFO = {"people": "store managers", "buyer": "Owen Hale", "champ": "Nadia Brooks"}


def ok(parts):
    return {p["k"]: p["ok"] for p in parts}


def test_attending_training_does_not_back_weekly_use():
    p = setup.parts("Used", T("At least ", 9, " stores use it every week"), "Nine of twelve stores attended training.", INFO)
    assert [x["v"] for x in p] == ["9 stores", "Use it", "Every week"]
    assert ok(p) == {"Target": True, "What counts": False, "How often": False}


def test_a_quote_that_says_everything_needs_no_confirmation():
    p = setup.parts("Used", T("At least ", 9, " of the 12 store managers act on an alert every week"),
                    "Nine of twelve managers acting on alerts every week would be a win.", INFO)
    assert all(x["ok"] for x in p) and p[0]["v"] == "9 of 12 store managers"


def test_a_deadline_is_not_a_target_number_and_buyer_parts_are_named():
    p = setup.parts("Worked", T("Achieve cost savings that equal the pilot cost by week ", 6, ""), "It should pay for itself.", INFO)
    assert p[0]["v"] == "By week 6" and not p[0]["ok"]
    b = setup.parts("Buyer", T("Obtain rollout sign-off from the budget owner by week ", 6, ""), "Owen Hale signs off a rollout.", INFO)
    assert [x["k"] for x in b] == ["Who agrees", "What counts", "By when"] and ok(b) == {"Who agrees": True, "What counts": True, "By when": False}


def _body(**c):
    crit = {"proof": "Used", "text": T("At least ", 9, " of 12 managers use it every week"), "line": 3, "quote": "Nine of twelve", **c}
    return {"pilot": {"startup": "A", "product": "X", "partner": "B", "n": 12, "people": "managers", "champ": "Nadia Brooks",
                      "buyer": "Owen Hale", "start": "2026-12-14", "weeks": "6", "founder": "Test Founder"},
            "criteria": [crit], "notes": NOTES, "champion_agreed": True, "signature": "Test Founder"}


def test_lock_refuses_until_the_uncovered_parts_are_confirmed(tmp_path, monkeypatch):
    monkeypatch.setattr(setup, "DATA", tmp_path)
    with pytest.raises(ValueError, match="what counts and how often"):
        setup.create(_body())
    with pytest.raises(ValueError, match="what counts"):
        setup.create(_body(meaning_ok="yes"))                     # only a real true counts
    assert setup.create(_body(meaning_ok=True))["id"]


def test_lock_rechecks_an_edited_number(tmp_path, monkeypatch):
    monkeypatch.setattr(setup, "DATA", tmp_path)
    body = _body(text=T("At least ", 11, " of 12 managers use it every week"), meaning_ok=False)
    with pytest.raises(ValueError, match="target"):              # the founder typed 11; Nadia said nine
        setup.create(body)


def test_draft_carries_the_parts(monkeypatch):
    from app.trace import Trace
    monkeypatch.setattr(setup.LLM, "json", lambda *a: None)
    c = setup.draft_criteria(NOTES, {"n": 12, "people": "managers", "buyer": "Owen Hale", "weeks": 6}, Trace())["criteria"][0]
    assert [p["k"] for p in c["parts"]] == ["Target", "What counts", "How often"]
