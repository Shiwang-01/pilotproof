from app import metrics, close


def test_negative_agreement_and_spoken_label():
    c = {"person":"Buyer Name","kind":"approval"}
    for sentence in ("Not approved.", "We disagreed.", "Approved, but not until Q3."):
        source = {"id":"email_2026-01-01_x.txt","lines":{1:{"speaker":"Buyer Name","text":sentence,"n":1}}}
        assert metrics.approval(c,{},{"s":source})["status"] == "unverified"
    assert close._word(c,{"status":"agreed","agreed":[{"source":"call_2026-01-01_x.txt"}]})[1] == "Agreed in a call"
