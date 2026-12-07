from test_records import review, WEEK, decision


def test_invalid_payroll_is_not_saved(review):
    client, data = review
    page = client.get(WEEK).json()["page"]
    client.post(WEEK + "/sign", json=decision(page)).raise_for_status()
    result = client.post(WEEK + "/evidence", json={"filename": "payroll-correction.csv",
                         "content": "site,week_start,overtime_hours\\nVieux-Lyon,2026-12-01,pending"})
    assert result.status_code == 422
    assert client.get(WEEK).json()["continuation"] is None
