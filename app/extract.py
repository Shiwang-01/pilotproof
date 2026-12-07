"""Find what people said about each criterion, and prove every quote exists word for word."""
import json
import re

STANCES = ("supports", "contradicts", "context")
POS = ("love", "smooth", "faster", "fine", "good", "great", "easy", "saves", "really likes", "on it now", "approve")
NEG = ("haven't", "off sick", "not realistic", "killing", "problem", "stopped", "back to the old", "gone back", "don't paste", "false alarm")


def norm(s: str) -> str:
    s = s.replace("’", "'").replace("‘", "'").replace("“", '"').replace("”", '"')
    return re.sub(r"\s+", " ", s).strip()


def text_sources(sources):
    return {k: v for k, v in sources.items() if v["kind"] in ("call", "email", "note")}


def prompt(pilot, sources):
    crit = "\n".join(f'- {c["id"]} ({c["proof"]}): {c["text"]}' for c in pilot["criteria"])
    docs = []
    for s in text_sources(sources).values():
        body = "\n".join(f'{n}: {l["text"]}' for n, l in s["lines"].items())
        docs.append(f'### source "{s["id"]}" ({s["title"]})\n{body}')
    return f"""You read call transcripts and emails from a B2B pilot and find statements about its success criteria.

Success criteria:
{crit}

Sources (each line starts with its line number):
{chr(10).join(docs)}

Return JSON: {{"claims": [{{"source": "<source id>", "line": <line number>, "quote": "<exact words copied from that line>",
"criterion": "<criterion id>", "stance": "supports" | "contradicts" | "context"}}]}}

Rules:
- "quote" must be copied character for character from the line, as short as possible while keeping the meaning (one clause).
- "supports" = the statement says the criterion is being met. "contradicts" = it says it is not.
  "context" = it limits or qualifies other evidence (for example, the speaker admits they have not checked something).
- Vague claims count. Praise or complaints about how many people use it ("everyone loves it", "nobody uses it") are
  "supports" or "contradicts" for the usage criterion, even without a number. These are the claims the founder most needs checked.
- Only include statements that bear on a criterion. Do not invent lines. Do not paraphrase."""


def validate(pilot, sources):
    ids = {c["id"] for c in pilot["criteria"]}
    srcs = text_sources(sources)

    def check(obj):
        if not isinstance(obj, dict) or not isinstance(obj.get("claims"), list):
            return 'expected {"claims": [...]}'
        for c in obj["claims"]:
            if c.get("source") not in srcs:
                return f'unknown source {c.get("source")!r}'
            if c.get("criterion") not in ids:
                return f'unknown criterion {c.get("criterion")!r}'
            if c.get("stance") not in STANCES:
                return f'bad stance {c.get("stance")!r}'
            if not isinstance(c.get("line"), int) or not str(c.get("quote", "")).strip():
                return "each claim needs an integer line and a quote"
        return None
    return check


def verify(claims, sources, trace):
    """Keep only quotes that appear word for word. A quote on the wrong line is moved to the right one, and said so."""
    import time
    t0 = time.perf_counter()
    kept, rejected, moved = [], 0, 0
    for c in claims:
        s = sources[c["source"]]
        q = norm(c["quote"])
        line = s["lines"].get(c["line"])
        if line and q in norm(line["text"]):
            kept.append({**c, "verified": "exact", "speaker": line["speaker"], "said": line["said"]})
            continue
        hit = next((l for l in s["lines"].values() if q in norm(l["text"])), None)
        if hit:
            moved += 1
            kept.append({**c, "line": hit["n"], "verified": "moved", "speaker": hit["speaker"], "said": hit["said"]})
        else:
            rejected += 1
    trace.event("verify", f"Checked {len(claims)} quotes word for word: {len(kept) - moved} exact"
                + (f", {moved} on a different line than claimed, corrected" if moved else "")
                + (f", {rejected} not found and dropped" if rejected else ""),
                provider="code", ms=max(1, round((time.perf_counter() - t0) * 1000)), warn=bool(rejected))
    return kept


def clause(said, keys):
    """The shortest clause of an utterance that holds the keyword, copied exactly, so it still verifies word for word."""
    for part in re.split(r"(?<=[,.;!?])\s+", said):
        if any(k in part.lower() for k in keys):
            return part.rstrip(",;")
    return said


def offline(pilot, sources):
    """Rule-based fallback when no model is available. Quotes exact clauses, so every quote is verifiable."""
    claims = []
    for s in text_sources(sources).values():
        for l in s["lines"].values():
            t = l["text"].lower()
            for c in pilot["criteria"]:
                keys = tuple(k.lower() for k in c.get("keywords", ())) or {
                        "active_weekly": ("loves it", "haven't really checked", "off sick", "everyone", "nobody"),
                        "median_below": ("minutes", "faster"), "pct_change_below": ("overtime",),
                        "approval": tuple(c.get("person", "").lower().split()[:1])}.get(c["kind"], ())
                hit = any(k in t for k in keys)
                if hit and l["speaker"]:
                    stance = "contradicts" if any(k in t for k in NEG) else "supports" if any(k in t for k in POS) else "context"
                    if "haven't" in t:
                        stance = "context"
                    claims.append({"source": s["id"], "line": l["n"], "quote": clause(l["said"], keys), "criterion": c["id"], "stance": stance})
    return claims


def extract(pilot, sources, llm, trace):
    ans = llm.json("extract", prompt(pilot, sources), validate(pilot, sources))
    if not ans:
        return verify(offline(pilot, sources), sources, trace)
    # Safety net: a supporting or contradicting line the keyword rules catch but the model skipped is kept too.
    claims = list(ans["claims"])
    def covered(c):  # the model already quoted this clause (or a longer one holding it) for this criterion
        q = norm(c["quote"])
        return any(m["source"] == c["source"] and m.get("criterion") == c["criterion"]
                   and (q in norm(str(m.get("quote", ""))) or norm(str(m.get("quote", ""))) in q) for m in claims)
    extra = [c for c in offline(pilot, sources) if c["stance"] != "context" and not covered(c)]
    if extra:
        trace.event("extract", f"Keyword rules added {len(extra)} statement{'s' if len(extra) > 1 else ''} the model skipped",
                    provider="code", ms=1)
    return verify(claims + extra, sources, trace)
