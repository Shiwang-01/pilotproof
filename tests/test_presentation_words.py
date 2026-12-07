from app.draft import build


def test_update_preserves_each_signed_text_verbatim():
    page = {
        "pilot": {"champion": {"name": "Léa"}, "budget_owner": {"name": "Marc"}},
        "week": {"n": 3, "start": "2026-12-01", "end": "2026-12-07"},
        "flags": [{"id": "budget", "proof": "approved", "type": "missing"}],
    }
    record = {
        "flags": {"budget": {"act": "override", "reason": "Budget pending (call)", "mind": "See Marc’s reply…"}},
        "decision": "Hold rollout until the data is complete", "reason": "Wait for the export",
        "name": "Sample Founder",
    }
    lines = build(page, record).splitlines()
    assert "On the budget: Budget pending (call)" in lines
    assert "Next week's check: See Marc’s reply…" in lines
    assert "My decision: Hold rollout until the data is complete" in lines
    assert "Wait for the export" in lines
