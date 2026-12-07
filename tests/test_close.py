"""Decision day: it opens only when every week is signed, closing is signed once, and it ends or extends the pilot."""
import json
import shutil
from datetime import date, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app import ingest, store
from app.main import app

SRC = Path(__file__).resolve().parent.parent / "data" / "pilots" / "gapscan-pembury-foods"
RATE = [7.0, 6.2, 5.6, 4.9, 4.6, 4.4]


@pytest.fixture
def c(tmp_path, monkeypatch):
    if not SRC.exists():
        pytest.skip("needs the Gapscan pilot made with Start a pilot")
    monkeypatch.setattr(ingest, "DATA", tmp_path / "pilots")
    monkeypatch.setattr(store, "DB", tmp_path / "test.db")
    shutil.copytree(SRC, tmp_path / "pilots" / "tp")
    p = tmp_path / "pilots" / "tp" / "pilot.json"
    cfg = json.loads(p.read_text(encoding="utf-8"))
    cfg.update(id="tp", weeks=[], status="starting")
    p.write_text(json.dumps(cfg), encoding="utf-8")
    client = TestClient(app)
    client.cfg, client.path = cfg, p
    return client


def add_and_sign(c, upto, owen_agrees=True):
    u, r = c.cfg["columns"]["usage"], c.cfg["columns"]["results"]
    for n in range(1, upto + 1):
        start = date.fromisoformat(c.cfg["planned"][n - 1]["start"])
        usage = [f"{u['when']},{u['who']},{u['use']}"] + [f"{start + timedelta(days=i)},m-{m},3" for i in range(7) for m in range(1, 13)]
        files = [{"kind": "usage", "name": "u.csv", "text": "\n".join(usage)},
                 {"kind": "results", "name": "r.csv", "text": f"{r['when']},{r['top']},{r['bottom']}\n{start},{round(RATE[n - 1] * 10)},1000"}]
        if n == 6 and owen_agrees:
            files.append({"kind": "talk", "name": f"email_{start + timedelta(days=4)}_owen.txt",
                          "text": "From: Owen Hale\nSubject: Rollout\nApproved for all 40 stores from March, subject to contract."})
        assert c.post(f"/api/pilots/tp/weeks/{n}/intake", json={"files": files}).status_code == 200
        page = c.get(f"/api/pilots/tp/weeks/{n}").json()["page"]
        rec = {"flags": {f["id"]: {"act": next(a["act"] for a in f["actions"] if a["act"] != "override")} for f in page["flags"]},
               "decision": "Continue the pilot as planned", "reason": "As expected this week.", "name": "Test Founder", "digest": page["digest"]}
        assert c.post(f"/api/pilots/tp/weeks/{n}/sign", json=rec).status_code == 200


GO = {"decision": "Move to a paid rollout", "reason": "Both targets held and Owen agreed.", "name": "Test Founder"}


def test_opens_only_after_the_last_week_is_signed(c):
    add_and_sign(c, 5)
    s = c.get("/api/pilots/tp/close").json()
    assert s["blocker"] and "week 6" in s["blocker"]
    assert c.post("/api/pilots/tp/close", json=GO).status_code == 422


def test_summary_counts_every_signed_week(c):
    add_and_sign(c, 6)
    s = c.get("/api/pilots/tp/close").json()
    assert s["blocker"] is None and s["signed"] == [1, 2, 3, 4, 5, 6]
    rate = next(x for x in s["criteria"] if x["kind"] == "rate")
    assert [t for t, _ in rate["cells"]] == ["bad", "bad", "bad", "good", "good", "good"] and rate["word"] == "Met"
    assert "last 3 weeks" in rate["line"]
    buyer = next(x for x in s["criteria"] if x["kind"] == "approval")
    assert buyer["word"] == "Agreed in writing" and buyer["claim"]["quote"].startswith("Approved for all 40 stores")
    assert s["verdict"][1] == "Unproven" and "cost savings" in s["verdict"][2].lower()      # nothing measured money
    assert s["recommendation"]["value"] == "Move to a paid rollout" and "cost savings" in s["recommendation"]["weak"]
    row = next(x for x in c.get("/api/pilots").json() if x["id"] == "tp")
    assert row["decide"] and row["state"] == "needs" and row["verdict"] == "Unproven"


def test_no_buyer_agreement_means_extend(c):
    add_and_sign(c, 6, owen_agrees=False)
    assert c.get("/api/pilots/tp/close").json()["recommendation"]["value"] == "Extend the pilot"


def test_closing_ends_the_pilot_once(c):
    add_and_sign(c, 6)
    assert c.post("/api/pilots/tp/close/draft", json={**GO, "reason": ""}).json()["missing"] == ["Write your reason"]
    assert c.post("/api/pilots/tp/close/send").status_code == 409            # nothing to send before signing
    out = c.post("/api/pilots/tp/close", json=GO).json()
    assert "My decision: Move to a paid rollout." in out["draft"] and out["record"]["agent_recommended"] == "Move to a paid rollout"
    assert json.loads(c.path.read_text(encoding="utf-8"))["status"] == "ended"
    assert c.post("/api/pilots/tp/close", json=GO).status_code == 409
    assert c.post("/api/pilots/tp/close/send").status_code == 200
    s = c.get("/api/pilots/tp/close").json()
    assert s["closed"]["sent"] and s["closed"]["record"]["name"] == "Test Founder"
    row = next(x for x in c.get("/api/pilots").json() if x["id"] == "tp")
    assert row["state"] == "ended" and row["verdict"] == "Rolled out"


def test_extending_adds_weeks_and_moves_decision_day(c):
    add_and_sign(c, 6)
    out = c.post("/api/pilots/tp/close", json={**GO, "decision": "Extend the pilot", "extend": 2}).json()
    assert out["outcome"] == "Extend the pilot by 2 weeks"
    cfg = json.loads(c.path.read_text(encoding="utf-8"))
    assert cfg["status"] == "active" and len(cfg["planned"]) == 8
    assert cfg["ends"] == (date.fromisoformat(cfg["planned"][-1]["end"]) + timedelta(days=5)).isoformat()
    s = c.get("/api/pilots/tp/close").json()
    assert s["closed"] is None and s["extended"]["weeks"] == 2 and "week 8" in s["blocker"]
    assert c.post("/api/pilots/tp/close/send").status_code == 200             # the extension note can still be marked sent


def test_extend_needs_a_length(c):
    add_and_sign(c, 6)
    r = c.post("/api/pilots/tp/close", json={**GO, "decision": "Extend the pilot", "extend": 9})
    assert r.status_code == 422


@pytest.fixture
def sample(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DB", tmp_path / "test.db")
    from app import main
    main.seed_signed("roomready-harbour")
    return TestClient(app)


def test_finished_sample_arrives_signed_and_open(sample):
    s = sample.get("/api/pilots/roomready-harbour/close").json()
    assert s["signed"] == [1, 2, 3, 4, 5, 6] and s["blocker"] is None
    assert s["recommendation"]["value"] == "Extend the pilot"          # usage fell for two weeks; a late slip is not a stop
    assert "Marcus agreed in week 5" in s["recommendation"]["text"]


def test_closing_a_sample_keeps_its_files_and_reset_replays_it(sample):
    path = ingest.DATA / "roomready-harbour" / "pilot.json"
    before = path.read_text(encoding="utf-8")
    assert sample.post("/api/pilots/roomready-harbour/close", json={**GO, "decision": "Stop the pilot"}).status_code == 200
    assert path.read_text(encoding="utf-8") == before
    row = next(x for x in sample.get("/api/pilots").json() if x["id"] == "roomready-harbour")
    assert row["state"] == "ended" and row["verdict"] == "Stopped"
    assert sample.post("/api/pilots/roomready-harbour/reset").status_code == 200
    s = sample.get("/api/pilots/roomready-harbour/close").json()
    assert s["closed"] is None and s["signed"] == [1, 2, 3, 4, 5, 6]


def test_unfinished_samples_stay_shut():
    s = TestClient(app).get("/api/pilots/maison-lumiere/close").json()
    assert s["blocker"] and s["closed"] is None
