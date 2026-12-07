from app import metrics


def test_adoption_counts_only_observed_roster_members_on_open_days():
    pilot = {"sites": {"Lyon": ["a", "b"], "Paris": ["c"]},
             "closures": [{"site": "Paris", "date": "2026-12-01"}]}
    week = {"start": "2026-12-01", "end": "2026-12-01"}
    def row(site, manager, count):
        return {"site": site, "manager": manager, "date": week["start"], "schedules_built": count}

    rows = [row("Lyon", "a", "1"), row("Lyon", "b", ""), row("Paris", "c", "1"),
            row("Lyon", "guest", "1")]
    result = metrics.active_weekly({"threshold": 2}, pilot, rows, week)
    assert (result["confirmed"], result["possible"], result["status"]) == (1, 2, "unclear")
    assert result["unknown"] == ["b"]
    assert result["per_site"]["Lyon"]["covered"] == 0
    assert not result["complete"]
    rows[1]["schedules_built"] = "0"
    result = metrics.active_weekly({"threshold": 2}, pilot, rows, week)
    assert (result["confirmed"], result["possible"], result["status"]) == (1, 1, "not met")
    assert result["complete"]
