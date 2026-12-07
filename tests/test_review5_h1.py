import shutil
import subprocess
from pathlib import Path

import pytest


def test_add_week_link_selects_next_planned_week():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is needed to execute the browser script")
    script = (Path(__file__).resolve().parents[1] / "web/week.js").read_text(encoding="utf-8")
    # Execute the real route selection with one reached week and two planned weeks.
    boot = script.split("(async function boot()", 1)[1].split("P.columns = P.columns || {};", 1)[1]
    selection = boot.split("document.title", 1)[0]
    probe = "const P={weeks:[{n:1}],planned:[{n:1},{n:2}]},q=new URLSearchParams('week=2');let N,WK;"
    subprocess.run([node, "-e", probe + selection + "if(WK.n!==2) process.exit(1)"], check=True)
