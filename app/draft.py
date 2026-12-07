"""The partner update is assembled from the founder's signed decision, in the founder's own words.
No model writes it, so it can never put a conclusion in the founder's mouth."""
from .judge import human_date


def days(ds):
    """["2 December", "3 December"] -> "2 and 3 December"."""
    if not ds:
        return ""
    months = {x.split(" ", 1)[1] for x in ds}
    if len(months) == 1:
        nums = [x.split(" ", 1)[0] for x in ds]
        return (" and ".join(nums) if len(nums) < 3 else ", ".join(nums[:-1]) + " and " + nums[-1]) + " " + months.pop()
    return " and ".join(ds)


def period(start, end):
    a, b = human_date(start), human_date(end)
    return f"{a.split()[0]} to {b}" if a.split()[1] == b.split()[1] else f"{a} to {b}"


def cite(src_id, line):
    import re
    m = re.match(r"(call|email)_(\d{4}-\d{2}-\d{2})", src_id)
    if not m:
        return f"{src_id} (line {line})"
    return f"our {'call' if m.group(1) == 'call' else 'email'} of {human_date(m.group(2))} (line {line})"


def build(page, rec):
    champ = page["pilot"]["champion"]["name"].split()[0]
    owner = page["pilot"]["budget_owner"]["name"].split()[0]
    wk = page["week"]
    L = [f"Hi {champ},", "", f"Here is the week {wk['n']} update ({period(wk['start'], wk['end'])})."]
    cited = []
    people = page["pilot"].get("vocab", {}).get("people", "managers")
    if not page["flags"]:
        L.append("Every goal we agreed is on track:")
        L += [f"- {c['text']}: {c['display'].lower()}." for c in page.get("criteria", [])]
    for f in page["flags"]:
        d = (rec.get("flags") or {}).get(f["id"])
        facts = f.get("facts", {})
        if f["proof"] == "used" and "confirmed_active" in facts:
            gaps = [s for s, v in facts["sites"].items() if v["missing_dates"]]
            if gaps:
                L.append(f"Usage: {facts['confirmed_active']} of {facts['total_people']} {people} are confirmed active. "
                         f"{gaps[0]}'s export has incomplete coverage for {days(facts['sites'][gaps[0]]['missing_dates'])}, "
                         f"so the real figure is between {facts['confirmed_active']} and {facts['possible_active']}, against our target of {facts['threshold']}.")
            else:
                L.append(f"Usage: {facts['confirmed_active']} of {facts['total_people']} {people} were active, against our target of {facts['threshold']}.")
        if not d:
            continue
        if d["act"] == "ask":
            L.append("Could you send " + " and ".join(f"{site}'s usage for {days(g['missing'])}" for site, g in f["gaps"].items()) + "?")
        elif d["act"] == "keep":
            L.append("I'm treating this as unclear until that data is in." if f["status"] == "unclear" else "I'm treating this as at risk for now.")
        elif d["act"] == "ask-intro":
            L.append(f"Could you introduce me to {owner}, so we can talk about what happens after the pilot?")
        elif d["act"] == "override":
            lead = "On the budget: " if f["type"] == "missing" else "My view: "
            L.append(lead + (d.get("reason") or ""))
            if d.get("mind"):
                L.append("Next week's check: " + d["mind"])
        if f.get("claim"):
            cited.append(cite(f["claim"]["source"], f["claim"]["line"]))
    if rec.get("decision"):
        L += ["", "My decision: " + rec["decision"], rec.get("reason") or ""]
    for c in page.get("criteria", []):
        a = (page.get("results", {}).get(c["id"], {}) or {}).get("agreed") or []
        if a:
            cited.append(cite(a[0]["source"], a[0]["line"]))
    rows = page.get("usage_rows")
    if rows:
        cited.append(f"{rows['source']} (rows {rows['from']} to {rows['to']})")
    if cited:
        L += ["", "Sources: " + " and ".join(dict.fromkeys(cited)) + "."]
    L += ["", rec.get("name") or "[your name]"]
    return "\n".join(L)
