from app.pipeline import _display


def test_weekly_card_names_spoken_approval():
    r={"status":"agreed","agreed":[{"source":"call_2026-12-07_terms.txt"}]}
    assert _display({"kind":"approval"},r)=="Agreed in a call"
