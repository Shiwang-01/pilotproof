# PilotProof

**An AI agent that tells B2B founders whether their customer pilot actually worked, and shows the evidence.**

[**Try the live demo**](https://pilotproof.onrender.com) · no sign-up, four sample pilots ready to explore

> The demo runs on free hosting. If nobody has opened it for a while, the first page takes about a minute to wake up. Anything you save there is wiped when it goes back to sleep.

![The PilotProof home page: "Did they use it? Did it work? Will the buyer sign?" surrounded by call notes, a usage export and an email](docs/images/home.jpg)

## Watch the demo

[![Watch the PilotProof demo on YouTube](docs/images/video-thumb.jpg)](https://youtu.be/q76LHJkUnJI)

A 2.5-minute walkthrough of the whole product: starting a pilot, adding a week, the weekly review and decision day. [Watch it on YouTube](https://youtu.be/q76LHJkUnJI).

---

## The problem

You're a founder. A restaurant group has agreed to try your scheduling app for six weeks. If it goes well, they'll roll it out to every site and you get your first big contract.

Every Friday you reread call notes, dig through usage exports and write a status email. On a call, the head chef says *"Honestly, the whole team loves it."* You feel great.

But the export says something else: one site has days with no data at all, and usage at another has been sliding for two weeks. Nobody has actually asked the person who holds the budget yet. You only find out at the decision meeting, when it's too late to fix.

**Pilots rarely fail because the product is bad. They fail because nobody checked what people *said* against what the data *showed* while there was still time to act.**

## What PilotProof does

Every week, PilotProof reads the calls, emails and usage exports from the pilot. It checks them against what you and the customer agreed at the start, and asks three questions:

1. **Did they use it?**
2. **Did it work?**
3. **Will the buyer sign?**

Where the story and the numbers disagree, it puts them side by side, explains why it matters and suggests what to do. **You make every call and sign it.** Nothing goes to your customer until you do.

## How it works, step by step

### 1. Start a pilot: agree what success looks like

Paste your kickoff call notes. The agent drafts up to five success criteria, each tied to something the customer actually said, word for word. It breaks each one into its parts (the target, what counts, how often) and marks which parts the quote really covers.

If the customer never said "every week", PilotProof won't pretend they did. It asks you to confirm that part yourself before you lock the criteria.

![Drafted success criteria, each split into parts marked "In the quote" or "Not in the quote", with a box to confirm the missing parts](docs/images/start-criteria.jpg)

### 2. Add this week: drop in the files

Upload the week's usage export, call notes and emails. PilotProof checks the export has the columns you agreed on and that the dates belong to this week. Wrong files are caught before they can skew anything.

### 3. Weekly review: what they said vs. what the data shows

This is the heart of it. Each week gets a scorecard: one square per week for each question, coloured by how it's going.

| Colour | Meaning |
|---|---|
| 🟩 Green | On track: the data meets what was agreed |
| 🟧 Orange stripes | Unclear: some data is missing, so it can't be checked yet |
| 🟥 Red | At risk: the data falls short |
| ⬜ Empty | No evidence yet |

![A weekly review: the week strip, the scorecard and the start of the findings](docs/images/review-top.jpg)

Below the scorecard is each **finding**. On the left is what someone said, quoted exactly and linked to the line in the call notes. On the right is what the data shows, linked to the rows in the export.

In this example the head chef says the whole team loves it. The data shows 3 of 6 managers used it in week 3, and two days of data are missing. So the honest answer is "somewhere between 3 and 5", not a guess. The agent also points out the weakest part of its own argument: one manager was off sick that week.

![A finding: the champion's quote on the left, a bar chart of active managers with a hatched unknown range on the right, the agent's note and three choices below](docs/images/review-finding.jpg)

You decide each finding (ask for the missing data, keep it as unclear, or override it with a reason), choose what happens next, and sign the week. Only then does the customer update unlock.

### 4. Decision day: make the call

When the last week is signed, PilotProof builds a final scorecard across the whole pilot.

![Decision day for Roomready at Harbour Hotels: six signed weeks, a "Contradicted" verdict, and a scorecard of each agreed result week by week](docs/images/decide-top.jpg)

The agent recommends **roll out**, **extend** or **stop**, and says what would weaken its own recommendation. You choose, write your reason and sign. If you extend, you add 2 to 4 weeks and the decision date moves.

![The agent's recommendation and the founder's choices: roll out, extend or stop](docs/images/decide-call.jpg)

### All your pilots in one place

The pilots page shows which ones need you this week, using the same three-question colours. It's built to stay readable when you're running many pilots at once.

![The pilots list: five pilots with their verdicts, decision dates and a preview panel](docs/images/pilots.jpg)

It works on a phone too.

<p align="center"><img src="docs/images/phone-review.jpg" alt="The weekly review on a phone" width="300"></p>

## Try it in two minutes

Open the [live demo](https://pilotproof.onrender.com), or run it yourself (below). Then:

1. **See a finished pilot.** Go to Pilots, then **Roomready**, then *Open decision day*. The head of housekeeping says "the whole team uses it every shift" while usage dropped to 15 of 24. Pick an outcome, give a reason and sign. *Start this sample over* resets it.
2. **Do a weekly review.** Open **Relève** or **Quillnote**. Decide each finding, choose what happens next, and sign the week.
3. **Run your own pilot from scratch.** Click *Start a pilot*, then *Fill in a sample pilot*, and follow it through: criteria, week 1, review, sign, all the way to decision day. If you keep the sample notes unchanged, it's marked **Practice**, so you can use the sample files and sign weeks early. Change the notes and it becomes a real pilot that only lets you sign a week once it's over.

## Why you can trust it

An agent that judges a pilot has to be careful about what it claims. PilotProof follows a few firm rules:

- **The numbers come from code, not from the AI.** Every figure, flag and recommendation comes from fixed rules, so the same data always gives the same answer. The AI only drafts wording, and it's checked: every quote must match its source exactly, and every number it writes must exist in the computed results.
- **Missing data is never counted as zero.** Two missing days show as a range ("3–5 active"), and the verdict is *Unclear*, not *At risk*.
- **Agreement has to be on record.** A target the customer never said is labelled as a suggestion. The buyer only counts as agreed when it's in their own words in a call or email, and "Agreed in writing" needs an actual email. "Approved, but not until Q3" doesn't count.
- **Signed weeks can't be quietly changed.** Each signed week is fingerprinted with the exact files it was built from. Evidence that turns up late opens a linked follow-up instead of rewriting history.
- **It never sends anything for you.** Customer updates use only the computed numbers and your own words. *Mark as sent* just records that you sent it yourself.

## Free to run

- **Free AI models only.** It tries Google Gemini first, then Groq, then two smaller free models, then plain rules if everything is unavailable. Every call is logged with the model used, tokens and time.
- **Replay cache.** Real model answers are saved, so the demo works with no API keys, costs nothing and never hits a rate limit.
- **Simple stack.** Python (FastAPI) and SQLite on the server; plain HTML, CSS and JavaScript in the browser. No build step.

## Run it on your computer

You need Python 3.11 or newer.

```
pip install -r requirements.txt
python -m uvicorn app.main:app --port 8766
```

Open http://localhost:8766. No keys needed: the app replays saved answers from `data/cache/` and falls back to plain rules for anything new.

To use live AI models, copy `.env.example` to `.env` and add a free [Gemini](https://aistudio.google.com/apikey) or [Groq](https://console.groq.com/keys) key. Your `.env` stays on your machine.

Run the tests (Node is optional; three tests use it for the browser scripts):

```
python -m pytest -q tests
```

## What's inside

```
app/     The server: setup (criteria), intake (weekly files), ingest and metrics (the numbers),
         judge and pipeline (findings and recommendation), close (decision day),
         llm (model router and cache), store (SQLite)
web/     The pages: home, pilots, start a pilot, add a week, weekly review, decision day
data/    Four sample pilots, one practice pilot, and the saved model answers
tests/   113 tests, including every issue raised in outside code reviews
```

## Honest limits

- The sample pilots use made-up data. They're clearly labelled Sample.
- Checking whether a quote covers a criterion is done by matching words. It may ask you to confirm something the customer did say in different words. It's built to err on that side, never the other.
- The time it saves hasn't been measured yet against a founder doing the same review by hand.

---

Built by Shiwang Gupta for the HETIC *AI Agents for Founders* hackathon.
