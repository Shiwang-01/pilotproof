"""Turn computed results and verified claims into flags for the founder.

Structure is decided by rules (which flags exist, confidence, the recommendation), so it is repeatable.
The model only writes the pencil notes, and every number it writes must exist in the computed facts."""
import json
import re

NUM = re.compile(r"(?<!\w)[+−-]?\d+(?:[.,]\d+)?")
TITLES = {"used": "Usage", "worked": "Results"}


def numbers(text):
    out = set()
    for m in NUM.findall(text):
        try:
            out.add(float(m.replace(",", ".").replace("−", "-")))
        except ValueError:
            pass
    return out


def human_date(iso):
    y, m, d = iso.split("-")
    return f"{int(d)} {['January','February','March','April','May','June','July','August','September','October','November','December'][int(m)-1]}"


def join_days(ds):
    """["2 December", "3 December"] -> "2 and 3 December"."""
    months = {x.split(" ", 1)[1] for x in ds}
    if len(months) != 1:
        return " and ".join(ds)
    nums = [x.split(" ", 1)[0] for x in ds]
    return (" and ".join(nums) if len(nums) < 3 else ", ".join(nums[:-1]) + " and " + nums[-1]) + " " + months.pop()


SWEEPING = ("whole team", "everyone", "everybody", "all of them", "every ", "nobody", "no one")


def build_flags(pilot, results, claims, week_n):
    flags = []
    champ = pilot.get("champion", {})
    for c in pilot["criteria"]:
        r = results[c["id"]]
        mine = [x for x in claims if x["criterion"] == c["id"]]
        if c["proof"] in ("used", "worked") and r["status"] in ("unclear", "not met"):
            pos = [x for x in mine if x["stance"] == "supports"]
            # The newest source first, the champion's own words first, and a sweeping claim ("the whole team") first:
            # the broadest claim is the one the founder most needs checked against the data.
            pos.sort(key=lambda x: (x["source"], x["speaker"] == champ.get("name"),
                                    max((len(SWEEPING) - i for i, w in enumerate(SWEEPING) if w in x["quote"].lower()), default=0)),
                     reverse=True)
            main = pos[0] if pos else None
            limits = [x for x in mine if x["stance"] in ("context", "contradicts") and main and x["source"] == main["source"]]
            counter = [x for x in mine if x["stance"] == "contradicts" and not (main and x["source"] == main["source"])][:2]
            gaps = {s: v for s, v in r.get("per_site", {}).items() if v["missing"]}
            confidence = "low" if r["status"] == "unclear" else ("high" if r.get("confirmed", 0) + 1 < c["threshold"] else "medium")
            flags.append({
                "id": f"f-{c['id']}", "type": ("conflict" if main else "missed") if r["status"] == "not met" else "incomplete", "criterion": c["id"], "proof": c["proof"],
                "title": (c.get("short") or TITLES[c["proof"]])[:1].upper() + (c.get("short") or TITLES[c["proof"]])[1:], "status": r["status"], "claim": main, "limits": limits, "counter": counter, "confidence": confidence,
                "gaps": {s: {"missing": [human_date(d) for d in v["missing"]], "covered": v["covered"], "open_days": v["open_days"]} for s, v in gaps.items()},
                "actions": ([{"act": "ask", "label": f"Ask {champ.get('name', 'the partner').split()[0]} for the missing days", "primary": True}] if gaps else [])
                + [{"act": "keep", "label": "Keep as unclear" if r["status"] == "unclear" else "Keep at risk", "primary": not gaps},
                   {"act": "override", "label": "Override with a reason"}],
            })
        if c["kind"] == "approval" and r["status"] in ("no evidence", "unverified"):
            first = c["person"].split()[0]
            flags.append({
                "id": f"f-{c['id']}", "type": "missing" if not r["spoke"] else "unverified", "criterion": c["id"], "proof": "approved", "title": "Buyer approval",
                "status": r["status"], "claim": None, "limits": [], "confidence": "low" if r["spoke"] else "high", "mentions": r["mentions"],
                "actions": [{"act": "ask-intro", "label": f"Ask {champ.get('name', 'the partner').split()[0]} for an intro to {first}", "primary": True},
                            {"act": "override", "label": "Override with a reason"}],
            })
    return flags


def facts_for(flag, pilot, results, week):
    r = results[flag["criterion"]]
    c = next(x for x in pilot["criteria"] if x["id"] == flag["criterion"])
    f = {"criterion": c["text"], "threshold": c.get("threshold"), "status": r["status"], "week": week["n"],
         "week_dates": f"{human_date(week['start'])} to {human_date(week['end'])}"}
    if c["kind"] == "active_weekly":
        f.update({"people": pilot.get("vocab", {}).get("people", "managers"),
                  "confirmed_active": r["confirmed"], "possible_active": r["possible"], "total_people": r["total"],
                  "history": [{"week": h["week"], "confirmed": h["confirmed"]} for h in r["history"]],
                  "sites": {s: {"active": v["active"], "of": v["of"], "days_with_data": v["covered"], "open_days": v["open_days"],
                                "missing_dates": [human_date(d) for d in v["missing"]], "closed_dates": [human_date(d) for d in v["closed"]]}
                            for s, v in r["per_site"].items()}})
        if r["possible"] == r["confirmed"]:
            del f["possible_active"]  # complete data: one number, not a range of one
            f["data_complete"] = True
    if c["kind"] == "approval":
        f.update({"person": c["person"], "role": pilot["budget_owner"]["role"], "weeks_so_far": week["n"],
                  "pilot_weeks": int(pilot.get("length_weeks", 6)), "weeks_left": int(pilot.get("length_weeks", 6)) - week["n"], "mentions": [m["text"] for m in r["mentions"]],
                  "budget_owner_own_words": sorted((m["text"] for m in r.get("spoke", [])), key=len, reverse=True)})
    if c["kind"] == "rate":
        f.update({k: r.get(k) for k in ("value", "previous") if r.get(k) is not None})
        f.update({"unit": "%", "short": c.get("short", c["text"]),
                  "target": f"{r.get('comparison') or ('at most' if c['direction'] == 'below' else 'at least')} {c['threshold']:g}%",
                  "meaning": "value is this week's rate in %, computed from the results export; previous is last week's"})
    if c["kind"] in ("median_below", "pct_change_below"):
        keep = ("value", "previous", "n") if c["kind"] == "pct_change_below" else ("value", "previous", "baseline", "n")
        f.update({k: r.get(k) for k in keep if r.get(k) is not None})
        f["unit"] = c.get("unit", "%" if c["kind"] == "pct_change_below" else "")
        f["short"] = c.get("short", c["text"])
        f["meaning"] = ("value is this week's % change against the baseline period; previous is last week's % change"
                        if c["kind"] == "pct_change_below" else f"value is this week's median in {f['unit'] or 'units'}; previous is last week's")
    if flag.get("claim"):
        f["champion"] = {"name": pilot["champion"]["name"], "site": pilot["champion"]["site"]}
        f["quote"] = {"speaker": flag["claim"]["speaker"], "text": flag["claim"]["quote"]}
    if flag.get("counter"):
        f["counter_statements"] = [{"speaker": x["speaker"], "text": x["quote"], "line": x["line"], "source": x["source"]} for x in flag["counter"]]
    if flag.get("limits"):
        f["limiting_statements"] = [{"speaker": x["speaker"], "text": x["quote"], "line": x["line"]} for x in flag["limits"]]
    return f


def notes_prompt(facts):
    return f"""You write short notes for a founder reviewing a B2B pilot. You assist; the founder decides.

Facts (computed from the data; these are the only facts you may use):
{json.dumps(facts, ensure_ascii=False, indent=1)}

Return JSON: {{"analysis": "<2 to 3 sentences>", "weakest": "<1 to 2 sentences: the weakest point in this reasoning>"}}

Rules:
- Use only numbers that appear in the facts. Never estimate or invent a number. Keep each number's unit as the facts give it.
- If the facts have a "quote", the first sentence sets what the speaker said against what the data shows, naming the speaker.
- If data is missing, say what is missing and give the range. Never say people stopped using the product when their data is missing.
- Call people what the facts call them (see "people"); do not switch to another word.
- "weakest" is the strongest reason the analysis could be wrong or incomplete. If there are "limiting_statements" or
  "counter_statements", use them: name the speaker and quote their words exactly. Otherwise name what this data cannot show
  (for example, why people stopped). Do not restate the trend.
- Write % changes with their sign as a change, for example "a change of -13.3%", never "decreased by -13.3%".
- "budget_owner_own_words" are the budget owner's words, not the founder's. Do not say data is absent unless the facts say so.
- When you quote a statement in "weakest", add a few words on why it matters.
- Do not repeat the week dates or the criterion text; the founder can see them.
- After any speaker sentence, say what the numbers mean for the criterion, then the trend. Do not narrate field names ("the criterion is set at", "the status is").
- If "data_complete" is true, give one number, not a range, and say the data is complete.
- Plain, calm English. No hype, no recommendations about what the founder must do."""


MISS_WORDS = re.compile(r"\b(miss(es|ed|ing)? (the |its |a )?(criterion|target|threshold|goal)|below (the )?(target|threshold)|not met|fail(s|ed|ing)? to meet|falls? short)")


def notes_validator(facts):
    allowed = numbers(json.dumps(facts, ensure_ascii=False))

    def check(obj):
        if not isinstance(obj, dict) or set(obj) != {"analysis", "weakest"} or not all(isinstance(v, str) and v.strip() for v in obj.values()):
            return 'expected {"analysis": "...", "weakest": "..."}'
        bad = numbers(obj["analysis"] + " " + obj["weakest"]) - allowed
        if bad:
            return f"used numbers not in the facts: {sorted(bad)}"
        if facts.get("status") == "unclear":  # an open range is neither a hit nor a miss
            text = (obj["analysis"] + " " + obj["weakest"]).lower()
            if MISS_WORDS.search(text):
                return "the status is unclear, so do not say the target was missed or not met"
            if "possible_active" in facts and str(facts["possible_active"]) not in text:
                return f"the status is unclear: give the range {facts['confirmed_active']} to {facts['possible_active']}"
        return None
    return check


def offline_notes(flag, facts):
    if flag["type"] in ("conflict", "incomplete") and "confirmed_active" in facts:
        gap_sites = [s for s, v in facts["sites"].items() if v["missing_dates"]]
        h = ", ".join(str(x["confirmed"]) for x in facts["history"])
        a = (f"Active {facts.get('people', 'users')} went {h}{' confirmed' if gap_sites else ''} across weeks 1 to {facts['week']}. "
             + (f"{' and '.join(gap_sites)} has incomplete coverage for {join_days(facts['sites'][gap_sites[0]]['missing_dates'])}, "
                f"so the true figure is between {facts['confirmed_active']} and {facts['possible_active']}, against a target of {facts['threshold']}." if gap_sites else
                f"That is below the target of {facts['threshold']}."))
        if flag["status"] == "unclear" and facts.get("quote"):
            a = (f"{facts['quote']['speaker']} says the whole team is on board, but the data can't confirm that yet: "
                 f"the range still crosses the target. ") + a
        if flag["type"] == "conflict":
            a = (f"{facts['quote']['speaker']} says \u201c{facts['quote']['text']}\u201d, but the usage data is complete for every open day "
                 f"and shows {facts['confirmed_active']} of {facts['total_people']}. ") + a
        if facts.get("limiting_statements"):
            w = f"The praise may only cover what {facts['quote']['speaker'].split()[0]} saw. In the same call: \u201c{facts['limiting_statements'][0]['text']}\u201d"
        elif gap_sites:
            w = "The missing days could change the picture in either direction."
        else:
            w = "The data shows who stopped, not why."
        if facts.get("counter_statements") and not gap_sites:
            x = facts["counter_statements"][0]
            w += f" One reason is on record: {x['speaker']} wrote \u201c{x['text']}\u201d (line {x['line']})."
        return {"analysis": a, "weakest": w}
    if flag["type"] in ("conflict", "incomplete") and "value" in facts:
        v = f"{facts['value']:g}{'%' if facts['unit'] == '%' else ' ' + facts['unit']}".replace("-", "\u2212")
        t = f"{facts['threshold']:g}{'%' if facts['unit'] == '%' else ' ' + facts['unit']}".replace("-", "\u2212")
        trend = ""
        if facts.get("previous") is not None:
            trend = " It was " + f"{facts['previous']:g}%".replace("-", "\u2212") + (" the week before, so it is getting worse." if facts["value"] > facts["previous"] else " the week before.")
        return {"analysis": f"{facts['short']} is {v} against a target of {t}.{trend}",
                "weakest": "This is one week of data. A single unusual week could move it."}
    if flag["type"] == "unverified":
        said = (facts.get("budget_owner_own_words") or [""])[0].split(": ", 1)[-1]
        return {"analysis": (f"{facts['person']}, the {facts['role']}, wrote: \u201c{said}\u201d That is contact, not agreement to rollout terms." if said
                             else f"{facts['person']} appears in the sources, but has not agreed to rollout terms."),
                "weakest": "Contact alone does not establish agreement. A written yes to terms would."}
    if flag["type"] == "missing":
        return {"analysis": f"{facts['person']}, the {facts['role']}, has not spoken in any call or written any email so far. "
                            f"Rollout needs this approval, and the pilot has {facts['weeks_left']} weeks left.",
                "weakest": "Absence in these sources does not prove absence of support. There may be conversations outside the calls and emails I have."}
    return {"analysis": "", "weakest": ""}


def tidy(text):
    """Models often keep a quote's full stop before their own comma: 'week.,"' reads as 'week,"'."""
    text = re.sub(r"\.([\"'”])\s*,", r",\1", text)
    return re.sub(r'\.,', ',', text)


def write_notes(flags, pilot, results, week, llm):
    for f in flags:
        facts = facts_for(f, pilot, results, week)
        ans = llm.json("notes", notes_prompt(facts), notes_validator(facts))
        if ans:
            ans = {k: tidy(v) for k, v in ans.items()}
        f.update(ans or offline_notes(f, facts))
        f["facts"] = facts
    return flags


PLAIN = {"used": "usage is", "worked": "results are", "approved": "buyer agreement is"}


def _and(xs):
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


def recommend(proofs, champion, used=None):
    weak = _and([f"{PLAIN[k]} {v}" for k, v in proofs.items() if v != "on track"]) if any(v != "on track" for v in proofs.values()) else ""
    if proofs["used"] == "unclear":
        return {"value": "Hold rollout until the data is complete",
                "text": f"Hold rollout: {weak}. I won't recommend going ahead until the data is in."}
    if proofs["used"] == "at risk" and (used or {}).get("complete"):
        return {"value": "Extend the pilot by two weeks",
                "text": f"Don't roll out: {weak}. The usage data is complete, so this is a real miss, not a gap. "
                        "Extending only makes sense if you know why people stopped."}
    if weak:
        return {"value": "Extend the pilot by two weeks",
                "text": f"Extend before deciding: {weak}, so I won't recommend a rollout yet. Two more weeks give time to close the gap."}
    return {"value": "Move to a paid rollout", "text": "All three checks are on track, each backed by a source. Rollout is your call."}
