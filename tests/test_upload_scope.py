from test_records import WEEK, review, decision


def test_sources_are_append_only_within_a_week(review):
    client, _ = review
    page = client.get(WEEK).json()["page"]
    client.post(WEEK + "/sign", json=decision(page)).raise_for_status()
    upload = {"filename": "meeting.txt", "content": "Sample meeting note"}
    first = client.post(WEEK + "/evidence", json=upload)
    first.raise_for_status()
    assert first.json()["continuation"]["added"][0]["folder"] == "uploads-3"
    assert client.post(WEEK + "/evidence", json=upload).status_code == 409
