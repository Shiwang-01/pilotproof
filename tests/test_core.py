import pytest
from fastapi.testclient import TestClient

from app import metrics, store
from app.extract import verify
from app.ingest import load_pilot, load_sources
from app.judge import notes_validator
from app.trace import Trace

PID = "maison-lumiere"


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DB", tmp_path / "t.db")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("GROQ_API_KEY", "")
    from app.main import app
    return TestClient(app)


def test_missing_data_is_a_range_not_a_zero():
    pilot = load_pilot(PID)
    r = metrics.compute(pilot, load_sources(PID), 3)["c2"]
    assert r["status"] == "unclear" and (r["confirmed"], r["possible"]) == (3, 5)
    assert r["per_site"]["Croix-Rousse"]["missing"] == ["2026-12-01", "2026-12-02"]
    assert r["per_site"]["Croix-Rousse"]["closed"] == ["2026-11-30"]


def test_late_data_fills_the_gap():
    pilot = load_pilot(PID)
    r = metrics.compute(pilot, load_sources(PID, ("sources", "late")), 3)["c2"]
    assert r["status"] == "met" and r["confirmed"] >= 4 and not r["unknown"]


def test_invented_quotes_are_dropped_and_wrong_lines_corrected():
    src = load_sources(PID)
    call = "call_2026-12-03_lea-martin.txt"
    claims = [
        {"source": call, "line": 13, "quote": "the whole team loves it", "criterion": "c2", "stance": "supports"},
        {"source": call, "line": 2, "quote": "nobody wants to go back to the spreadsheet", "criterion": "c2", "stance": "supports"},
        {"source": call, "line": 13, "quote": "every manager uses it daily", "criterion": "c2", "stance": "supports"},
    ]
    kept = verify(claims, src, Trace())
    assert [k["verified"] for k in kept] == ["exact", "moved"]
    assert kept[1]["line"] == 13 and kept[0]["speaker"].startswith("L")


def test_notes_may_only_use_computed_numbers():
    check = notes_validator({"confirmed_active": 3, "possible_active": 5, "threshold": 4})
    assert check({"analysis": "Between 3 and 5 managers, target 4.", "weakest": "Missing days."}) is None
    assert "not in the facts" in check({"analysis": "About 83% of managers use it.", "weakest": "x"})


def test_nothing_is_sent_before_signing(client):
    assert client.post(f"/api/pilots/{PID}/weeks/3/send").status_code == 409


def test_sign_gate_lists_what_is_missing(client):
    r = client.post(f"/api/pilots/{PID}/weeks/3/sign", json={"name": "S", "flags": {"f-c2": {"act": "override", "reason": ""}}})
    assert r.status_code == 422
    missing = " ".join(r.json()["detail"]["missing"])
    assert "reason for overriding" in missing and "Buyer approval" in missing and "decision" in missing


def _sign(client):
    page = client.get(f"/api/pilots/{PID}/weeks/3").json()["page"]
    rec = {"name": "Shiwang Gupta", "decision": page["decisions"][1], "reason": "Usage is unclear until Croix-Rousse data arrives.",
           "flags": {"f-c2": {"act": "ask"}, "f-c4": {"act": "ask-intro"}}, "review_seconds": 95, "digest": page["digest"]}
    return client.post(f"/api/pilots/{PID}/weeks/3/sign", json=rec)


def test_signed_page_is_inked_and_sendable(client):
    r = _sign(client)
    assert r.status_code == 200, r.text
    w = r.json()
    assert w["state"] == "signed" and len(w["signature"]["fingerprint"]) == 64
    d = w["draft"]
    assert "Usage is unclear until Croix-Rousse data arrives." in d and "between 3 and 5" in d
    assert "our call of 3 December (line 13)" in d and "1 and 2 December" in d
    assert _sign(client).status_code == 409                       # a signed page is never re-signed
    assert client.post(f"/api/pilots/{PID}/weeks/3/send").json()["status"] == "recorded"


def test_late_evidence_opens_a_continuation_not_an_edit(client):
    _sign(client)
    fp = client.get(f"/api/pilots/{PID}/weeks/3").json()["signature"]["fingerprint"]
    w = client.post(f"/api/pilots/{PID}/weeks/3/evidence", json={"demo": True}).json()
    c = w["continuation"]
    assert w["signature"]["fingerprint"] == fp                    # signed page untouched
    assert any(ch["before"].startswith("Unclear") and ch["now"].startswith("Met") for ch in c["changes"])
    assert c["question"] == "Does rollout still wait for Marc?"
    r = client.post(f"/api/pilots/{PID}/weeks/3/continuation/sign",
                    json={"digest": c["page"]["digest"], "answer": c["options"][0], "reason": "Usage is fine now, budget is still open.", "name": "Shiwang Gupta"})
    assert r.status_code == 200 and r.json()["continuation"]["signature"]["parent"] == fp
