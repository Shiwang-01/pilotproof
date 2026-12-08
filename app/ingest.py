"""Read a pilot's config and sources. Every text line and CSV row keeps its file line number,
so any claim can point back to exactly where it came from."""
import csv
import io
import json
import re
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data" / "pilots"
SPEAKER = re.compile(r"^([A-ZÀ-Ý][\w'À-ÿ\- ]{1,40}?):\s+(.*)$")


def pilot_dir(pid: str) -> Path:
    d = (DATA / pid).resolve()
    if DATA.resolve() not in d.parents or not (d / "pilot.json").exists():
        raise FileNotFoundError(pid)
    return d


def load_pilot(pid: str) -> dict:
    return engine_view(json.loads((pilot_dir(pid) / "pilot.json").read_text(encoding="utf-8")))


LEAD = re.compile(r"^(reduce|increase|achieve|cut|raise|lower|improve|grow|get|keep|bring)\s+(the\s+)?", re.I)
DOWN = re.compile(r"\b(reduce|down|below|under|less|fewer|lower|cut|drop)\b", re.I)


def _short(c, people):
    if c["proof"] == "used":
        return f"{people[:1].upper()}{people[1:]} using it"
    if c["proof"] == "approved":
        return "Buyer approval"
    t = LEAD.sub("", c["text"])
    t = re.split(r"\s(?:to|by|within|that|from|against|below|above|under|over)\s", t)[0]
    return (t[:1].upper() + t[1:])[:40]


def engine_view(cfg: dict) -> dict:
    """Pilots created with "Start a pilot" store what the founder confirmed (people, columns, criteria in plain words).
    This maps them onto the engine's fields, so every pilot runs through the same checks. The file itself is not changed."""
    if "columns" not in cfg:
        return cfg
    cfg = json.loads(json.dumps(cfg))
    people = cfg.get("vocab", {}).get("people") or "people"
    cfg["vocab"] = {"people": people, "person": people[:-1] if people.endswith("s") else people,
                    "site": "site", "sites": "sites", "action": "used it"}
    cfg["length_weeks"] = cfg.get("length", 6)
    cfg["champion"].setdefault("site", "")
    cols = cfg["columns"]
    if cols.get("usage"):
        u = cols["usage"]
        cfg["usage"] = {"file": u.get("file", ""), "user": u["who"], "count": u["use"], "date": u["when"], "site": None}
    cfg.setdefault("sites", None)                          # who takes part is read from the usage export
    for c in cfg["criteria"]:
        c["proof"] = {"buyer": "approved"}.get(c["proof"], c["proof"])
        if c["proof"] == "used":
            c["kind"] = "active_weekly"
        elif c["proof"] == "worked":
            r = cols.get("results")
            if r and "%" in c["text"] and not c["text"].startswith("Proposed result target:") and not re.search(r"\b(baseline|relative)\b|\bby\s+\d+(?:\.\d+)?\s*%", c["text"], re.I):
                c.update(kind="rate", columns=r, unit="%", direction="below" if DOWN.search(c["text"]) else "above")
            else:
                c["kind"] = "unmeasured"
        elif c["proof"] == "approved":
            c["kind"] = "approval"
        c["short"] = _short(c, people)
    return cfg


def list_pilots() -> list[dict]:
    out = []
    for p in sorted(DATA.glob("*/pilot.json")):
        cfg = json.loads(p.read_text(encoding="utf-8"))
        out.append({"id": cfg["id"], "title": cfg["title"], "summary": cfg["summary"], "ends": cfg["ends"],
                    "weeks": len(cfg["weeks"])})
    return out


def _text_source(path: Path, text: str) -> dict:
    raw = text.splitlines()
    meta = [l[1:].strip() for l in raw if l.startswith("#")]
    lines, author = {}, None
    for i, l in enumerate(raw, 1):
        if l.startswith("#") or not l.strip():
            continue
        if l.startswith("From: "):            # an email: every body line is the author's own words
            author = l[6:].strip()
            lines[i] = {"n": i, "text": l, "speaker": None, "said": l}
            continue
        m = SPEAKER.match(l)
        lines[i] = {"n": i, "text": l, "speaker": m.group(1) if m else author, "said": m.group(2) if m else l}
    kind = "call" if path.name.startswith("call_") else "email" if path.name.startswith("email_") else "note"
    date = re.search(r"(\d{4}-\d{2}-\d{2})", path.name)
    return {"id": path.name, "kind": kind, "title": meta[0] if meta else path.name, "meta": meta,
            "date": date.group(1) if date else None, "lines": lines}


def _csv_source(path: Path, text: str) -> dict:
    rows = list(csv.DictReader(io.StringIO(text, newline="")))
    for i, r in enumerate(rows, 2):          # line 1 is the header
        r["_line"] = i
    return {"id": path.name, "kind": "csv", "title": path.name, "rows": rows}


def load_sources(pid: str, include: tuple[str, ...] = ("sources",)) -> dict:
    """include: folders to read. 'sources' is the base export; 'late' or 'uploads' add evidence that arrived later."""
    out = {}
    cfg = json.loads((pilot_dir(pid) / "pilot.json").read_text(encoding="utf-8"))
    for folder in include:
        for p in sorted((pilot_dir(pid) / folder).glob("*")):
            if p.suffix not in (".txt", ".csv"):
                continue
            text = p.read_bytes().decode("utf-8")
            parse = _text_source if p.suffix == ".txt" else _csv_source
            parsed = parse(p, text)
            mapping = cfg.get("source_columns", {}).get(p.name)
            if mapping and parsed["kind"] == "csv":
                canonical = cfg["columns"][p.name.split("_w")[0]]
                for row in parsed["rows"]:
                    values = {canonical[k]: row.get(mapping[k]) for k in mapping if k != "file" and canonical.get(k)}
                    row.update(values)
            out[p.name] = {**parsed, "folder": folder, "text": text}
    return out


def raw_source(pid: str, folder: str, name: str) -> str:
    """The exact file contents, for fingerprints and the source drawer."""
    d = pilot_dir(pid) / folder
    p = (d / name).resolve()
    if p.parent != d.resolve():
        raise FileNotFoundError(name)
    return p.read_text(encoding="utf-8")
