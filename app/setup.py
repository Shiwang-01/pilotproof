"""Starting a pilot: the agent drafts success criteria from the kickoff notes, the founder edits and locks them.

- Every criterion must quote a line of the notes word for word, or it is thrown out.
- A number counts as "said" only if it appears on the quoted line; otherwise it is the agent's suggestion and is marked as one.
- Vague goals ("it should pay for itself") come back as a flag with a suggested measurable criterion; the founder must use or drop it.
- Locking writes the pilot to disk. Nothing is ever sent to the customer.
"""
import json
import re
from datetime import date, timedelta

from .ingest import DATA
from .llm import LLM

PROOFS = ("Used", "Worked", "Buyer")
SOURCES = {"Used": "usage", "Worked": "results", "Buyer": "talk"}
WORDS = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen "
                                     "fifteen sixteen seventeen eighteen nineteen twenty".split())}
WORDS.update({"thirty": 30, "forty": 40, "fifty": 50, "half": 50, "dozen": 12})


def numbered(notes):
    return {i: l for i, l in enumerate(notes.splitlines(), 1)}


def numbers_in(text):
    t = text.lower()
    found = {float(x) for x in re.findall(r"\d+(?:\.\d+)?", t)}
    found |= {float(v) for w, v in WORDS.items() if re.search(rf"\b{w}\b", t)}
    return found


def _norm(s):
    return re.sub(r"\s+", " ", s.replace("’", "'").replace("“", '"').replace("”", '"')).strip().lower()


def prompt(notes, info):
    lines = "\n".join(f"{i}: {l}" for i, l in numbered(notes).items())
    return f"""You help a startup founder turn a pilot kickoff call into success criteria their customer agrees to.

Pilot: {info.get('startup')} ({info.get('product')}) at {info.get('partner')}, for {info.get('n')} {info.get('people')}, {info.get('weeks')} weeks.
Champion: {info.get('champ')}. Budget owner: {info.get('buyer')}, {info.get('buyerRole')}.

Kickoff notes, numbered:
{lines}

Write 1 to 5 criteria. Each one checks one of three things:
- "Used": enough people use the product each week (checked against a usage export)
- "Worked": a business number moves (checked against a results export)
- "Buyer": the budget owner agrees rollout terms (checked against calls and emails)

Rules:
- Lines starting with "#" are the file's header (title, date, participants). Never use them as "line".
- "line" is the spoken line the criterion comes from; "quote" is copied word for word from that line (a phrase of it is fine).
- For "Buyer", use the line where the budget owner or the sign-off is discussed; its number is the pilot week by which they agree (set number_said true if it is the last week of the pilot).
- "text" is the criterion in plain words, with exactly one "{{n}}" where its number goes, e.g. "At least {{n}} of the 12 store managers act on an alert every week".
- "number" is that number. "number_said" is true only if the number (or its word, like "nine") is on the quoted line. If nobody named a number, suggest a sensible one and set number_said false.
- "meta" is one short sentence: how it is measured, or why the number is a suggestion.
- If someone states a goal that can't be measured (like "it should pay for itself"), still write a measurable criterion for it and add "flag": {{"line": <line of the vague goal>, "quote": <its words>, "why": "<one sentence: why it can't be checked>"}}.
- If the budget owner was not on the call, say so in the Buyer criterion's meta.
- Never invent facts that are not in the notes.

Return JSON only: {{"criteria": [{{"proof": "Used|Worked|Buyer", "text": "...", "number": 9, "number_said": true, "line": 7, "quote": "...", "meta": "...", "flag": null}}]}}"""


def validator(notes):
    L = numbered(notes)

    def check(obj):
        cs = obj.get("criteria") if isinstance(obj, dict) else None
        if not isinstance(cs, list) or not 1 <= len(cs) <= 5:
            return "criteria must be a list of 1 to 5 items"
        for i, c in enumerate(cs, 1):
            if c.get("proof") not in PROOFS:
                return f"criterion {i}: proof must be Used, Worked or Buyer"
            if not isinstance(c.get("text"), str) or c["text"].count("{n}") != 1:
                return f"criterion {i}: text must contain exactly one {{n}}"
            if not isinstance(c.get("number"), (int, float)) or c["number"] < 0:
                return f"criterion {i}: number must be a non-negative number"
            ln = c.get("line")
            if not isinstance(ln, int) or ln not in L:
                return f"criterion {i}: line {ln} is not in the notes"
            if L[ln].lstrip().startswith("#"):
                return f"criterion {i}: line {ln} is a header line, cite a spoken line"
            if not c.get("quote") or c["quote"] not in L[ln]:
                return f"criterion {i}: quote is not on line {ln} word for word"
            f = c.get("flag")
            if f:
                if not isinstance(f.get("line"), int) or f["line"] not in L or not f.get("quote") or L[f["line"]].lstrip().startswith("#") or f["quote"] not in L[f["line"]]:
                    return f"criterion {i}: flag quote is not on its line word for word"
        return None
    return check


def _offline(notes, info):
    """No model reachable: plain rules, so the founder is never stuck. Fewer, more cautious drafts."""
    out, L = [], numbered(notes)
    n = int(info.get("n") or 0)
    spoken = {i: l for i, l in L.items() if l.strip() and not l.lstrip().startswith("#")}
    if not spoken:
        raise ValueError("Paste at least one spoken line")
    for i, l in spoken.items():
        t = l.lower()
        numerator = re.search(r"\b(\w+)\s+(?:out of|of)\s+(?:the\s+)?\w+", t)
        nums = numbers_in(numerator[1]) if numerator else set()
        if n and nums and not any(c["proof"] == "Used" for c in out) and re.search(r"\b(of|out of)\b", t):
            out.append({"proof": "Used", "text": f"At least {{n}} of the {n} {info.get('people') or 'people'} use it every week",
                        "number": int(max(nums)), "number_said": True, "line": i, "quote": l.split(": ", 1)[-1],
                        "meta": "Drafted by rules (no model was reachable). Check the wording.", "flag": None})
        elif (goal := re.search(r"\b(?:keep\b.+?\b(?:under|below)\s+(\d+(?:\.\d+)?)\s+a week|cut\b.+?\bby (half))\b", l, re.I)):
            token = goal.group(1) or goal.group(2)
            start, end = goal.span(1 if goal.group(1) else 2)
            phrase = l[goal.start():start] + "{n}" + ("%" if token.lower() == "half" else "") + l[end:goal.end()]
            out.append({"proof": "Worked", "text": phrase, "number": 50 if token.lower() == "half" else float(token),
                        "number_said": True, "line": i, "quote": goal.group(), "meta": "Check how this will be measured.", "flag": None})
        elif (pct_match := re.search(r"(\d+(?:\.\d+)?)%", l)) and not any(c["proof"] == "Worked" for c in out):
            pct = float(pct_match[1])
            phrase = (l[:pct_match.start(1)] + "{n}" + l[pct_match.end(1):]).split(": ", 1)[-1]
            named_goal = bool(re.search(r"\b(keep|target|goal|must|reduce|cut|raise|achieve|under|below|at least)\b", phrase, re.I))
            if not named_goal:
                phrase = "Proposed result target: {n}%"
            out.append({"proof": "Worked", "text": phrase,
                        "number": pct, "number_said": named_goal, "line": i, "quote": l.split(": ", 1)[-1],
                        "meta": "Drafted by rules (no model was reachable). Name the exact number.", "flag": None})
    buyer = (info.get("buyer") or "").split(" ")[0]
    bl = next((i for i, l in spoken.items() if buyer and buyer in l), None)
    out.append({"proof": "Buyer", "text": f"{info.get('buyer') or 'The budget owner'} agrees rollout terms by week {{n}}",
                "number": int(info.get("weeks") or 6), "number_said": False, "line": bl or next(iter(spoken)),
                "quote": (L[bl] if bl else next(iter(spoken.values()))).split(": ", 1)[-1],
                "meta": "Agreement counts only when the budget owner's own call or email shows it.", "flag": None})
    return {"criteria": out[:4] + out[-1:] if len(out) > 5 else out}


def _tidy(s):
    return re.sub(r"[‐‑‒–−]", "-", re.sub(r"[  ]", " ", str(s)))


PERIOD = re.compile(r"\b(every|each|per|a) (week|day|shift|month)\b|\b(weekly|daily|monthly)\b|\bwithin the pilot\b|\bby the end of the pilot\b", re.I)
STOP = set("that this with from their there they them have will would should could about into than then when what which while "
           "least most more less every each week weeks month day pilot share rate".split())


def _stems(text, drop=()):
    return {w[:5] for w in re.findall(r"[a-z]+", text.lower()) if len(w) >= 4 and w not in STOP and w not in drop}


def _affirmative(text):
    return not re.search(r"\b(no|not|never|without|unless|if|instead|except|unlikely|might|could)\b|n['’]t\b|\?", text, re.I)


def _action_words(text):
    # Normalize common inflections without treating a shared noun as the whole action.
    words = re.findall(r"[a-z]+", text.lower().replace("sign-off", "sign off"))
    ignore = {"a", "an", "the", "on", "of", "to", "from", "at", "least", "it", "obtain", "keep"}
    def stem(word):
        if word.endswith("ing"):
            return word[:-3]
        return word[:-1] if len(word) > 3 and word.endswith("s") else word
    return [stem(word) for word in words if word not in ignore]


def _covers_action(action, quote):
    wanted = _action_words(action)
    observed = _action_words(quote)
    if wanted == ["rollout", "sign", "off"]:
        wanted = ["sign", "off", "rollout"] if "sign off rollout" in " ".join(observed) else wanted
    return bool(wanted) and any(observed[i:i+len(wanted)] == wanted for i in range(len(observed)))


def parts(proof, text, quote, info, context=None):
    """Splits a criterion into what the customer must have agreed: the target, what counts, and how often (or by when).
    Each part says whether the quoted line covers it. A part the quote doesn't cover needs the founder to confirm
    the champion agreed to it. Cautious by design: when unsure, a part counts as not covered."""
    before, num, after = text[0], text[1]["v"], text[2]
    full = f"{before}{{n}}{after}"
    said = float(num) in numbers_in(quote)
    if proof == "Used":
        frac = re.search(r"\b(\w+)\s+(?:out of|of)\s+(?:the\s+)?\w+", quote, re.I)
        said = float(num) in numbers_in(frac[1]) if frac else said
    if proof == "Buyer":
        who = info.get("buyer") or "The budget owner"
        what = re.sub(r"\s+", " ", re.sub(r"(?i)\bby week\s*\{n\}|\bfrom the budget owner\b|" + re.escape(who), "", full)).strip(" ,.")
        named = bool(re.search(r"\b" + re.escape(who) + r"\b", quote, re.I))
        deadline = re.search(r"\bby week\s+(\w+)\b", quote, re.I)
        said = bool(deadline and float(num) in numbers_in(deadline[1]))
        return [{"k": "Who agrees", "v": who, "ok": named},
                {"k": "What counts", "v": what[:1].upper() + what[1:], "ok": _covers_action(what, quote) and _affirmative(context or quote)},
                {"k": "By when", "v": f"Week {num}", "ok": said}]
    people = (info.get("people") or "").lower()
    if re.search(r"(?i)\bby week\s*$", before):                  # "... by week {n}": the number is a deadline
        target, rest = f"By week {num}", re.sub(r"(?i)\bby week\s*\{n\}", " ", full)
    else:
        # The target is the number with its unit: "%", "of the 12 store managers", or a plural noun ("9 stores").
        unit = r"%|\s+of\s+(?:the\s+)?\d+" + (r"(?:\s+" + re.escape(people) + r")?" if people else "") + r"|\s+[a-z-]+s\b(?!\s+(?:of|to)\b)"
        tail = re.match(f"({unit})", after, re.I) if proof == "Used" else re.match(r"(%)", after)
        target = f"{num}{tail[1] if tail else ''}".replace(" the ", " ")
        rest = full.replace("{n}" + (tail[1] if tail else ""), " ")
    period = PERIOD.search(rest)
    rest = PERIOD.sub(" ", rest).strip()
    qual = r"(?:to|by|under|below|above|over|at least|at most)"
    for _ in range(3):                                            # "to at least", "at least" on either end
        rest = re.sub(rf"(?i)^\s*{qual}\b|\b{qual}\s*$", "", rest).strip()
    rest = re.sub(rf"(?i)\b{qual}\s+(?=of\b)", "", rest)
    what = re.sub(r"\s+", " ", rest).strip(" ,.") or "Not stated"
    cadence = {"weekly": "week", "daily": "day", "monthly": "month"}
    def period_unit(match):
        return match[2] or cadence.get(match[0].lower(), match[0].lower())
    p_ok = bool(period) and any(period_unit(p) == period_unit(period) for p in PERIOD.finditer(quote))

    comparator = re.search(r"\b(under|below|above|over|at most|at least|less than|more than)\s*$", before, re.I)
    if comparator and proof == "Worked":
        target = f"{comparator[1].capitalize()} {target}"
        said = said and comparator[1].lower() in quote.lower()
    return [{"k": "Target", "v": target, "ok": said},
            {"k": "What counts", "v": what[:1].upper() + what[1:], "ok": _covers_action(what, quote) and _affirmative(context or quote)},
            {"k": "How often", "v": period[0][:1].upper() + period[0][1:] if period else "Not stated: checked each week", "ok": p_ok}]


def draft_criteria(notes, info, trace):
    llm = LLM(trace)
    ans = llm.json("criteria", prompt(notes, info), validator(notes))
    offline = ans is None
    if offline:
        ans = _offline(notes, info)
    crits = []
    for i, c in enumerate(ans["criteria"], 1):
        said = bool(c.get("number_said")) and float(c["number"]) in numbers_in(c["quote"])
        if c["proof"] == "Used":
            fraction = re.search(r"\b(\w+)\s+(?:out of|of)\s+(?:the\s+)?\w+", c["quote"], re.I)
            if fraction:
                said = float(c["number"]) in numbers_in(fraction[1])
        if c["proof"] == "Buyer":
            deadline = re.search(r"\bby week\s+(\w+)", c["quote"], re.I)
            said = bool(deadline and float(c["number"]) in numbers_in(deadline[1]))
        meta = c.get("meta") or ""
        before, after = _tidy(c["text"]).split("{n}")
        meta = _tidy(meta)
        crits.append({"id": f"c{i}", "proof": c["proof"], "text": [before, {"k": "a", "v": c["number"]}, after],
                      "line": c["line"], "quote": c["quote"], "meta": meta.strip(), "said": said, "src": SOURCES[c["proof"]],
                      "flag": c["flag"]["why"] if c.get("flag") else None,
                      "flagged": {"line": c["flag"]["line"], "quote": c["flag"]["quote"]} if c.get("flag") else None,
                      "note": c["proof"] == "Buyer", "quote_numbers": sorted(numbers_in(c["quote"]))})
        crits[-1]["parts"] = parts(c["proof"], crits[-1]["text"], c["quote"], info, numbered(notes)[c["line"]])
    return {"criteria": crits, "offline": offline}


# ---------- lock ----------

def slug(s):
    s = re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")
    return s[:48] or "pilot"


def _clean(s, limit=200):
    return re.sub(r"\s+", " ", str(s or "")).strip()[:limit]


def create(body):
    """Validates and writes data/pilots/<id>/. Returns the new pilot's summary."""
    p = body.get("pilot") or {}
    need = ["startup", "product", "partner", "people", "champ", "buyer", "start", "weeks", "founder"]
    missing = [k for k in need if not _clean(p.get(k))]
    if missing:
        raise ValueError("Missing: " + ", ".join(missing))
    try:
        start = date.fromisoformat(p["start"])
        weeks = int(p["weeks"])
        n = int(p.get("n") or 0)
    except (ValueError, TypeError):
        raise ValueError("Start date, weeks and number of people must be valid")
    if not 1 <= weeks <= 26 or n < 1:
        raise ValueError("Weeks must be 1 to 26 and people at least 1")
    crits = [c for c in body.get("criteria") or [] if c.get("proof") in PROOFS]
    if not crits:
        raise ValueError("Keep at least one criterion")
    if type(body.get("practice", False)) is not bool:
        raise ValueError("Practice must be true or false")
    if body.get("champion_agreed") is not True:
        raise ValueError("The champion must have agreed")
    notes = str(body.get("notes") or "")
    if not notes.strip():
        raise ValueError("The kickoff notes are missing")

    for c in crits:
        line = numbered(notes).get(c.get("line"), "")
        quote = c.get("quote")
        if not isinstance(quote, str) or not quote.strip() or line.lstrip().startswith("#") or quote not in line:
            raise ValueError("Each criterion needs an exact quote from a spoken line")
        text = c.get("text")
        if not (isinstance(text, list) and len(text) == 3 and isinstance(text[0], str) and isinstance(text[2], str)
                and isinstance(text[1], dict) and isinstance(text[1].get("v"), (int, float))):
            raise ValueError("Each criterion needs its wording and one number")
        open_parts = [x["k"].lower() for x in parts(c["proof"], text, quote, p, line) if not x["ok"]]
        if open_parts and c.get("meaning_ok") is not True:
            said = " and ".join([", ".join(open_parts[:-1]), open_parts[-1]] if len(open_parts) > 1 else open_parts)
            wording = _clean("".join(t if isinstance(t, str) else str(t["v"]) for t in text), 80)
            raise ValueError(f"Confirm {_clean(p['champ']).split(' ')[0]} agreed to the {said} of “{wording}”. The quote doesn't cover it.")
    base = slug(f"{p['startup']}-{p['partner']}")
    pid, k = base, 2
    while (DATA / pid).exists():
        pid, k = f"{base}-{k}", k + 1
    end = start + timedelta(days=weeks * 7 - 1)
    decide = end + timedelta(days=5)
    today = date.today().isoformat()

    criteria = []
    for i, c in enumerate(crits, 1):
        text = "".join(t if isinstance(t, str) else str(t.get("v", "")) for t in c.get("text", []))
        num = next((t.get("v") for t in c.get("text", []) if isinstance(t, dict)), None)
        criteria.append({"id": f"c{i}", "proof": c["proof"].lower(), "text": _clean(text, 300), "threshold": num,
                         "source": {"Used": "usage", "Worked": "results", "Buyer": "talk"}[c["proof"]],
                         "from": {"source": f"call_{today}_kickoff.txt", "line": c.get("line"), "quote": c["quote"]},
                         "meta": _clean(c.get("meta"), 300), "short": _clean(text, 40)})
        if c["proof"] == "Buyer":
            criteria[-1]["kind"] = "approval"
            criteria[-1]["person"] = _clean(p["buyer"])

    cfg = {"id": pid, "status": "starting", "industry": _clean(p.get("industry")),
           "startup": _clean(p["startup"]), "partner": _clean(p["partner"]), "product": _clean(p["product"]),
           "title": f"{_clean(p['startup'])} at {_clean(p['partner'])}",
           "summary": f"{weeks}-week pilot of {_clean(p['product'])} for {n} {_clean(p['people'])}.",
           "card": {"label": _clean(p["product"])},
           "start": start.isoformat(), "ends": decide.isoformat(), "length": weeks, "n": n,
           "founder": _clean(p["founder"]),
           "practice": bool(body.get("practice")),     # started from the sample notes: may use sample files and sign early
           "champion": {"name": _clean(p["champ"]), "role": _clean(p.get("champRole")).lower()},
           "budget_owner": {"name": _clean(p["buyer"]), "role": _clean(p.get("buyerRole")).lower()},
           "locked": {"date": today, "by": [_clean(body.get("signature") or p["founder"]), _clean(p["champ"])]},
           "vocab": {"people": _clean(p["people"])},
           "columns": {k: {f: _clean(v) for f, v in (m or {}).items()} for k, m in (body.get("columns") or {}).items()},
           "weeks": [], "planned": [{"n": w + 1, "start": (start + timedelta(days=7 * w)).isoformat(),
                                     "end": (start + timedelta(days=7 * w + 6)).isoformat()} for w in range(weeks)],
           "criteria": criteria}

    d = DATA / pid
    (d / "sources").mkdir(parents=True)
    (d / "pilot.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    (d / "sources" / f"call_{today}_kickoff.txt").write_text(notes, encoding="utf-8")
    for f in body.get("files") or []:
        name = re.sub(r"[^\w.\-]", "_", str(f.get("name") or ""))[:80]
        if name.endswith(".csv") and f.get("text"):
            (d / "sources" / name).write_text(str(f["text"])[:2_000_000], encoding="utf-8")
    return {"id": pid, "title": cfg["title"], "start": cfg["start"], "ends": cfg["ends"], "first_review": (start + timedelta(days=7)).isoformat()}
