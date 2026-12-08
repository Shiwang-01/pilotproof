from pathlib import Path
import subprocess


def test_switching_to_real_discards_generated_files_only():
    js=(Path(__file__).resolve().parents[1]/"web/start.js").read_text(encoding="utf-8")
    render=js[js.index("function renderSources()"):js.index("function isPractice()")]
    script="""const isPractice=()=>false,$=()=>({}),srcHTML=()=>'',sampleUsage=()=>'',sampleAudit=()=>'';
const crits=[{src:'usage'},{src:'results'}],sources={usage:{generated:true,text:'demo'},results:{text:'mine'}};
"""
    subprocess.run(["node","-e",script+render+"renderSources();if(sources.usage.text || sources.results.text!=='mine')process.exit(1)"],check=True)
