"""Adding a week: the founder's exports, calls and emails are saved as that week's sources, and the week opens for review.

- Exports are saved per week (usage_w1.csv, results_w1.csv); the checks merge every week's rows, so a late file fills a gap.
- Calls and emails are saved with a date in the name, so each quote can point back to its file and line.
- A signed week is never changed here. Late evidence for it goes through the follow-up instead.
"""
import csv
import io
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
    if cfg.get("status") == "ended" or (n > 1 and not store.signature(pid, n - 1, "page")):
        raise PermissionError("The pilot has ended." if cfg.get("status") == "ended" else f"Sign week {n - 1} first.")
    week = planned[n]
    files = body.get("files") or []
    if not isinstance(files, list) or any(not isinstance(f, dict) or f.get("kind") not in ("usage", "results", "talk")
                                          or not isinstance(f.get("text"), str) or not f["text"].strip() for f in files):
        raise ValueError("Each file needs a kind and nonempty text.")
    if any(len(f["text"].encode("utf-8")) > MAX for f in files):
        raise ValueError("Each file must fit within the 2 MB intake limit.")
    need = [k for k in ("usage", "results") if cfg["columns"].get(k)]
    have = {f.get("kind") for f in files}
    missing = [k for k in need if k not in have and not (d / "sources" / f"{k}_w{n}.csv").exists()]
    if missing:
        raise ValueError("Add the " + " and ".join(f"{k} export" for k in missing) + " first.")

    remaps = body.get("columns") or {}
    if not isinstance(remaps, dict) or any(k not in have or not isinstance(m, dict) for k, m in remaps.items()):
        raise ValueError("Column mappings require the matching export.")
    mappings = {k: dict(v) for k, v in cfg["columns"].items()}
    for k, m in remaps.items():
        if k in cfg["columns"]:
            for f, v in m.items():
                if f in cfg["columns"][k] and isinstance(v, str) and v.strip():
                    mappings[k][f] = v.strip()[:80]
    for f in files:
        k = f["kind"]
        if k == "talk":
            named_day = re.search(r"\d{4}-\d{2}-\d{2}", str(f.get("name") or ""))
            if named_day:
                try:
                    date.fromisoformat(named_day.group())
                except ValueError:
                    raise ValueError(f"{f.get('name')} has a date that doesn't exist. Rename it with the real date.") from None
            continue
        mapping = mappings.get(k, {})
        fields = ("who", "when", "use") if k == "usage" else ("when", "top", "bottom")
        header = next(csv.reader(io.StringIO(f["text"])), [])
        if any(mapping.get(field) and mapping[field] not in header for field in fields):
            raise ValueError("Mapped columns must exist in the export.")
        cfg.setdefault("source_columns", {})[f"{k}_w{n}.csv"] = mapping

    src = d / "sources"
    src.mkdir(exist_ok=True)
    taken = {p.name for p in src.iterdir()}
    saved = []
    for f in files:
        text = f["text"]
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
