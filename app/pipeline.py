"""One run of the agent for one pilot week: read, compute, extract, verify, judge, write notes. Nothing is sent."""
import hashlib
import json
import time

from . import metrics
from .extract import extract
from .ingest import load_pilot, load_sources
from .judge import build_flags, recommend, write_notes
from .llm import LLM
from .trace import Trace

VOCAB = {"person": "manager", "people": "managers", "site": "site", "sites": "sites", "action": "used it"}
DECISIONS = ["Move to a paid rollout", "Continue the pilot as planned", "Hold rollout until the data is complete", "Extend the pilot by two weeks", "Stop the pilot"]


def _display(c, r):
    s = r["status"]
    if c["kind"] == "median_below":
        if s == "no data":
            return "No data"
        return ("Met" if s == "met" else "Not met") + (f", {r['value']:g} {c.get('unit', '')}".rstrip() if r.get("value") is not None else "")
    if c["kind"] == "active_weekly":
        return {"met": f"Met, {r['confirmed']} of {r['total']}", "unclear": f"Unclear, {r['confirmed']}–{r['possible']}",
                "not met": f"Not met, {r['confirmed']} of {r['total']}"}[s]
    if c["kind"] == "pct_change_below":
        v = f"{r['value']:g}%".replace("-", "−") if r.get("value") is not None else ""
        return {"met": "Met", "on track": "On track", "not met": "Not met"}.get(s, s) + (f", {v}" if v else "")
    if c["kind"] == "approval":
        if s == "agreed":
            written = any(a["source"].startswith("email_") for a in r.get("agreed", []))
            return "Agreed in writing" if written else "Agreed in a call"
        return "No evidence yet" if s == "no evidence" else "Contact found; agreement unverified"
    if c["kind"] == "rate":
        return "No data this week" if r.get("value") is None else ("Met" if s == "met" else "Not met") + f", {r['value']:.15g}%"
    if c["kind"] == "unmeasured":
        return "No export measures this"
    return s


def vocab(pilot):
    return {**VOCAB, **pilot.get("vocab", {})}


def _why(pilot, results, proofs):
    people = vocab(pilot)["people"]
    by = {c["proof"]: [] for c in pilot["criteria"]}
    for c in pilot["criteria"]:
        by[c["proof"]].append((c, results[c["id"]]))
    out = {}
    for p, v in proofs.items():
        items = by.get(p, [])
        if p == "used" and items:
            r = items[0][1]
            out[p] = {"unclear": f"{r['confirmed']} confirmed active, up to {r['possible']} once the missing days are in.",
                      "on track": f"{r['confirmed']} of {r['total']} {people} confirmed active.",
                      "at risk": f"Only {r['confirmed']} of {r['total']} {people} active, with the data complete."}.get(v, "")
        elif p == "worked":
            parts = []
            for c, r in items:
                short = c.get("short", c["text"]).lower()
                if c["kind"] == "median_below" and r.get("value") is not None:
                    parts.append(f"{short} is {r['value']:g} {c.get('unit', '')}".rstrip() + (" (target met)" if r["status"] == "met" else " (target missed)"))
                if c["kind"] == "rate" and r.get("value") is not None:
                    parts.append(f"{short} is {r['value']:.15g}% against a target of {r['comparison']} {c['threshold']:g}%"
                                 + (" (target met)" if r["status"] == "met" else " (target missed)"))
                if c["kind"] == "unmeasured":
                    parts.append(f"{short} is not measured by any export")
                if c["kind"] == "pct_change_below" and r.get("value") is not None:
                    parts.append(f"{short} is " + f"{r['value']:g}%".replace("-", "−") + " against baseline" + (" (target met)" if r["status"] == "met" else " (target missed)" if r["status"] == "not met" else ""))
            out[p] = (lambda t: t[0].upper() + t[1:])(" and ".join(parts) + ".") if parts else ""
        elif p == "approved" and items:
            c, r = items[0]
            out[p] = (f"{c['person']} has not spoken in any call or email yet." if v == "missing"
                      else f"{c['person']} agreed: \u201c{r['agreed'][0]['text'].split(': ', 1)[-1]}\u201d" if r["status"] == "agreed"
                      else f"{c['person']} has spoken, but not agreed to terms.")
    return out


def _has_late(pid):
    from .ingest import pilot_dir
    d = pilot_dir(pid) / "late"
    return d.exists() and any(d.iterdir())


def timeline(pilot, all_sources, week_n):
    """The three checks for every week so far, from rules only, plus where the pilot ends. Future weeks stay empty."""
    weeks = []
    for w in pilot["weeks"]:
        if w["n"] > week_n:
            break
        src = {k: s for k, s in all_sources.items() if not s.get("date") or s["date"] <= w["end"]}
        weeks.append({"n": w["n"], "start": w["start"], "end": w["end"], "proofs": metrics.proofs(pilot, metrics.compute(pilot, src, w["n"]))})
    return {"weeks": weeks, "total": max(len(pilot["weeks"]), int(pilot.get("length_weeks", 6))), "ends": pilot["ends"]}


def run(pid, week_n, include=("sources",), use_cache=True):
    trace = Trace()
    pilot = load_pilot(pid)
    week = next(w for w in pilot["weeks"] if w["n"] == week_n)

    ms = lambda t: max(1, round((time.perf_counter() - t) * 1000))
    t = time.perf_counter()
    all_sources = load_sources(pid, include)
    sources = {k: s for k, s in all_sources.items() if not s.get("date") or s["date"] <= week["end"]}
    n_lines = sum(len(s.get("lines", {})) for s in sources.values())
    n_rows = sum(len(s.get("rows", [])) for s in sources.values())
    trace.event("read", f"Read {sum(1 for s in sources.values() if s['kind'] != 'csv')} calls and emails ({n_lines} numbered lines) "
                        f"and {sum(1 for s in sources.values() if s['kind'] == 'csv')} data files ({n_rows} rows)", provider="code", ms=ms(t))
    t = time.perf_counter()

    results = metrics.compute(pilot, sources, week_n)
    gaps = [f"{s} missing {len(v['missing'])} open day(s)" for c in results.values() for s, v in c.get("per_site", {}).items() if v["missing"]]
    trace.event("compute", "Computed every criterion in code, with a range where data is missing"
                + (f". Coverage gap: {'; '.join(gaps)}" if gaps else ". No coverage gaps"), provider="code", ms=ms(t), warn=bool(gaps))

    llm = LLM(trace, use_cache=use_cache)
    claims = extract(pilot, sources, llm, trace)
    t = time.perf_counter()
    flags = build_flags(pilot, results, claims, week_n)
    k = lambda n, w: f"{n} {w}" + ("" if n == 1 else "s")
    trace.event("judge", f"Compared claims with data: {k(sum(f['type'] == 'conflict' for f in flags), 'conflict')}, "
                         f"{k(sum(f['type'] == 'missing' for f in flags), 'missing proof')}, {sum(f['type'] == 'incomplete' for f in flags)} incomplete",
                provider="code", ms=ms(t))
    write_notes(flags, pilot, results, week, llm)
    proofs = metrics.proofs(pilot, results)
    trace.event("write", "Wrote this page's notes in pencil. Nothing sent.", provider="code")

    used = next((results[c["id"]] for c in pilot["criteria"] if c["kind"] == "active_weekly"), None)
    page = {
        "pilot": {**{k: pilot[k] for k in ("id", "title", "summary", "ends", "founder", "champion", "budget_owner", "locked", "partner", "startup")},
                  "industry": pilot.get("industry", ""), "card": pilot.get("card", {}), "vocab": vocab(pilot), "has_late": _has_late(pid), "sample": bool(pilot.get("sample")), "practice": bool(pilot.get("practice"))},
        "week": {**week, "of": len(pilot["weeks"])},
        "include": list(include),
        "criteria": [{"id": c["id"], "text": c["text"], "short": c.get("short", ""), "meta": c.get("meta", ""), "proof": c["proof"], "kind": c["kind"],
                      "status": results[c["id"]]["status"], "display": _display(c, results[c["id"]]), "amendments": c.get("amendments", [])}
                     for c in pilot["criteria"]],
        "results": results,
        "proofs": {p: {"status": v, "why": _why(pilot, results, proofs).get(p, "")} for p, v in proofs.items()},
        "flags": flags,
        "claims": claims,
        "usage_history": used["history"] if used else [],
        "usage_rows": used["rows"] if used else None,
        "recommendation": recommend(proofs, pilot["champion"], results.get(next((c["id"] for c in pilot["criteria"] if c["kind"] == "active_weekly"), ""), {})),
        "decisions": DECISIONS,
        "timeline": timeline(pilot, all_sources, week_n),
        "sources": [{"id": s["id"], "kind": s["kind"], "title": s["title"], "folder": s["folder"], "text": s["text"]} for s in sources.values()],
    }
    page["digest"] = hashlib.sha256(json.dumps({k: v for k, v in page.items()}, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()
    page["trace"] = {"events": trace.events, "summary": trace.summary()}
    return page
