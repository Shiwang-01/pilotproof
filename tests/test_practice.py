"""H18: a real pilot can't sign a week before it is over, and sample files are offered only in practice pilots."""
import json
from pathlib import Path

from test_close import c, add_and_sign, SRC  # noqa: F401  (fixture)


def make_real(c):
    c.cfg["practice"] = False
    c.path.write_text(json.dumps(c.cfg), encoding="utf-8")


def test_real_pilot_cannot_sign_a_week_that_has_not_ended(c):
    make_real(c)                                   # Gapscan's weeks start 14 Dec 2026, still ahead
    week1 = c.cfg["planned"][0]
    u, r = c.cfg["columns"]["usage"], c.cfg["columns"]["results"]
    files = [{"kind": "usage", "name": "u.csv", "text": f"{u['when']},{u['who']},{u['use']}\n{week1['start']},m-1,3"},
             {"kind": "results", "name": "r.csv", "text": f"{r['when']},{r['top']},{r['bottom']}\n{week1['start']},50,1000"}]
    assert c.post("/api/pilots/tp/weeks/1/intake", json={"files": files}).status_code == 200
    page = c.get("/api/pilots/tp/weeks/1").json()["page"]
    rec = {"flags": {f["id"]: {"act": next(a["act"] for a in f["actions"] if a["act"] != "override")} for f in page["flags"]},
           "decision": page["decisions"][0], "reason": "As expected this week.", "name": "Test Founder", "digest": page["digest"]}
    assert any("Sign it after that" in m for m in c.post("/api/pilots/tp/weeks/1/draft", json=rec).json()["missing"])
    out = c.post("/api/pilots/tp/weeks/1/sign", json=rec)
    assert out.status_code == 422 and any("Sign it after that" in m for m in out.json()["detail"]["missing"])


def test_practice_pilot_signs_early_and_is_labelled(c):
    add_and_sign(c, 1)                             # the copied Gapscan pilot is a practice pilot
    row = next(x for x in c.get("/api/pilots").json() if x["id"] == "tp")
    assert row["practice"] is True and c.get("/api/pilots/tp/close").json()["pilot"]["practice"] is True


def test_sample_files_only_in_practice_pilots():
    web = Path(__file__).resolve().parents[1] / "web"
    assert web.joinpath("week.js").read_text(encoding="utf-8").count("!P.practice ? null") == 2
    assert "!isPractice()" in web.joinpath("start.js").read_text(encoding="utf-8")
