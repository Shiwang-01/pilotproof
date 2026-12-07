from pathlib import Path


def test_setup_only_offers_uploads_it_saves():
    js=(Path(__file__).resolve().parents[1]/"web/start.js").read_text(encoding="utf-8")
    assert "data-talk" not in js and "Add each new call and email when you run the weekly review" in js
