import shutil,subprocess
from pathlib import Path
import pytest


def test_review_weekday_follows_first_day():
    node=shutil.which("node")
    if not node:
        pytest.skip("Node is needed to execute the browser script")
    js=(Path(__file__).resolve().parents[1]/"web/start.js").read_text(encoding="utf-8")
    body=js[js.index("function showDecide()"):js.index("f1.addEventListener")]
    dates=js[js.index("const day ="):js.index("const d = {};")]
    fixture="const label={}, $=()=>label, d={start:'2026-12-09',decide:'2027-01-10'},read1=()=>{};"
    subprocess.run([node,"-e",fixture+dates+body+"showDecide();if(!label.innerHTML.includes('every Wednesday'))process.exit(1)"],check=True)
