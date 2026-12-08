"""Every number on the page is computed here, in code. The model never produces numbers.

Missing data is never treated as zero: when a site's export has gaps, a criterion gets a range
(confirmed .. possible) and the status becomes 'unclear' if the range straddles the threshold."""
from datetime import date, timedelta
from statistics import median
import re


def _days(week):
    d, end = date.fromisoformat(week["start"]), date.fromisoformat(week["end"])
    while d <= end:
        yield d.isoformat()
        d += timedelta(days=1)


USAGE = {"file": "usage.csv", "user": "manager", "count": "schedules_built", "site": "site"}


def usage_cfg(pilot):
    """Which columns of the usage export mean 'who', 'how many actions' and 'where'. Set per pilot, so any industry fits."""
    return {**USAGE, **pilot.get("usage", {})}


ALL = "_all"     # pilots without a site column: everyone is one group


def usage_rows(sources, pilot=None):
    """All usage rows, base export plus any later files, keyed by (date, user) so a late file fills gaps.
    Rows are normalised to the keys site / manager / schedules_built internally, whatever the export calls them."""
    u = usage_cfg(pilot or {})
    rows = {}
    for s in sources.values():
        if s["kind"] == "csv" and s["rows"] and u["count"] in s["rows"][0] and u["user"] in s["rows"][0] and (u.get("date") or "date") in s["rows"][0]:
            for r in s["rows"]:
                day = r.get(u.get("date") or "date")
                if not r.get(u["user"]) or not day or day == (u.get("date") or "date"):
                    continue
                n = {**r, "site": r.get(u["site"], r.get("site")) if u["site"] else ALL, "manager": r[u["user"]],
                     "schedules_built": r[u["count"]], "date": r.get(u.get("date") or "date", r.get("date")), "_source": s["id"]}
                rows[(n["date"], n["manager"])] = n
    return list(rows.values())


def coverage(pilot, rows, week):
    closed = {(c["site"], c["date"]) for c in pilot.get("closures", [])}
    seen = {(r["site"], r["date"], r["manager"]) for r in rows if r.get("schedules_built") not in ("", None)}
    out = {}
    for site, managers in pilot["sites"].items():
        open_days = [d for d in _days(week) if (site, d) not in closed]
        unobserved = [m for m in managers if any((site, d, m) not in seen for d in open_days)]
        missing = [d for d in open_days if any((site, d, m) not in seen for m in managers)]
        out[site] = {"managers": managers, "unobserved": unobserved, "open_days": len(open_days), "covered": len(open_days) - len(missing),
                     "missing": missing, "closed": [d for d in _days(week) if (site, d) in closed]}
    return out


def active_weekly(c, pilot, rows, week):
    days = set(_days(week))
    closed = {(c["site"], c["date"]) for c in pilot.get("closures", [])}
    wk = [r for r in rows if r["date"] in days and r["manager"] in pilot["sites"].get(r["site"], [])
          and (r["site"], r["date"]) not in closed]
    active = sorted({r["manager"] for r in wk if int(r["schedules_built"] or 0) > 0})
    cov = coverage(pilot, rows, week)
    total = sum(len(m) for m in pilot["sites"].values())
    unknown = [m for s, v in cov.items() if v["missing"] for m in v["unobserved"] if m not in active]
    unseen = max(0, pilot.get("n", total) - total) if ALL in pilot["sites"] else 0
    total += unseen
    confirmed, possible = len(active), len(active) + len(unknown) + unseen
    if confirmed >= c["threshold"]:
        status = "met"
    elif possible < c["threshold"]:
        status = "not met"
    else:
        status = "unclear"
    per_site = {s: {"active": sum(1 for m in v["managers"] if m in active), "of": len(v["managers"]),
                    "covered": v["covered"], "open_days": v["open_days"], "missing": v["missing"], "closed": v["closed"]}
                for s, v in cov.items()}
    base = usage_cfg(pilot)["file"]
    lines = sorted(r["_line"] for r in wk if r.get("_source") == base)
    return {"status": status, "confirmed": confirmed, "possible": possible, "total": total, "threshold": c["threshold"],
            "active": active, "unknown": unknown, "per_site": per_site,
            "rows": {"source": base, "from": lines[0], "to": lines[-1]} if lines else None,
            "complete": not unknown and not unseen}


def median_below(c, pilot, rows, week):
    days = set(_days(week))
    vals = [float(r[c["column"]]) for r in rows if r["date"] in days and r.get(c["column"])]
    if not vals:
        return {"status": "no data", "value": None, "threshold": c["threshold"]}
    v = median(vals)
    return {"status": "met" if v < c["threshold"] else "not met", "value": round(v, 1), "n": len(vals), "threshold": c["threshold"]}


def pct_change_below(c, pilot, sources, week, prev_week):
    rows = [r for s in sources.values() if s["kind"] == "csv" and s["rows"] and c["column"] in s["rows"][0] for r in s["rows"]]
    def total(w):
        if not w:
            return None
        site = c.get("site_column", "site")
        values = {r[site]: r[c["column"]] for r in rows if r["week_start"] == w["start"]}
        if any(values.get(site) in (None, "") for site in pilot["sites"]):
            return None
        return sum(float(values[site]) for site in pilot["sites"])
    cur, prev = total(week), total(prev_week)
    if cur is None:
        return {"status": "no data", "value": None, "threshold": c["threshold"]}
    pct = round((cur - c["baseline"]) / c["baseline"] * 100, 1)
    prev_pct = round((prev - c["baseline"]) / c["baseline"] * 100, 1) if prev is not None else None
    if pct <= c["threshold"]:
        status = "met"
    elif pct < 0 and (prev_pct is None or pct < prev_pct):
        status = "on track"
    else:
        status = "not met"
    return {"status": status, "value": pct, "previous": prev_pct, "hours": round(cur, 1), "baseline": c["baseline"], "threshold": c["threshold"]}


def rate(c, pilot, sources, week, prev_week):
    """A result rate from the results export: top ÷ bottom (or top alone), in %, for the rows of that week."""
    cols = c["columns"]
    top, bottom, when = cols.get("top"), cols.get("bottom") or None, cols.get("when")

    def value(w):
        if not w:
            return None
        days = set(_days(w))
        weekly = sources.get(f"results_w{w.get('n')}.csv")
        candidates = [weekly] if weekly else sources.values()
        mine = [r for s in candidates if s["kind"] == "csv" for r in s["rows"]
                if r.get(when) in days and top in r and (not bottom or bottom in r)]
        try:
            t = sum(float(r[top]) for r in mine)
            b = sum(float(r[bottom]) for r in mine) if bottom else len(mine)
        except (TypeError, ValueError):
            return None
        if not mine or not b:
            return None
        return t * (100 if bottom else 1) / b, len(mine)
    def shown(v):
        if v is None:
            return None
        for digits in range(1, 16):
            rounded = round(v, digits)
            if (rounded > c["threshold"]) == (v > c["threshold"]) and (rounded < c["threshold"]) == (v < c["threshold"]):
                return rounded
        return v

    cur, prev = value(week), value(prev_week)
    prev = shown(prev[0]) if prev else None
    if cur is None:
        return {"status": "no data", "value": None, "previous": prev, "threshold": c["threshold"]}
    cur, count = cur
    strict = re.search(r"\b(under|below|less than|over|above|more than)\b", c.get("text", ""), re.I)
    if c["direction"] == "below":
        hit = cur < c["threshold"] if strict else cur <= c["threshold"]
    else:
        hit = cur > c["threshold"] if strict else cur >= c["threshold"]
    return {"status": "met" if hit else "not met", "value": shown(cur), "previous": prev, "threshold": c["threshold"],
            "direction": c["direction"], "comparison": (("under" if strict else "at most") if c["direction"] == "below" else ("over" if strict else "at least")), "rows": count}


AGREE = ("i approve", "approved", "we agree", "agreed", "sign off", "signed off", "go ahead with", "budget is confirmed", "you have the budget")
NOT_YET = ("not yet", "before i can", "can't commit", "cannot commit", "not ready", "need to see", "would want to see", "until")


def approval(c, pilot, sources):
    """Agreement counts only when the budget owner's own words, in a dated call or email, agree to terms.
    Being mentioned, or speaking without agreeing, is not agreement."""
    person, first = c["person"], c["person"].split()[0]
    words = tuple(c.get("agree_words", AGREE))
    spoke, mentions, agreed = [], [], []
    for s in sources.values():
        author = any(ln["text"].startswith(f"From: {person}") for ln in s.get("lines", {}).values())
        for ln in s.get("lines", {}).values():
            if ln["speaker"] == person or (author and not ln["speaker"]):
                item = {"source": s["id"], "line": ln["n"], "text": ln["text"]}
                if ln["text"].startswith("From:"):
                    continue
                spoke.append(item)
                t = ln["text"].lower()
                if (any(re.search(r"\b" + re.escape(w) + r"\b", t) for w in words)
                            and not any(w in t for w in NOT_YET)
                            and not re.search(r"\b(not|never|no longer|cannot|can[’']t)\b", t)):
                    agreed.append(item)
            elif first in ln["text"]:
                mentions.append({"source": s["id"], "line": ln["n"], "text": ln["text"]})
    status = "agreed" if agreed else "unverified" if spoke else "no evidence"
    return {"status": status, "spoke": spoke, "agreed": agreed, "mentions": mentions, "person": person}


def compute(pilot, sources, week_n):
    weeks = {w["n"]: w for w in pilot["weeks"]}
    week, prev = weeks[week_n], weeks.get(week_n - 1)
    rows = usage_rows(sources, pilot)
    if pilot.get("sites") is None:          # founder-created pilot: everyone seen in the usage export, as one group
        pilot = {**pilot, "sites": {ALL: sorted({r["manager"] for r in rows})}}
    out = {}
    for c in pilot["criteria"]:
        if c["kind"] == "active_weekly":
            r = active_weekly(c, pilot, rows, week)
            r["history"] = [{"week": w["n"], "start": w["start"], "end": w["end"], **{k: v for k, v in active_weekly(c, pilot, rows, w).items() if k in ("confirmed", "possible", "total", "complete")}}
                            for w in pilot["weeks"] if w["n"] <= week_n]
            if ALL in r["per_site"]:            # one group: name it after the customer, not an internal key
                r["per_site"] = {pilot["partner"]: r["per_site"][ALL]}
        elif c["kind"] == "median_below":
            r = median_below(c, pilot, rows, week)
        elif c["kind"] == "pct_change_below":
            r = pct_change_below(c, pilot, sources, week, prev)
        elif c["kind"] == "rate":
            r = rate(c, pilot, sources, week, prev)
        elif c["kind"] == "unmeasured":
            r = {"status": "no data", "value": None, "threshold": c.get("threshold"), "reason": "No export measures this"}
        elif c["kind"] == "approval":
            r = approval(c, pilot, sources)
        else:
            r = {"status": "unknown kind"}
        out[c["id"]] = r
    return out


PROOF_ORDER = ("used", "worked", "approved")


def proofs(pilot, results):
    """Roll criteria up into the three proofs. One weak criterion is enough to hold a proof back."""
    rank = {"met": 3, "agreed": 3, "on track": 2, "unclear": 1, "not met": 0, "no evidence": 0, "no data": 1, "unverified": 1}
    out = {}
    for p in PROOF_ORDER:
        sts = [results[c["id"]]["status"] for c in pilot["criteria"] if c["proof"] == p]
        worst = min(sts, key=lambda s: rank.get(s, 0)) if sts else "no data"
        out[p] = {"met": "on track", "agreed": "on track", "on track": "on track", "unclear": "unclear",
                  "not met": "at risk", "no evidence": "missing", "no data": "unclear"}.get(worst, "unclear")
    return out
