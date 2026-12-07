import shutil
import subprocess
from pathlib import Path
import pytest


def test_midweek_result_counts_in_preview():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node is needed to execute the browser script")
    script = (Path(__file__).resolve().parents[1]/"web/week.js").read_text(encoding="utf-8")
    functions = script[script.index("function parse("):script.index("/* ---------- head:")]
    fixture = "const WK={start:'2026-01-01',end:'2026-01-07'},P={columns:{results:{when:'date',top:'v'}}};"
    subprocess.run([node,"-e",fixture+functions+"if(checkCsv('results','date,v\\n2026-01-03,4','x').found!==1)process.exit(1)"],check=True)
