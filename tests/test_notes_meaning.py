from app.judge import notes_validator

FACTS = {"status": "unclear", "threshold": 4, "confirmed_active": 3, "possible_active": 5, "total_people": 6, "week": 3}


def test_unclear_note_cannot_call_a_miss():
    check = notes_validator(FACTS)
    bad = {"analysis": "3 of 6 managers are active, missing the threshold of 4. The range is 3 to 5.", "weakest": "Two days are missing."}
    assert "unclear" in check(bad)


def test_unclear_note_must_give_the_range():
    check = notes_validator(FACTS)
    assert "range" in check({"analysis": "3 of 6 managers are confirmed active.", "weakest": "Two days are missing."})
    assert check({"analysis": "3 of 6 are confirmed active; with the missing days it could be up to 5, against a target of 4.",
                  "weakest": "Two days are missing."}) is None
