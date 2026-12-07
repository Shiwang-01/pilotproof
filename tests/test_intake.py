"""Adding a week to a founder-made pilot: files are saved for that week, the checks read them, and signed weeks stay shut."""
import json
import shutil
from datetime import date, timedelta
from pathlib import Path

import pytest

from app import ingest, intake, metrics, store

SRC = Path(__file__).resolve().parent.parent / "data" / "pilots" / "gapscan-pembury-foods"


@pytest.fixture
def pilot(tmp_path, monkeypatch):
    if not SRC.exists():
        pytest.skip("needs the Gapscan pilot made with Start a pilot")
    monkeypatch.setattr(ingest, "DATA", tmp_path)
    monkeypatch.setattr(store, "signature", lambda pid, week, kind="page": None)
    shutil.copytree(SRC, tmp_path / "tp")
    cfg = json.loads((tmp_path / "tp/pilot.json").read_text(encoding="utf-8"))
    cfg.update(id="tp", weeks=[], status="starting")
    (tmp_path / "tp/pilot.json").write_text(json.dumps(cfg), encoding="utf-8")
    for f in (tmp_path / "tp/sources").glob("*_w*.csv"):
        f.unlink()
    return cfg


def files(cfg, empty_pct=7):
    start = date.fromisoformat(cfg["start"])
    u, r = cfg["columns"]["usage"], cfg["columns"]["results"]
    usage = [f"{u['when']},{u['who']},{u['use']}"]
    for i in range(7):
        for m in range(1, 13):
            usage.append(f"{start + timedelta(days=i)},m-{m},{0 if m in (4, 9) else 3}")
    results = [f"{r['when']},{r['top']},{r['bottom']}", f"{start},{empty_pct * 10},1000"]
    return [{"kind": "usage", "name": "u.csv", "text": "\n".join(usage)},
            {"kind": "results", "name": "r.csv", "text": "\n".join(results)},
            {"kind": "talk", "name": None, "text": "# Weekly call\nNadia: The managers love the alerts."}]


def test_add_week_saves_files_and_opens_the_week(pilot, tmp_path):
    out = intake.add_week("tp", 1, {"files": files(pilot)})
    names = sorted(out["saved"])
    assert names[0].startswith("call_") and names[0].endswith("_weekly-call.txt")
    assert names[1:] == ["results_w1.csv", "usage_w1.csv"]
    cfg = json.loads((tmp_path / "tp/pilot.json").read_text(encoding="utf-8"))
    assert cfg["status"] == "active" and [w["n"] for w in cfg["weeks"]] == [1]
    assert out["review"] == "/review.html?pilot=tp&week=1"


def test_checks_read_the_new_week(pilot):
    intake.add_week("tp", 1, {"files": files(pilot)})
    p = ingest.load_pilot("tp")
    kinds = {c["proof"]: c["kind"] for c in p["criteria"] if c["proof"] != "worked"}
    assert kinds == {"used": "active_weekly", "approved": "approval"}
    rate = next(c for c in p["criteria"] if c["kind"] == "rate")
    assert rate["direction"] == "below"
    got = metrics.rate(rate, p, ingest.load_sources("tp"), p["weeks"][0], None)
    assert got["status"] == "not met" and got["value"] == 7.0


def test_rate_met_when_under_target(pilot):
    intake.add_week("tp", 1, {"files": files(pilot, empty_pct=4)})
    p = ingest.load_pilot("tp")
    rate = next(c for c in p["criteria"] if c["kind"] == "rate")
    assert metrics.rate(rate, p, ingest.load_sources("tp"), p["weeks"][0], None)["status"] == "met"


def test_refuses_missing_export_and_skipped_week(pilot):
    with pytest.raises(ValueError, match="results export"):
        intake.add_week("tp", 1, {"files": files(pilot)[:1]})
    with pytest.raises(ValueError, match="week 1 first"):
        intake.add_week("tp", 2, {"files": files(pilot)})


def test_signed_week_is_not_changed(pilot, monkeypatch):
    monkeypatch.setattr(store, "signature", lambda pid, week, kind="page": {"by": "x"})
    with pytest.raises(PermissionError):
        intake.add_week("tp", 1, {"files": files(pilot)})


def test_samples_cannot_take_new_weeks():
    with pytest.raises(ValueError, match="Sample"):
        intake.add_week("maison-lumiere", 1, {"files": []})
