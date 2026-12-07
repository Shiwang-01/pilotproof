from pathlib import Path
import shutil
import subprocess
import pytest


def test_empty_week_and_quoted_csv_source_view():
    node = shutil.which("node")
    if not node:
        pytest.skip("Node runs this browser-side regression")
    js = (Path(__file__).resolve().parents[1] / "web/app.js").read_text(encoding="utf8")
    functions = js[js.index("function csvTable"):js.index("async function openSource")]
    functions += js[js.index("function openUsage"):js.index("function openMentions")]
    script = """
const h = (...args) => args, long = s => s, openDrawer = () => {};
const W={page:{week:{n:3},criteria:[{id:"u",kind:"active_weekly"}],
results:{u:{rows:null,per_site:{},history:[]}}}};
openUsage();
const raw='site,note\\nLyon,"ready, pending"';
if (!csvTable(raw).includes(raw)) process.exit(1);
"""
    subprocess.run([node, "-e", functions + script], check=True)
