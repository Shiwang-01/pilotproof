from app import close
from test_intake import pilot
import json


def test_earlier_contradiction_survives_last_week(pilot,tmp_path,monkeypatch):
    c = pilot["criteria"][0]
    pilot.update(weeks=pilot["planned"][:2],criteria=[c])
    (tmp_path/"tp/pilot.json").write_text(json.dumps(pilot),encoding="utf-8")
    claim = dict(speaker="Nadia",source="call_2026-12-16_x.txt",line=2,quote="Everyone used it!")
    def signature(pid,n,kind):
        if kind=="page":
            flags = [dict(criterion=c["id"],type="conflict",claim=claim)] if n==1 else []
            return {"page":{"results":{c["id"]:dict(status="met",confirmed=12,total=12)},"flags":flags},
                    "record":{"decision":"Hold","reason":"Review again"}}
    monkeypatch.setattr(close.store,"signature",signature)
    monkeypatch.setattr(close.store,"latest",lambda *a:None)
    s=close.summary("tp")
    assert s["criteria"][0]["claim"]["quote"] == claim["quote"]
