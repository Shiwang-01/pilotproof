from app.judge import notes_validator


def test_notes_cannot_set_computed_fields_or_introduce_numbers():
    check = notes_validator({"confirmed": 3, "possible": 5, "change": -8})
    valid = {"analysis": "3 confirmed, up to 5; change −8.", "weakest": "Missing rows."}
    assert check(valid) is None
    assert check({**valid, "confidence": "high"}) is not None
    assert check({**valid, "analysis": "7 managers."}) is not None
    assert check({**valid, "analysis": "Change +8."}) is not None
    assert check({**valid, "analysis": "Change −42."}) is not None
    assert check({**valid, "weakest": ["Missing rows."]}) is not None
