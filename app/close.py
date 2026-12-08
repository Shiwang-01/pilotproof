"""Decision day: every agreed result across all signed weeks, a rules-based final recommendation, and the founder's
signed go/no-go. Closing ends the pilot (rollout or stop) or extends it by whole weeks. Numbers come from the
signed weekly pages, never from model text; the closing note is built only from those numbers and the founder's words."""
import hashlib
import json
import re
from datetime import date, timedelta

from . import store
from .ingest import load_pilot, pilot_dir

CHOICES = ["Move to a paid rollout", "Extend the pilot", "Stop the pilot"]
OUTCOME = {"Move to a paid rollout": "Rolled out", "Stop the pilot": "Stopped", "Extend the pilot": "Extended"}
AREA = {"used": "Used", "worked": "Worked", "approved": "Buyer"}


def _cell(c, r):
    """One week of one criterion: square colour (same key as everywhere else) and the number under it."""
    k, s = c["kind"], r["status"]
    if k == "unmeasured":
        return "none", ""
    if k == "approval":
        return {"agreed": "good", "no evidence": "none"}.get(s, "warn"), ""
    if k == "active_weekly":
        v = str(r["confirmed"]) if s != "unclear" else f"{r['confirmed']}–{r['possible']}"
        return {"met": "good", "not met": "bad"}.get(s, "warn"), v
    v = r.get("value")
    unit = "%" if k in ("rate", "pct_change_below") else ""
    return {"met": "good", "on track": "good", "not met": "bad"}.get(s, "warn"), "" if v is None else f"{v:.15g}{unit}"


def _word(c, r):
    if c["kind"] == "unmeasured":
        return "warn", "Not measured"
    if c["kind"] == "approval":
        written = any(a["source"].startswith("email_") for a in r.get("agreed", []))
        return {"agreed": ("good", "Agreed in writing" if written else "Agreed in a call"), "no evidence": ("bad", "No agreement")}.get(r["status"], ("warn", "Not agreed yet"))
    return {"met": ("good", "Met"), "on track": ("good", "On track"), "not met": ("bad", "Not met"), "unclear": ("warn", "Unclear")}.get(r["status"], ("warn", "No data"))


def _short(c):
    return c.get("short") or AREA[c["proof"]]


def _line(c, rows, people):
    """One plain sentence on how a criterion did over the whole pilot, from the weekly results."""
    n, last = len(rows), rows[-1]
    met = [i + 1 for i, r in enumerate(rows) if r["status"] in ("met", "on track", "agreed")]
    if c["kind"] == "unmeasured":
        return "No export measures this, so it was never checked."
    if c["kind"] == "approval":
        if last["status"] == "agreed":
            wk = next(i + 1 for i, r in enumerate(rows) if r["status"] == "agreed")
            return f"{c['person']} agreed in week {wk}."
        return f"{c['person']} spoke, but never agreed to terms." if last["status"] == "unverified" else f"{c['person']} never agreed in a call or email."
    if c["kind"] == "active_weekly":
        unclear = [str(i + 1) for i, r in enumerate(rows) if r["status"] == "unclear"]
        s = f"{last['confirmed']} of {last['total']} {people} in week {n}. Met in {len(met)} of {n} weeks."
        return s + (f" Week {', '.join(unclear)} {'is' if len(unclear) == 1 else 'are'} unclear because data was missing." if unclear else "")
    vals = [r.get("value") for r in rows]
    if last.get("value") is None:
        return f"No data in week {n}."
    unit = "%" if c["kind"] in ("rate", "pct_change_below") else f" {c.get('unit', '')}".rstrip()
    s = f"{last['value']:.15g}{unit} in week {n}"
    if vals[0] is not None and n > 1:
        s += f", from {vals[0]:.15g}{unit} in week 1"
    run = 0
    for r in reversed(rows):
        if r["status"] not in ("met", "on track"):
            break
        run += 1
    if 1 < run < n:
        s += f". Met for the last {run} weeks"
    elif run == n and n > 1:
        s += ". Met every week"
    elif met:
        s += f". Met in {len(met)} of {n} weeks"
    return s + "."


def _quote(c, page):
    """The words that matter for this criterion: the buyer's agreement, or the latest claim the data couldn't check."""
    r = page["results"][c["id"]]
    if c["kind"] == "approval" and r.get("agreed"):
        a = r["agreed"][0]
        return {"who": first(c["person"]), "source": a["source"], "line": a["line"], "quote": a["text"].split(": ", 1)[-1]}
    hit = next((f for f in page.get("flags", []) if f.get("criterion") == c["id"] and f["type"] == "conflict" and f.get("claim")), None)
    if hit:
        x = hit["claim"]
        return {"who": first(x.get("speaker") or ""), "source": x["source"], "line": x["line"], "quote": x["quote"], "contradicted": True}
    if c["kind"] in ("unmeasured", "approval") or r["status"] in ("unclear", "no data"):
        cl = [x for x in page.get("claims", []) if x["criterion"] == c["id"] and x["stance"] == "supports"]
        if cl:
            x = cl[-1]
            return {"who": first(x.get("speaker") or ""), "source": x["source"], "line": x["line"], "quote": x["quote"]}
    return None


def first(name):
    return (name or "").split(" ")[0]


def _when(source):
    m = re.search(r"(call|email)_(\d{4}-\d{2}-\d{2})", source or "")
    if not m:
        return source
    d = date.fromisoformat(m.group(2))
    return f"{m.group(1)}, {d.day} {d.strftime('%b')}"


def _recommend(pilot, crit):
    """Final call from rules: roll out only when usage, results and the buyer's written agreement all hold at the end.
    Stop only when usage and every result missed for at least the last two weeks; a late slip means extend."""
    measured = [x for x in crit if x["kind"] not in ("approval", "unmeasured")]
    missed = [x for x in measured if x["status"] == "not met"]
    unclear = [x for x in measured if x["status"] not in ("met", "on track", "not met")]
    unmeasured = [x for x in crit if x["kind"] == "unmeasured"]
    buyer = next((x for x in crit if x["kind"] == "approval"), None)
    has_both = {"used", "worked"} <= {x["proof"] for x in measured}
    agreed = buyer and buyer["status"] == "agreed" and buyer.get("written", False)
    owner = first(pilot["budget_owner"]["name"])
    said = next((x["claim"] for x in crit if x["claim"] and x["claim"].get("contradicted")), None)
    weak_said = said and f"{said['who']} said “{said['quote']}” The export for that week disagrees."
    lasting = [x for x in missed if x["miss_run"] >= 2]
    if has_both and missed and len(lasting) == len(measured) and any(x["proof"] == "used" for x in lasting):
        return {"value": "Stop the pilot", "text": "Stop the pilot: usage and every measured result missed their targets for at least the last two weeks.",
                "weak": weak_said or "The data can't show why people stopped. Ask before you close it for good."}
    if missed or unclear:
        parts = [f"{x['short'].lower()} missed its target " + (f"in the last {x['miss_run']} weeks" if x["miss_run"] > 1 else f"in week {x['weeks']}") for x in missed]
        parts += [f"{x['short'].lower()} is not proven in week {x['weeks']}" for x in unclear]
        text = "Don't roll out yet: " + "; ".join(parts) + "."
        drop = min(x["weeks"] - x["miss_run"] + 1 for x in missed) if missed else None
        if buyer and buyer["agreed_week"] and drop and buyer["agreed_week"] <= drop:
            text += f" {owner} agreed in week {buyer['agreed_week']}, " + ("before the numbers dropped." if buyer["agreed_week"] < drop else "the same week the numbers started to drop.")
        return {"value": "Extend the pilot", "text": text,
                "weak": weak_said or "Extending only helps if something changes. Agree with the champion what will be different."}
    if not has_both:
        return {"value": "Extend the pilot", "text": "Usage and results need measured evidence for every target.",
                "weak": weak_said or "Check which agreed target still needs an export."}
    if not agreed:
        return {"value": "Extend the pilot", "text": f"Extend the pilot: the results held, but {owner} has not agreed in writing.",
                "weak": weak_said or f"An extension without a date for {owner}'s sign-off tends to drift. Ask for one."}
    text = "Move to a paid rollout: " + ("usage and results held in the last week" if measured else "the agreed results held") + (f", and {owner} agreed in writing." if buyer else ".")
    weak = (f"No export measured {', '.join(_short(x).lower() for x in unmeasured)}. Put a measure for it in the rollout contract."
            if unmeasured else "Every agreed result is proven. The weakest point is whatever the contract adds that the pilot never tested.")
    return {"value": "Move to a paid rollout", "text": text, "weak": weak_said or weak}


def summary(pid):
    pilot = load_pilot(pid)
    total = max(len(pilot.get("planned") or []), len(pilot["weeks"]), int(pilot.get("length_weeks", 6)))
    sigs = {w["n"]: store.signature(pid, w["n"], "page") for w in pilot["weeks"]}
    signed = [n for n, s in sigs.items() if s]
    pages = [sigs[n]["page"] for n in sorted(signed)]
    people = (pilot.get("vocab") or {}).get("people", "people")
    crit = []
    for c in pilot["criteria"]:
        rows = [p["results"][c["id"]] for p in pages if c["id"] in p["results"]]
        if not rows:
            continue
        tone, word = _word(c, rows[-1])
        claims = [_quote(c, page) for page in reversed(pages) if c["id"] in page["results"]]
        q = next((claim for claim in claims if claim and claim.get("contradicted")), claims[0])
        miss = 0
        for r in reversed(rows):
            if r["status"] != "not met":
                break
            miss += 1
        agreed = next((i + 1 for i, r in enumerate(rows) if r["status"] == "agreed"), None)
        written = any(a["source"].startswith("email_") for a in rows[-1].get("agreed", []))
        crit.append({"written": written, "miss_run": miss, "agreed_week": agreed, "weeks": len(rows), "id": c["id"], "proof": c["proof"], "area": AREA[c["proof"]], "kind": c["kind"], "short": _short(c), "text": c["text"],
                     "cells": [_cell(c, r) for r in rows], "status": rows[-1]["status"], "tone": tone, "word": word,
                     "line": _line(c, rows, people), "claim": q and {**q, "where": _when(q["source"])}})
    proven = [x for x in crit if x["tone"] == "good"]
    if not crit:
        verdict = ["gray", "No evidence", "No week is signed yet."]
    elif len(proven) == len(crit):
        verdict = ["good", "Confirmed", f"All {len(crit)} agreed results are proven."]
    else:
        said = next((x for x in crit if x["claim"] and x["claim"].get("contradicted")), None)
        word = "Contradicted" if said else "At risk" if any(x["status"] == "not met" for x in crit) else "Unproven"
        nope = ", ".join(x["short"].lower() for x in crit if x["tone"] != "good")
        head = f"{len(proven)} of the {len(crit)} agreed results {'is' if len(proven) == 1 else 'are'} proven."
        tail = f" The data contradicts what {said['claim']['who']} said about {said['short'].lower()}." if said else f" Not proven: {nope}."
        verdict = ["warn" if word == "Unproven" else "bad", word, head + tail]
    weekly = [{"n": n, "decision": sigs[n]["record"]["decision"], "reason": sigs[n]["record"]["reason"],
               "overrides": sum(1 for f in sigs[n]["record"].get("flags", {}).values() if f.get("act") == "override")} for n in sorted(signed)]
    unsigned = [n for n in sigs if not sigs[n]]
    today = date.today().isoformat()
    blocker = None
    if not signed:
        blocker = "Sign a week before decision day."
    if unsigned:
        blocker = f"Sign week {unsigned[0]} first."
    elif len(pilot["weeks"]) < total and today < pilot["ends"]:
        blocker = f"Decision day opens after week {total}, or on {date.fromisoformat(pilot['ends']).strftime('%A %d %B').replace(' 0', ' ')}."
    sig = store.signature(pid, -total, "close")
    ext = None if sig else store.latest(pid, "close")       # an earlier close that extended the pilot
    if not blocker and ext and signed and max(signed) <= max(ext["page"].get("signed") or [0]):
        blocker = "Sign a new week after the extension before closing again."
    planned = pilot.get("planned") or pilot["weeks"]
    return {"pilot": {k: pilot.get(k) for k in ("id", "startup", "partner", "product", "champion", "budget_owner", "locked", "ends", "founder", "sample", "practice", "status", "outcome")}
                     | {"what": pilot.get("card", {}).get("label", "").replace(" · ", ", ") or pilot.get("product", ""),
                        "start": planned[0]["start"], "end": pilot["weeks"][-1]["end"] if pilot["weeks"] else planned[0]["end"]},
            "total": total, "reached": len(pilot["weeks"]), "signed": signed, "criteria": crit, "verdict": verdict, "weekly": weekly,
            "recommendation": _recommend(pilot, crit) if crit else None, "choices": CHOICES, "blocker": blocker,
            "planned": planned, "extend_from": extension_start(planned[-1]["end"], date.today()).isoformat(),
            "closed": sig and {"record": sig["record"], "draft": sig["draft"], "signed_at": sig["signed_at"], "fingerprint": sig["fingerprint"],
                               "sent": bool(store.sends(pid, -total))},
            "extended": ext and {"weeks": ext["record"]["extend"], "reason": ext["record"]["reason"], "by": ext["record"]["name"], "signed_at": ext["signed_at"]}}


def errors(s, rec):
    errs = []
    if s["blocker"]:
        errs.append(s["blocker"])
    if rec.get("decision") not in CHOICES:
        errs.append("Choose the outcome")
    if rec.get("decision") == "Extend the pilot" and (type(rec.get("extend")) is not int or rec["extend"] not in (2, 3, 4)):
        errs.append("Choose how many weeks to extend by")
    if len((rec.get("reason") or "").strip()) < 8:
        errs.append("Write your reason")
    if len((rec.get("name") or "").strip().split()) < 2:
        errs.append("Sign with your full name")
    return errs


def outcome(rec):
    return f"Extend the pilot by {rec['extend']} weeks" if rec.get("decision") == "Extend the pilot" else rec.get("decision")


def note(s, rec):
    """The closing note: the results as computed, then the founder's own decision and words. Nothing else."""
    p = s["pilot"]
    champ, owner = first(p["champion"]["name"]), first(p["budget_owner"]["name"])
    d = lambda iso: f"{date.fromisoformat(iso).day} {date.fromisoformat(iso).strftime('%B')}"
    lines = [f"Hi {champ} and {owner},", "",
             f"The {p['startup']} pilot at {p['partner']} ran {s['reached']} weeks, to {d(p['end'])}. Here is how it did against what we agreed on {d(p['locked']['date'])}:", ""]
    lines += [f"- {x['short']}: {x['word'].lower()}. {x['line']}" for x in s["criteria"]]
    lines += ["", f"My decision: {outcome(rec) or '[choose one]'}.", (rec.get("reason") or "").strip() or "[your reason]", "",
              (rec.get("name") or "").strip() or "[your name]"]
    return "\n".join(lines)


def extension_start(last_end, today):
    """The first extra week starts the day after the last planned week, on the same weekday as every other week.
    If the pilot was extended late, weeks that are already over are skipped, in whole weeks: the first extra
    week is the one running today. So an extension never creates weeks, or a decision day, that are already over."""
    st = date.fromisoformat(last_end) + timedelta(days=1)
    if st + timedelta(days=6) < today:
        st += timedelta(days=7 * ((today - st).days // 7))
    return st


def close(pid, rec):
    s = summary(pid)
    if s["closed"]:
        raise store.AlreadySigned()
    errs = errors(s, rec)
    if errs:
        raise ValueError(errs)
    record = {"decision": rec["decision"], "extend": rec.get("extend") if rec["decision"] == "Extend the pilot" else None,
              "reason": rec["reason"].strip(), "name": rec["name"].strip(), "agent_recommended": s["recommendation"]["value"]}
    text = note(s, record)
    fp = hashlib.sha256(json.dumps({"record": record, "note": text, "summary": s}, sort_keys=True, ensure_ascii=False, default=str).encode()).hexdigest()
    store.add_signature(pid, -s["total"], "close", record, s, text, fp)

    if s["pilot"]["sample"]:                   # samples keep their files; the signed close lives in the store until reset
        return {"record": record, "draft": text, "fingerprint": fp, "outcome": outcome(record), "summary": summary(pid)}
    path = pilot_dir(pid) / "pilot.json"
    cfg = json.loads(path.read_text(encoding="utf-8"))
    today = date.today().isoformat()
    if record["extend"]:
        planned = cfg.setdefault("planned", [])
        first = extension_start(planned[-1]["end"] if planned else cfg["weeks"][-1]["end"], date.today())
        for i in range(record["extend"]):
            st = first + timedelta(days=7 * i)
            planned.append({"n": len(planned) + 1, "start": st.isoformat(), "end": (st + timedelta(days=6)).isoformat()})
        cfg["length"] = len(planned)
        cfg["ends"] = (date.fromisoformat(planned[-1]["end"]) + timedelta(days=5)).isoformat()
        cfg.setdefault("extensions", []).append({"date": today, "weeks": record["extend"], "by": record["name"], "from": first.isoformat()})
        cfg["status"] = "active"
    else:
        cfg.update(status="ended", outcome=OUTCOME[record["decision"]], closed=today)
    path.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    return {"record": record, "draft": text, "fingerprint": fp, "outcome": outcome(record), "summary": summary(pid)}
