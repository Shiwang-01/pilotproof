from app import setup
from app.trace import Trace


def test_offline_draft_keeps_spoken_numbers_and_skips_headers(monkeypatch):
    monkeypatch.setattr(setup.LLM, "json", lambda *args: None)
    notes = "# Owen Hale, kickoff\nNadia: Nine of twelve managers.\nNadia: Keep complaints under 3 a week.\nNadia: Cut churn by half."
    cs = setup.draft_criteria(notes, dict(n=12,buyer="Owen Hale",weeks=6), Trace())["criteria"]
    assert [c["text"][1]["v"] for c in cs] == [9,3,50,6]
    assert all(c["line"] > 1 for c in cs) and not cs[-1]["said"]

def test_ratio_target_is_distinct_from_population(monkeypatch):
    from test_setup import NOTES, crit
    for target, model_said, expected in [(12,True,False),(9,False,True)]:
        monkeypatch.setattr(setup.LLM,"json",lambda *args: crit(number=target,number_said=model_said))
        assert setup.draft_criteria(NOTES,{"n":12},Trace())["criteria"][0]["said"] is expected

def test_baseline_is_not_an_agreed_target(monkeypatch):
    monkeypatch.setattr(setup.LLM,"json",lambda *args:None)
    cs=setup.draft_criteria("Nadia: Our November audit found 8% empty.",{"weeks":4},Trace())["criteria"]
    assert not cs[0]["said"]
