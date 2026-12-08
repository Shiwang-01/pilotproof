from pathlib import Path
import subprocess


def test_unknown_review_never_opens_another_pilot():
    js=(Path(__file__).resolve().parents[1]/"web/review.js").read_text(encoding="utf-8")
    assignment=next(l for l in js.splitlines() if l.strip().startswith("PILOT ="))
    fixture="let PILOT;const q=new URLSearchParams('pilot=missing'),pilots=[{id:'other',week:2}];"
    subprocess.run(["node","-e",fixture+assignment+"if(PILOT)process.exit(1)"],check=True)
