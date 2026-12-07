from app.ingest import load_pilot, load_sources
from app.metrics import compute


def test_partial_payroll_is_unknown_and_complete_zero_is_a_measurement():
    pilot = load_pilot("maison-lumiere")
    sources = load_sources("maison-lumiere")
    rows = sources["payroll.csv"]["rows"]
    week_start = pilot["weeks"][-1]["start"]
    current = [row for row in rows if row["week_start"] == week_start]
    rows.remove(current[0])
    assert compute(pilot, sources, 3)["c3"]["value"] is None
    rows.append(current[0])
    for row in current:
        row["overtime_hours"] = "0"
    result = compute(pilot, sources, 3)["c3"]
    assert (result["status"], result["value"]) == ("met", -100)
