import json
from app import close, ingest, store
from test_intake import pilot


def test_extension_requires_new_evidence(pilot,tmp_path,monkeypatch):
    path = tmp_path/"tp/pilot.json"
    pilot.update(weeks=pilot["planned"][:1],ends="2001-01-01",criteria=[])
    path.write_text(json.dumps(pilot),encoding="utf-8")
    monkeypatch.setattr(store,"signature",lambda pid,n,kind: {"page":{},"record":{"decision":"Hold","reason":"Review next week"}} if kind=="page" else None)
    monkeypatch.setattr(store,"latest",lambda *args: {"page":{"signed":[1]},"record":{"extend":2,"reason":"Await buyer","name":"Test Founder"},"signed_at":0})
    assert close.summary("tp")["blocker"]
