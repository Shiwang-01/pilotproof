from pathlib import Path
import subprocess


def test_changed_suggestion_requires_a_fresh_tick():
    js=(Path(__file__).resolve().parents[1]/"web/start.js").read_text(encoding="utf-8")
    handler=js[js.index('$("#crit").addEventListener("input"'):js.index('$("#crit").addEventListener("change"')]
    script="""const c={id:'c1',text:['',{v:9},''],meaning_ok:true},crits=[c],openParts=()=>[{}];
const e={target:{matches:()=>true,dataset:{c:'c1'},value:'10',closest:()=>({querySelector:()=>null})}};
const $=()=>({addEventListener:(type,fn)=>fn(e)});
"""
    subprocess.run(["node","-e",script+handler+"if(c.meaning_ok)process.exit(1)"],check=True)
