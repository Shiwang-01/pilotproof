from app.metrics import median_below
from app.pipeline import _display


def test_under_fifteen_and_absent_timer_are_distinct():
    criterion = {"kind": "median_below", "column": "minutes", "threshold": 15, "unit": "min"}
    week = {"start": "2026-12-01", "end": "2026-12-01"}
    row = {"date": week["start"], "minutes": "15"}
    assert median_below(criterion, {}, [row], week)["status"] == "not met"
    missing = median_below(criterion, {}, [], week)
    assert _display(criterion, missing).lower() == "no data"
