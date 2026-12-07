from app import close
from test_intake import pilot


def test_unstarted_decision_day_is_readable_and_blocked(pilot):
    summary = close.summary("tp")
    assert summary["blocker"] and summary["recommendation"] is None
