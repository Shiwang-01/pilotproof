from test_records import review, decision, WEEK


def test_send_retry_leaves_one_receipt(review):
    client, _ = review
    page = client.get(WEEK).json()["page"]
    client.post(WEEK + "/sign", json=decision(page)).raise_for_status()
    for _ in range(2):
        client.post(WEEK + "/send").raise_for_status()
    assert len(client.get(WEEK).json()["sent"]) == 1
