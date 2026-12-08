"""Starting a pilot: drafted criteria must quote the notes word for word, and locking writes the pilot."""
import json

from app import setup
from app.trace import Trace

NOTES = """# Kickoff call
Tom: How many managers need to act on alerts?
Nadia: Nine of twelve would be a win.
Nadia: Owen Hale signs off a rollout."""


def crit(**k):
    c = {"proof": "Used", "text": "At least {n} of 12 managers act", "number": 9, "number_said": True,
         "line": 3, "quote": "Nine of twelve would be a win", "meta": "", "flag": None}
    c.update(k)
    return {"criteria": [c]}


def test_validator_accepts_exact_quote():
    assert setup.validator(NOTES)(crit()) is None


def test_validator_rejects_invented_quote():
    assert "word for word" in setup.validator(NOTES)(crit(quote="Ten of twelve would be great"))


def test_validator_rejects_header_line():
    assert "header" in setup.validator(NOTES)(crit(line=1, quote="Kickoff call"))


def test_validator_needs_one_placeholder():
    assert "{n}" in setup.validator(NOTES)(crit(text="At least nine managers act"))


def test_unsaid_number_is_marked_as_suggestion(monkeypatch):
    monkeypatch.setattr(setup.LLM, "json", lambda self, task, prompt, validate: crit(number=10))
    out = setup.draft_criteria(NOTES, {"weeks": 6}, Trace())
    assert out["criteria"][0]["said"] is False      # the model said "said", but 10 is not on line 3


def test_offline_rules_still_draft(monkeypatch):
    monkeypatch.setattr(setup.LLM, "json", lambda self, task, prompt, validate: None)
    out = setup.draft_criteria(NOTES, {"n": 12, "people": "managers", "buyer": "Owen Hale", "weeks": 6}, Trace())
    assert out["offline"] and {c["proof"] for c in out["criteria"]} >= {"Used", "Buyer"}


def test_create_writes_pilot(tmp_path, monkeypatch):
    monkeypatch.setattr(setup, "DATA", tmp_path)
    body = {"pilot": {"startup": "Gapscan", "product": "Alerts", "partner": "Pembury Foods", "n": 12, "people": "managers",
                      "champ": "Nadia Brooks", "buyer": "Owen Hale", "start": "2026-12-14", "weeks": "6", "founder": "Test Founder"},
            "criteria": [{"proof": "Used", "text": ["At least ", {"k": "a", "v": 9}, " of 12"], "line": 3, "quote": "Nine of twelve", "meaning_ok": True}],
            "notes": NOTES, "champion_agreed": True, "signature": "Test Founder",
            "files": [{"name": "usage.csv", "text": "date,manager\n2026-12-14,m-1"}, {"name": "../evil.txt", "text": "x"}]}
    out = setup.create(body)
    d = tmp_path / out["id"]
    cfg = json.loads((d / "pilot.json").read_text(encoding="utf-8"))
    assert cfg["status"] == "starting" and cfg["criteria"][0]["threshold"] == 9 and len(cfg["planned"]) == 6
    assert out["first_review"] == "2026-12-21"
    assert sorted(p.name for p in (d / "sources").iterdir())[1] == "usage.csv"
    assert not (tmp_path / "evil.txt").exists()


def test_create_refuses_without_agreement(tmp_path, monkeypatch):
    monkeypatch.setattr(setup, "DATA", tmp_path)
    try:
        setup.create({"pilot": {}, "criteria": []})
    except ValueError:
        return
    raise AssertionError("expected a refusal")
