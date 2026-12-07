import shutil

import pytest
from fastapi.testclient import TestClient

from app import ingest, store
from app.main import app


PID = "maison-lumiere"
WEEK = f"/api/pilots/{PID}/weeks/3"


@pytest.fixture
def review(tmp_path, monkeypatch):
    data = tmp_path / "pilots"
    shutil.copytree(ingest.DATA, data)
    monkeypatch.setattr(ingest, "DATA", data)
    monkeypatch.setattr(store, "DB", tmp_path / "state.db")
    monkeypatch.setenv("GEMINI_API_KEY", "")
    monkeypatch.setenv("GROQ_API_KEY", "")
    return TestClient(app), data / PID


def decision(page, name="Sample Founder"):
    return {
        "digest": page["digest"], "name": name, "decision": page["decisions"][1],
        "reason": "Wait for the complete source window.",
        "flags": {f["id"]: {"act": f["actions"][0]["act"]} for f in page["flags"]},
    }


def test_signed_source_matches_text_that_was_reviewed(review):
    client, data = review
    page = client.get(WEEK).json()["page"]
    signed = client.post(WEEK + "/sign", json=decision(page)).json()
    call = next(s for s in page["sources"] if s["kind"] == "call")
    file = data / call["folder"] / call["id"]
    original = file.read_text(encoding="utf-8")
    file.write_text(original + "\n# Later correction\n", encoding="utf-8")
    loaded = client.get(WEEK).json()
    saved = next(s for s in loaded["page"]["sources"] if s["id"] == call["id"])
    assert saved.get("text") == original
    assert loaded["signature"]["fingerprint"] == signed["signature"]["fingerprint"]


def test_signed_continuation_keeps_its_reviewed_evidence(review):
    client, data = review
    page = client.get(WEEK).json()["page"]
    client.post(WEEK + "/sign", json=decision(page)).raise_for_status()
    cont = client.post(WEEK + "/evidence", json={"demo": True}).json()["continuation"]
    answer = {"answer": cont["options"][0], "reason": "Marc still owns rollout approval.",
              "name": "Sample Founder", "digest": cont["page"]["digest"]}
    signed = client.post(WEEK + "/continuation/sign", json=answer).json()["continuation"]
    late = next((data / "late").glob("*.csv"))
    late.write_text(late.read_text(encoding="utf-8").splitlines()[0] + "\n", encoding="utf-8")
    loaded = client.get(WEEK).json()["continuation"]
    assert loaded["signature"] == signed["signature"]
    assert loaded["page"] == signed["page"]
