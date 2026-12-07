import json,shutil
import pytest
from app import main,ingest,store


def test_seed_uses_same_decision_gate_as_founder(tmp_path,monkeypatch):
    name="roomready-harbour"
    shutil.copytree(ingest.DATA/name,tmp_path/name)
    monkeypatch.setattr(ingest,"DATA",tmp_path)
    monkeypatch.setattr(store,"DB",tmp_path/"seed.db")
    p=tmp_path/name/"pilot.json"
    cfg=json.loads(p.read_text(encoding="utf-8"))
    cfg["presigned"]["weeks"][0]["decision"]="An unlisted decision"
    p.write_text(json.dumps(cfg),encoding="utf-8")
    with pytest.raises(ValueError,match="Choose a decision"):
        main.seed_signed(name)
    assert store.signature(name,1,"page") is None
