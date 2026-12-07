"""Adding a week: the founder's exports, calls and emails are saved as that week's sources, and the week opens for review.

- Exports are saved per week (usage_w1.csv, results_w1.csv); the checks merge every week's rows, so a late file fills a gap.
- Calls and emails are saved with a date in the name, so each quote can point back to its file and line.
- A signed week is never changed here. Late evidence for it goes through the follow-up instead.
"""
import json
import re
from datetime import date, timedelta

from . import store
from .ingest import DATA, pilot_dir

MAX = 2_000_000


def _slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:40] or "notes"


def _talk_name(text, title, default_day, taken):
    kind = "email" if re.search(r"^From: ", text, re.M) else "call"
    m = re.search(r"(\d{4}-\d{2}-\d{2})", title or "")
    day = m.group(1) if m else default_day
    head = next((l.lstrip("# ").strip() for l in text.splitlines() if l.startswith("#")), "")
    stem = re.sub(r"^(call|email)?[_-]?\d{4}-\d{2}-\d{2}[_-]?", "", re.sub(r"\.[a-z]+$", "", title or "")) or head or kind
    base = f"{kind}_{day}_{_slug(stem)}"
    name, k = f"{base}.txt", 2
    while name in taken:
        name, k = f"{base}-{k}.txt", k + 1
    return name


def add_week(pid, n, body):
    d = pilot_dir(pid)
    path = d / "pilot.json"
    cfg = json.loads(path.read_text(encoding="utf-8"))
    if "columns" not in cfg:
        raise ValueError("Sample pilots already have their weeks.")
    planned = {w["n"]: w for w in cfg.get("planned", [])}
    if n not in planned:
        raise ValueError(f"This pilot has no week {n}.")
    if n > len(cfg["weeks"]) + 1:
        raise ValueError(f"Add week {len(cfg['weeks']) + 1} first.")
    if store.signature(pid, n, "page"):
        raise PermissionError(f"Week {n} is signed. Add late evidence from its review instead.")
    week = planned[n]
    files = body.get("files") or []
    need = [k for k in ("usage", "results") if cfg["columns"].get(k)]
    have = {f.get("kind") for f in files}
    missing = [k for k in need if k not in have and not (d / "sources" / f"{k}_w{n}.csv").exists()]
    if missing:
        raise ValueError("Add the " + " and ".join(f"{k} export" for k in missing) + " first.")

    for k, m in (body.get("columns") or {}).items():       # the founder re-mapped a renamed column
        if k in cfg["columns"]:
            for f, v in m.items():
                if f in cfg["columns"][k] and isinstance(v, str) and v.strip():
                    cfg["columns"][k][f] = v.strip()[:80]

    src = d / "sources"
    src.mkdir(exist_ok=True)
    taken = {p.name for p in src.iterdir()}
    saved = []
    for f in files:
        text = str(f.get("text") or "")[:MAX]
        if not text.strip():
            continue
        if f.get("kind") in ("usage", "results"):
            name = f"{f['kind']}_w{n}.csv"
        elif f.get("kind") == "talk":
            name = _talk_name(text, str(f.get("name") or ""), week["end"], taken)
        else:
            continue
        (src / name).write_text(text.replace("\r\n", "\n"), encoding="utf-8")
        taken.add(name)
        saved.append(name)

    if n > len(cfg["weeks"]):
        cfg["weeks"].append({"n": n, "start": week["start"], "end": week["end"]})
    cfg["status"] = "active"
    path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"saved": saved, "week": n, "review": f"/review.html?pilot={pid}&week={n}",
            "early": date.today().isoformat() <= week["end"]}
