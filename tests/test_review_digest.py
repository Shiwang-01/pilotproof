from test_records import review, decision, WEEK


def test_signature_requires_the_reviewed_version(review):
    client, _ = review
    page = client.get(WEEK).json()["page"]
    record = decision(page)
    record.pop("digest")
    assert client.post(WEEK + "/sign", json=record).status_code == 409
