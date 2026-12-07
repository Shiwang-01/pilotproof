import shutil
import subprocess
from pathlib import Path

import pytest


def test_older_preview_cannot_overwrite_current_text():
    node = shutil.which("node")
    if node is None:
        pytest.skip("Node is needed to execute the browser-side race test")
    js = (Path(__file__).resolve().parents[1] / "web/app.js").read_text(encoding="utf-8")
    refresh = js[js.index("let pt ="):js.index("async function signPage")]
    harness = """
const elements = {}, $ = id => elements[id] ||= {value:"Demo",classList:{toggle(){}}};
const signed=()=>false, PID="pilot", N=3, state={};
let callback, waiting=[];
const setTimeout = fn => { callback=fn; }, clearTimeout=()=>{};
const api = () => new Promise(done => waiting.push(done));
"""
    exercise = """
(async()=>{
  refresh(); const old=callback();
  refresh(); const latest=callback();
  waiting[1]({draft:"new", missing:[]}); await latest;
  waiting[0]({draft:"old", missing:["missing"]}); await old;
  if ($("#draftbody").textContent !== "new" || $("#signbtn").disabled) process.exit(1);
})()
"""
    subprocess.run([node, "-e", harness + refresh + exercise], check=True)
