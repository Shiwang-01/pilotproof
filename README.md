# PilotProof

**Did the pilot work? An agent for B2B founders running pilots with customers.**

**Live demo:** https://pilotproof.onrender.com (free hosting: the first visit after a quiet spell takes about a minute to wake up, and work saved there resets when it does).

Every week a founder rereads call notes, chases usage exports and writes a status email. At the end of the pilot they make the rollout call, often on a feeling: "the champion loves it" while usage is falling. PilotProof reads the week's calls, emails and exports and checks them against what the customer agreed at kickoff. It shows where what people **say** and what the data **shows** disagree. The founder decides each finding and signs. Nothing reaches the customer until they do.

## Run it

Python 3.11 or newer. Node is optional (three tests run browser scripts with it).

```
pip install -r requirements.txt
python -m uvicorn app.main:app --port 8766
```

Open http://localhost:8766. No keys or sign-up needed: without keys the app replays `data/cache/` (75 real model answers), and falls back to plain rules when nothing is cached.

To use live models, copy `.env.example` to `.env` and add a free [Gemini](https://aistudio.google.com/apikey) or [Groq](https://console.groq.com/keys) key. `.env` stays on your machine.

```
python -m pytest -q tests        # 110 tests
```

## What to try

1. **A finished pilot.** Pilots → **Roomready** → Open decision day. Six signed weeks, a contradicted claim ("The whole team uses it every shift" while usage fell to 15 of 24), and a written approval from the buyer in the week the numbers dropped. The agent recommends extending; you choose, give a reason and sign. "Start this sample over" resets it.
2. **A weekly review.** Pilots → **Relève** or **Quillnote**. Each finding puts the quote next to the data. Decide each one, pick what happens next, write why and sign.
3. **Your own pilot, start to finish.** Start a pilot → **Fill in a sample pilot** → draft the criteria → confirm what the customer agreed → lock → add week 1 with the sample files → review and sign → repeat → decision day. A pilot made from the unchanged sample notes is a **practice pilot**: it can use the sample files and sign weeks early, and it is labelled Practice everywhere. Change the notes and it becomes a real pilot: your own exports, and each week signed only after it ends.

## How it works

| Step | The agent | The founder |
|---|---|---|
| **Start a pilot** | Drafts 1 to 5 success criteria from the kickoff notes. Each quotes one spoken line word for word. Splits each into target, what counts and how often, and marks which parts the quote actually covers. | Edits the numbers, confirms whatever the quote doesn't cover, and locks the criteria with the champion. |
| **Add this week** | Checks the exports have the agreed columns and belong to this week. Saves calls and emails with their date. | Uploads the week's files. |
| **Weekly review** | Computes every number in code. Marks each criterion on track, unclear, at risk or no evidence. Flags contradictions, missed targets and missing proof, each linked to its exact quote or export rows. Recommends what to do next. | Decides each finding (accept, or override with a reason), chooses what happens next, and signs. The customer update unlocks only then. |
| **Decision day** | Builds a scorecard over every signed week, recommends roll out, extend or stop, and names the weakest point in its own argument. | Makes the final call and signs. Extending adds 2 to 4 weeks and moves decision day. |

## Who decides what

- **Code decides, the model drafts.** Flags, verdicts and both recommendations come from deterministic rules. A model only drafts criteria, extracts quotes and writes notes, and its output is validated: every quote must match its source word for word, and every number it writes must exist in the computed facts.
- **Missing data is a range, never a zero.** Two missing days show as "3–5 active", and the verdict is Unclear, not At risk.
- **Agreement must be shown.** A target the customer never said is marked as a suggestion. A buyer counts as agreed only from their own call or email, and "Agreed in writing" needs an email. "Approved, but not until Q3" stays unverified.
- **Signed records don't change.** A signed week is fingerprinted with the exact sources it was built from. Late evidence opens a linked continuation instead of editing it.
- **Nothing is sent for you.** Updates and the closing note are built only from computed numbers and the founder's own words. "Mark as sent" only records that you sent it yourself.

## Built frugally

- **Free models only.** Gemini 2.5 Flash, then Groq gpt-oss-120b, then two smaller free models, then offline rules. A failed answer is retried once with the validator's error before moving on. Every call is logged with provider, tokens and time.
- **Replay cache.** Answers are cached by prompt, so the demo costs nothing to run and never hits a rate limit.
- **No build step.** FastAPI and SQLite on the server; plain HTML, CSS and JavaScript in the browser.

## Project layout

```
app/        FastAPI app: setup (criteria), intake (weekly files), ingest and metrics (numbers),
            judge and pipeline (flags and recommendation), close (decision day), llm (model router), store (SQLite)
web/        The pages: home, pilots, start, add week, weekly review, decision day
data/       Four sample pilots, one practice pilot, and the replay cache
tests/      110 tests, including every finding from two rounds of external review
```

## Limits

- Sample data is synthetic. The samples are clearly marked and never change their own files.
- The check of what a quote covers matches words, so it can ask you to confirm something the champion did say in other words. It errs that way on purpose, never the other way.
- The time-saving claim isn't benchmarked yet against a founder doing the same review by hand.
