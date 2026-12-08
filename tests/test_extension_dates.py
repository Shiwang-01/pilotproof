"""H19: extending a pilot late never creates weeks, or a decision day, that are already over."""
import json
from datetime import date, timedelta

from app.close import extension_start
from test_close import c, add_and_sign, GO  # noqa: F401  (fixture)


def test_on_time_extension_follows_the_last_week():
    assert extension_start("2026-12-13", date(2026, 12, 11)) == date(2026, 12, 14)


def test_late_extension_starts_with_the_week_running_today():
    st = extension_start("2026-09-06", date(2026, 12, 8))          # last week ended on a Sunday in September
    assert st == date(2026, 12, 7) and st.weekday() == 0           # the week of Mon 7 Dec is still running
    assert extension_start("2026-09-06", date(2026, 12, 13)) == date(2026, 12, 7)
    assert extension_start("2026-09-06", date(2026, 12, 14)) == date(2026, 12, 14)
    assert extension_start("2026-12-06", date(2026, 12, 8)) == date(2026, 12, 7)   # two days late: no gap


def test_extending_an_overdue_pilot_moves_decision_day_into_the_future(c):
    add_and_sign(c, 6)
    cfg = json.loads(c.path.read_text(encoding="utf-8"))
    shift = timedelta(days=120)                                     # pretend the pilot ended four months ago
    for w in cfg["planned"] + cfg["weeks"]:
        w["start"] = (date.fromisoformat(w["start"]) - shift).isoformat()
        w["end"] = (date.fromisoformat(w["end"]) - shift).isoformat()
    cfg["ends"] = (date.fromisoformat(cfg["ends"]) - shift).isoformat()
    c.path.write_text(json.dumps(cfg), encoding="utf-8")
    s = c.get("/api/pilots/tp/close").json()
    assert s["extend_from"] > (date.today() - timedelta(days=7)).isoformat()
    assert c.post("/api/pilots/tp/close", json={**GO, "decision": "Extend the pilot", "extend": 2}).status_code == 200
    cfg = json.loads(c.path.read_text(encoding="utf-8"))
    new = cfg["planned"][-2:]
    assert new[0]["start"] == s["extend_from"] and cfg["ends"] > date.today().isoformat()
    assert date.fromisoformat(new[0]["start"]).weekday() == date.fromisoformat(cfg["planned"][0]["start"]).weekday()
