"""PilotProof API. The agent writes in pencil; only a signed decision can be inked, and only inked pages can be sent."""
import csv
from contextlib import asynccontextmanager
import io
import math
from datetime import date, timedelta
import hashlib
import logging
import json
import re
from pathlib import Path

from fastapi import Body, FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import close, draft, intake, metrics, setup, store
from .ingest import list_pilots, load_pilot, load_sources, pilot_dir, raw_source
from .judge import recommend
from .pipeline import run
from .trace import Trace

WEB = Path(__file__).resolve().parent.parent / "web"
@asynccontextmanager
async def lifespan(app):
    seed_samples()                              # finished samples arrive with their weeks signed
    yield


app = FastAPI(title="PilotProof", lifespan=lifespan)


@app.exception_handler(store.AlreadySigned)
async def already_signed(request, error):
    return JSONResponse({"detail": "This entry is already signed."}, status_code=409)


def _week_or_404(pid, n):
    try:
        pilot = load_pilot(pid)
    except FileNotFoundError:
        raise HTTPException(404, "No such pilot")
    if not any(w["n"] == n for w in pilot["weeks"]):
        raise HTTPException(404, "No such week")
    return pilot


def _include(pid, n):
    return ("sources",) + tuple(e["folder"] for e in store.evidence(pid, n))


def sign_errors(page, rec):
    """Everything that must be true before a page can be inked. Checked here, on the server, not just in the browser."""
    errs = []
    flags = rec.get("flags") or {}
    for f in page["flags"]:
        d = flags.get(f["id"])
        if not d or d.get("act") not in {a["act"] for a in f["actions"]}:
            errs.append(f"Decide on “{f['title']}”")
        elif d["act"] == "override" and len((d.get("reason") or "").strip()) < 8:
            errs.append(f"Give a reason for overriding “{f['title']}”")
    if rec.get("decision") not in page["decisions"]:
        errs.append("Choose a decision")
    if len((rec.get("reason") or "").strip()) < 8:
        errs.append("Write the reason for your decision")
    if len((rec.get("name") or "").strip()) < 2:
        errs.append("Sign with your name")
    return errs


def week_open_errors(pid, n):
    """A real pilot's week is signed only once it is over, so evidence can't be signed before it exists.
    Samples and practice pilots (started from the sample notes) are exempt and say so on every screen."""
    pilot = load_pilot(pid)
    if pilot.get("sample") or pilot.get("practice"):
        return []
    ends = [w["end"] for w in pilot["weeks"] + (pilot.get("planned") or []) if w["n"] == n]
    if not ends:
        return ["No dates are recorded for this week."]
    end = max(ends)
    if date.today().isoformat() <= end:
        return [f"Week {n} ends on {date.fromisoformat(end).strftime('%A %d %B').replace(' 0', ' ')}. Sign it after that."]
    return []


def fingerprint(pid, payload, sources):
    """SHA-256 over the signed record, the exact text sent, and the exact contents of every source the page was built from."""
    h = hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode())
    for s in sorted(sources, key=lambda s: (s["folder"], s["id"])):
        h.update(f"\n--{s['folder']}/{s['id']}--\n".encode())
        h.update(s["text"].encode())
    return h.hexdigest()


def _clean_record(page, rec):
    flags = {}
    for f in page["flags"]:
        d = (rec.get("flags") or {}).get(f["id"]) or {}
        flags[f["id"]] = {"act": d.get("act"), "reason": (d.get("reason") or "").strip(), "mind": (d.get("mind") or "").strip()}
    return {"name": rec["name"].strip(), "decision": rec["decision"], "reason": rec["reason"].strip(), "flags": flags,
            "agent_recommended": page["recommendation"]["value"],
            "review_seconds": max(0, int(rec.get("review_seconds") or 0))}


def _continuation(pid, n, sig):
    ev = store.evidence(pid, n)
    if not ev:
        return None
    before = sig["page"]
    csig = store.signature(pid, n, "continuation")
    now = csig["page"] if csig else run(pid, n, include=_include(pid, n))
    b_crit = {c["id"]: c for c in before["criteria"]}
    changes = [{"id": c["id"], "kind": c["kind"], "text": c["text"], "before": b_crit[c["id"]]["display"], "now": c["display"]}
               for c in now["criteria"] if c["display"] != b_crit[c["id"]]["display"]]
    proofs = [{"proof": p, "before": before["proofs"][p]["status"], "now": v["status"], "why": v["why"]}
              for p, v in now["proofs"].items() if v["status"] != before["proofs"][p]["status"]]
    old_ids = {s["id"] for s in before["sources"]}
    added = [s for s in now["sources"] if s["id"] not in old_ids]
    still = [p for p, v in now["proofs"].items() if v["status"] != "on track"]
    owner = now["pilot"]["budget_owner"]["name"].split()[0]
    if "approved" in still:
        q = {"question": f"Does rollout still wait for {owner}?",
             "options": [f"Yes, rollout waits for {owner}'s approval", f"No, go ahead without {owner}'s sign-off"]}
    elif still:
        q = {"question": "Does the signed decision still stand?", "options": ["Yes, it stands", "No, I'm changing it"]}
    else:
        q = {"question": "All three proofs are on track. Does the signed decision still stand?",
             "options": ["Yes, it stands", "No, I'm moving to rollout"]}
    return {"added": added, "added_on": ev[-1]["added_at"], "changes": changes, "proofs": proofs, "recommendation": now["recommendation"],
            "page": now, **q, "signature": csig and {k: csig[k] for k in ("record", "fingerprint", "parent", "signed_at")}}


def seed_signed(pid):
    """A sample that arrives finished: sign each listed week as the sample's founder, once, through the normal record."""
    cfg = json.loads((pilot_dir(pid) / "pilot.json").read_text(encoding="utf-8"))
    pre = cfg.get("presigned") if cfg.get("sample") else None
    for w in (pre or {}).get("weeks", []):
        n = w["n"]
        if store.signature(pid, n, "page"):
            continue
        page = run(pid, n, include=_include(pid, n))
        flags = {f["id"]: {"act": next((a["act"] for a in f["actions"] if a["act"] != "override"), f["actions"][0]["act"]), "reason": w["reason"]}
                 for f in page["flags"]}
        proposed = {"flags": flags, "decision": w["decision"], "reason": w["reason"], "name": pre["name"]}
        errors = sign_errors(page, proposed)
        if errors:
            raise ValueError(errors)
        record = _clean_record(page, proposed)
        text = draft.build(page, record)
        store.add_signature(pid, n, "page", record, page, text,
                            fingerprint(pid, {"record": record, "draft": text, "digest": page["digest"]}, page["sources"]))


def seed_samples():
    for p in list_pilots():
        try:
            seed_signed(p["id"])
        except Exception:                       # a broken sample must not stop the app
            logging.getLogger(__name__).exception("Could not seed sample %s", p["id"])


CODE = {"on track": "o", "unclear": "u", "at risk": "r", "missing": "m"}
VERDICT_WORD = {"conflict": "Contradicted", "missed": "At risk", "incomplete": "Unproven", "missing": "No evidence", "unverified": "No evidence"}


def _initials(name):
    return "".join(w[0] for w in str(name).split()[:2]).upper() or "?"


def _source_date(src):
    m = re.search(r"(\d{4}-\d{2}-\d{2})", src or "")
    if not m:
        return ""
    d = date.fromisoformat(m.group(1))
    return f"{d.day} {d.strftime('%b')}"


def _shown(page, flag):
    """One plain sentence of what the data shows, built from the computed facts (never from model text)."""
    f = (flag or {}).get("facts") or {}
    if "confirmed_active" in f:
        n, tot, ppl, wk = f["confirmed_active"], f["total_people"], f["people"], f["week"]
        if f.get("possible_active", n) > n:
            return f"{n} of {tot} {ppl} confirmed in week {wk}, possibly {f['possible_active']}. Part of the data is missing."
        return f"{n} of {tot} {ppl} used it in week {wk}. The data is complete."
    if "value" in f and "target" in f:
        return f"{f['short']} was {f['value']:g}% in week {f['week']}. The target is {f['target']}."
    if flag:
        return f"{flag['title']}: {str(flag.get('status', '')).lower() or 'no evidence'}."
    used = next((page["results"][c["id"]] for c in page["criteria"] if c.get("kind") == "active_weekly"), None)
    if used and "confirmed" in used:
        return f"{used['confirmed']} of {used['total']} {page['pilot']['vocab'].get('people', 'people')} used it in week {page['week']['n']}. The target was {used['threshold']}."
    return "Every agreed check is on track and backed by a source."


def _row(pid):
    pilot = load_pilot(pid)
    founder = pilot.get("founder", "")
    base = {"planned": pilot.get("planned") or pilot["weeks"], "id": pid, "sample": bool(pilot.get("sample")), "practice": bool(pilot.get("practice")), "startup": pilot["startup"], "partner": pilot["partner"],
            "ind": pilot.get("card", {}).get("label", "").replace(" · ", ", ") or pilot.get("product", ""),
            "owner": founder, "ends": pilot["ends"], "status": pilot.get("status", "active")}
    if pilot.get("status") == "starting":       # locked, week 1 not over: nothing to check yet
        return {**base, "len": pilot["length"], "start": pilot["start"], "week": 0, "weeks": [], "verdict": "Starting",
                "state": "quiet", "wait": 0, "first_review": (date.fromisoformat(pilot["start"]) + timedelta(days=7)).isoformat()}
    n = pilot["weeks"][-1]["n"]
    page = run(pid, n)
    flags = page["flags"]
    order = {"conflict": 0, "missed": 1, "incomplete": 2}
    first = min(flags, key=lambda f: (not f.get("claim"), order.get(f["type"], 3))) if flags else None
    sig = store.signature(pid, n, "page")
    total = page["timeline"]["total"]
    csig = store.signature(pid, -total, "close")
    shut = csig and csig["record"]["decision"] != "Extend the pilot"
    ended = pilot.get("status") == "ended" or bool(shut) or (bool(pilot.get("sample")) and date.today().isoformat() > pilot["ends"] and n < total)
    decide = not ended and not csig and bool(sig) and (n >= total or date.today().isoformat() >= pilot["ends"])
    weeks = ["".join(CODE.get(w["proofs"].get(k), "m") for k in ("used", "worked", "approved")) for w in page["timeline"]["weeks"]]
    claim = first and first.get("claim")
    roles = {pilot["champion"]["name"]: pilot["champion"]["role"], pilot["budget_owner"]["name"]: pilot["budget_owner"]["role"]}
    speaker = claim and next((nm for nm in roles if claim["speaker"] and claim["speaker"] in nm), claim["speaker"])
    verdict = (pilot.get("outcome") or (shut and close.OUTCOME[csig["record"]["decision"]]) or "Ended") if ended else (VERDICT_WORD.get(first["type"], "Unproven") if first
                                                        else "Unproven" if any(v["status"] != "on track" for v in page["proofs"].values()) else "Confirmed")
    mean = None
    if decide:                                  # decision day: the whole-pilot verdict, same as its screen
        _, verdict, mean = close.summary(pid)["verdict"]
    state = "ended" if ended else "needs" if decide else "quiet" if sig else "needs" if flags else "ready"
    return {**base, "len": total, "week": n, "closable": n >= total, "weeks": weeks, "verdict": verdict, "state": state, "decide": decide, "mean": mean,
            "wait": 1 if decide else 0 if sig else len(flags), "signed": bool(sig),
            "said": claim and claim["quote"][:1].upper() + claim["quote"][1:].rstrip(".") + ".",
            "by": claim and ", ".join(x for x in (speaker, roles.get(speaker, ""), _source_date(claim["source"])) if x),
            "shown": _shown(page, first)}


@app.get("/api/pilots")
def pilots():
    """The pilots list. Verdicts come from the same run as the review (rules plus replayed model answers)."""
    out = []
    for p in list_pilots():
        try:
            out.append(_row(p["id"]))
        except Exception as e:                    # one broken pilot must not hide the others
            out.append({"id": p["id"], "startup": p["title"], "partner": "", "ind": "", "owner": "", "ends": p["ends"],
                        "len": p["weeks"], "week": 0, "weeks": [], "verdict": "Unproven", "state": "needs", "wait": 0,
                        "error": f"This pilot could not be read: {type(e).__name__}."})
    return out




@app.get("/api/pilots/{pid}/glance")
def glance(pid: str):
    """One claim set against the data, for the first page. Uses the same run as the review (replayed model answers)."""
    pilot = load_pilot(pid) if any(p["id"] == pid for p in list_pilots()) else None
    if not pilot or not pilot["weeks"]:
        raise HTTPException(404, "No such pilot, or no week to show yet")
    n = pilot["weeks"][-1]["n"]
    page = run(pid, n)
    used = next((c for c in pilot["criteria"] if c["kind"] == "active_weekly"), None)
    flag = next((f for f in page["flags"] if f.get("claim") and f["proof"] == "used"), None)
    claim = flag["claim"] if flag else next((c for c in page["claims"] if used and c["criterion"] == used["id"] and c["stance"] == "supports"), None)
    roles = {pilot["champion"]["name"]: pilot["champion"]["role"], pilot["budget_owner"]["name"]: pilot["budget_owner"]["role"]}
    speaker = claim and next((name for name in roles if claim["speaker"] and claim["speaker"] in name), claim["speaker"])
    res = page["results"].get(used["id"], {}) if used else {}
    return {"id": pid, "startup": pilot["startup"], "partner": pilot["partner"], "industry": pilot.get("industry", ""),
            "label": pilot.get("card", {}).get("label", ""), "people": page["pilot"]["vocab"]["people"],
            "verdict": VERDICT_WORD.get(flag["type"], "Unproven") if flag else "Confirmed",
            "claim": claim and {"quote": claim["quote"], "said": claim["said"], "speaker": speaker, "role": roles.get(speaker, ""),
                                "source": claim["source"], "line": claim["line"]},
            "usage": page["usage_history"], "threshold": res.get("threshold"), "status": res.get("status"),
            "recommendation": page["recommendation"]["text"], "week": n, "timeline": page["timeline"]}


@app.get("/api/pilots/{pid}/weeks/{n}")
def week(pid: str, n: int):
    _week_or_404(pid, n)
    sig = store.signature(pid, n, "page")
    if not sig:
        return {"state": "draft", "page": run(pid, n, include=_include(pid, n)), "signature": None, "sent": [], "continuation": None}
    return {"state": "signed", "page": sig["page"], "draft": sig["draft"], "sent": store.sends(pid, n),
            "signature": {k: sig[k] for k in ("record", "fingerprint", "signed_at")}, "continuation": _continuation(pid, n, sig)}


@app.get("/api/pilots/{pid}/sources/{folder}/{name}")
def source(pid: str, folder: str, name: str):
    if folder not in ("sources", "late", "uploads") and not re.fullmatch(r"uploads-[0-9]+", folder):
        raise HTTPException(404, "No such folder")
    try:
        text = raw_source(pid, folder, name)
    except (FileNotFoundError, OSError):
        raise HTTPException(404, "No such source")
    return {"id": name, "folder": folder, "kind": "csv" if name.endswith(".csv") else "text", "text": text}


@app.post("/api/pilots/{pid}/weeks/{n}/draft")
def preview(pid: str, n: int, rec: dict = Body(...)):
    """Live preview of the partner update while the founder decides. Built only from their own choices and words."""
    _week_or_404(pid, n)
    page = run(pid, n, include=_include(pid, n))
    return {"draft": draft.build(page, rec), "missing": sign_errors(page, rec) + week_open_errors(pid, n)}


@app.post("/api/pilots/{pid}/weeks/{n}/sign")
def sign(pid: str, n: int, rec: dict = Body(...)):
    _week_or_404(pid, n)
    if store.signature(pid, n, "page"):
        raise HTTPException(409, "This page is already signed. New evidence opens a continuation instead.")
    page = run(pid, n, include=_include(pid, n))
    errs = sign_errors(page, rec) + week_open_errors(pid, n)
    if errs:
        raise HTTPException(422, {"missing": errs})
    if rec.get("digest") != page["digest"]:
        raise HTTPException(409, "Reload the reviewed page before signing.")
    record = _clean_record(page, rec)
    text = draft.build(page, record)
    fp = fingerprint(pid, {"record": record, "draft": text, "digest": page["digest"]}, page["sources"])
    store.add_signature(pid, n, "page", record, page, text, fp)
    return week(pid, n)


@app.post("/api/pilots/{pid}/weeks/{n}/send")
def send(pid: str, n: int):
    _week_or_404(pid, n)
    sig = store.signature(pid, n, "page")
    if not sig:
        raise HTTPException(409, "Nothing can be sent before the founder signs the page.")
    store.add_send(pid, n, sig["fingerprint"])
    return {"status": "recorded", "fingerprint": sig["fingerprint"], "draft": sig["draft"],
            "note": "Recorded as sent. PilotProof does not email anyone: copy the text into your own email."}


@app.post("/api/pilots/{pid}/weeks/{n}/evidence")
def evidence(pid: str, n: int, body: dict = Body(...)):
    """Add evidence that arrived late. body: {"demo": true} for the sample file, or {"filename", "content"} for an upload."""
    _week_or_404(pid, n)
    if not store.signature(pid, n, "page") or store.signature(pid, n, "continuation"):
        raise HTTPException(409, "Add evidence after signing the page and before signing its continuation.")
    if body.get("demo"):
        folder = "late"
    else:
        name, content = str(body.get("filename", "")), str(body.get("content", ""))
        if not re.fullmatch(r"[\w\-.]{1,80}\.(csv|txt)", name) or not content.strip() or len(content) > 200_000:
            raise HTTPException(422, "Upload a .csv or .txt file under 200 KB with a plain file name.")
        if name.endswith(".csv"):
            reader = csv.DictReader(io.StringIO(content, newline=""))
            fields = set(reader.fieldnames or ())
            pilot = load_pilot(pid)
            u = metrics.usage_cfg(pilot)
            pct = next((c for c in pilot["criteria"] if c["kind"] == "pct_change_below"), {})
            usage = {u["site"], "date", u["user"], u["count"]}
            payroll = {pct.get("site_column", "site"), "week_start", pct.get("column", "overtime_hours")}
            count_col, pct_col = u["count"], pct.get("column", "overtime_hours")
            if not (usage <= fields or payroll <= fields):
                raise HTTPException(422, "CSV must contain the usage or payroll export columns.")
            try:
                for row in reader:
                    if usage <= fields:
                        date.fromisoformat(row["date"])
                        if row[count_col] and int(row[count_col]) < 0:
                            raise ValueError()
                        if row.get("build_minutes") and not math.isfinite(float(row["build_minutes"])):
                            raise ValueError()
                    if payroll <= fields:
                        date.fromisoformat(row["week_start"])
                        if row[pct_col] and not math.isfinite(float(row[pct_col])):
                            raise ValueError()
            except (KeyError, ValueError, TypeError, csv.Error):
                raise HTTPException(422, "Check dates and numeric values in the CSV.")
        folder = f"uploads-{n}"
        if any((pilot_dir(pid) / f / name).exists() for f in ("sources", "late", "uploads")):
            raise HTTPException(409, "This source name already exists. Choose a distinct filename.")
        up = pilot_dir(pid) / folder
        up.mkdir(exist_ok=True)
        try:
            with (up / name).open("x", encoding="utf-8", newline="") as file:
                file.write(content)
        except FileExistsError:
            raise HTTPException(409, "This source name already exists for this week.")
    store.add_evidence(pid, n, folder)
    return week(pid, n)


@app.post("/api/pilots/{pid}/weeks/{n}/continuation/sign")
def sign_continuation(pid: str, n: int, rec: dict = Body(...)):
    _week_or_404(pid, n)
    sig = store.signature(pid, n, "page")
    if not sig:
        raise HTTPException(409, "Sign the page first.")
    if store.signature(pid, n, "continuation"):
        raise HTTPException(409, "This continuation is already signed.")
    cont = _continuation(pid, n, sig)
    if not cont:
        raise HTTPException(409, "No new evidence since the page was signed.")
    errs = []
    if rec.get("answer") not in cont["options"]:
        errs.append("Answer the question")
    if len((rec.get("reason") or "").strip()) < 8:
        errs.append("Write a reason")
    if len((rec.get("name") or "").strip()) < 2:
        errs.append("Sign with your name")
    if errs:
        raise HTTPException(422, {"missing": errs})
    if rec.get("digest") != cont["page"]["digest"]:
        raise HTTPException(409, "Reload the continuation before signing.")
    record = {"question": cont["question"], "answer": rec["answer"], "reason": rec["reason"].strip(), "name": rec["name"].strip(),
              "changes": cont["changes"], "added": [s["id"] for s in cont["added"]]}
    fp = fingerprint(pid, {"record": record, "parent": sig["fingerprint"], "digest": cont["page"]["digest"]}, cont["page"]["sources"])
    store.add_signature(pid, n, "continuation", record, cont["page"], "", fp, parent=sig["fingerprint"])
    return week(pid, n)


def _close_or_404(pid):
    try:
        return close.summary(pid)
    except FileNotFoundError:
        raise HTTPException(404, "No such pilot")


@app.get("/api/pilots/{pid}/close")
def close_page(pid: str):
    """Decision day: every agreed result over all signed weeks, the final recommendation, and the signed close if any."""
    return _close_or_404(pid)


@app.post("/api/pilots/{pid}/close/draft")
def close_draft(pid: str, rec: dict = Body(...)):
    s = _close_or_404(pid)
    return {"draft": close.note(s, rec), "missing": close.errors(s, rec)}


@app.post("/api/pilots/{pid}/close")
def close_sign(pid: str, rec: dict = Body(...)):
    _close_or_404(pid)
    try:
        return close.close(pid, rec)
    except ValueError as e:
        raise HTTPException(422, {"missing": e.args[0]})


@app.post("/api/pilots/{pid}/close/send")
def close_send(pid: str):
    _close_or_404(pid)
    sig = store.latest(pid, "close")             # after an extension the latest close sits under the old length
    if not sig:
        raise HTTPException(409, "Nothing can be sent before the founder signs the decision.")
    store.add_send(pid, sig["week"], sig["fingerprint"])
    return {"status": "recorded", "note": "Recorded as sent. PilotProof does not email anyone: copy the text into your own email."}


@app.get("/api/pilots/{pid}/setup")
def pilot_setup(pid: str):
    """What was locked: people, dates, criteria and the exports' confirmed columns. Used by the weekly intake."""
    if not any(p["id"] == pid for p in list_pilots()):
        raise HTTPException(404, "No such pilot")
    return load_pilot(pid)


@app.post("/api/pilots/{pid}/weeks/{n}/intake")
def add_week(pid: str, n: int, body: dict = Body(...)):
    """Save a week's exports, calls and emails, then open the week. The review runs when it is opened."""
    if not any(p["id"] == pid for p in list_pilots()):
        raise HTTPException(404, "No such pilot")
    try:
        return intake.add_week(pid, n, body)
    except PermissionError as e:
        raise HTTPException(409, str(e))
    except ValueError as e:
        raise HTTPException(422, str(e))


@app.post("/api/setup/criteria")
def draft_criteria(body: dict = Body(...)):
    """The agent drafts success criteria from kickoff notes. Each one quotes a line; unsaid numbers are marked as suggestions."""
    notes = str(body.get("notes") or "")
    if not notes.strip():
        raise HTTPException(422, "Paste the kickoff notes first")
    if len(notes) > 40_000:
        raise HTTPException(422, "The notes are too long. Paste one call at a time (up to 40,000 characters).")
    t = Trace()
    try:
        out = setup.draft_criteria(notes, body.get("pilot") or {}, t)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    return {**out, "trace": t.events, "summary": t.summary()}


@app.post("/api/pilots")
def create_pilot(body: dict = Body(...)):
    """Lock a new pilot: criteria, people, dates and the exports' column mapping. Nothing is sent to the customer."""
    try:
        return setup.create(body)
    except ValueError as e:
        raise HTTPException(422, str(e))


@app.post("/api/pilots/{pid}/reset")
def reset(pid: str):
    """Samples only: clear signatures, sends and late evidence so the story can be replayed. Real signed records are never erased."""
    _week_or_404(pid, 1)
    if not load_pilot(pid).get("sample"):
        raise HTTPException(403, "Only sample pilots can be reset. Signed records of real pilots are kept.")
    store.reset(pid)
    seed_signed(pid)
    for folder in pilot_dir(pid).iterdir():
        if folder.name == "uploads" or re.fullmatch(r"uploads-[0-9]+", folder.name):
            for file in folder.iterdir():
                if file.is_file():
                    file.unlink()
    return {"ok": True}


@app.middleware("http")
async def revalidate_pages(request, call_next):
    """Browsers must re-check the app's own files, so a redeploy is never hidden behind a stale cache."""
    response = await call_next(request)
    if not request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-cache"
    return response


@app.get("/")
def index():
    return FileResponse(WEB / "v2.html")


app.mount("/", StaticFiles(directory=WEB), name="web")
