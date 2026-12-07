import json

import pytest

from app import intake
from test_intake import pilot, files


@pytest.mark.parametrize("ended", [False, True])
def test_no_next_week_without_open_pilot_and_previous_signature(pilot, tmp_path, monkeypatch, ended):
    intake.add_week("tp", 1, {"files": files(pilot)})
    if ended:
        path = tmp_path / "tp/pilot.json"
        cfg = json.loads(path.read_text(encoding="utf-8"))
        cfg["status"] = "ended"
        path.write_text(json.dumps(cfg), encoding="utf-8")
        monkeypatch.setattr(intake.store, "signature", lambda pid,n,kind: n == 1)
    with pytest.raises(PermissionError):
        intake.add_week("tp", 2, {"files": files(pilot)})
    assert not (tmp_path / "tp/sources/usage_w2.csv").exists()
