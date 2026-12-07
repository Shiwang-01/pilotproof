"""Writes two more synthetic demo pilots, in other industries, so PilotProof is not a restaurant tool.

quillnote-riverside  Healthcare. AI visit notes at a two-clinic family practice.
                     The medical director says everyone uses it; complete data says 3 of 8 doctors.
                     A real miss, not a gap. No patient data anywhere: only counts and minutes.
shipcheck-northwind  Software. AI code review at a payments company.
                     Every goal is met and the budget owner agrees in writing. The agent says so.

All names, companies and numbers are fictional. Weeks run Monday to Sunday; week 3 is 30 Nov to 6 Dec 2026.
"""
import csv
import json
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).parent / "pilots"
WEEKS = [{"n": 1, "start": "2026-11-16", "end": "2026-11-22"},
         {"n": 2, "start": "2026-11-23", "end": "2026-11-29"},
         {"n": 3, "start": "2026-11-30", "end": "2026-12-06"}]


def days(start="2026-11-16", end="2026-12-06"):
    d = date.fromisoformat(start)
    while d <= date.fromisoformat(end):
        yield d
        d += timedelta(days=1)


def week_of(d):
    return next(w["n"] for w in WEEKS if w["start"] <= d.isoformat() <= w["end"])


def write(pid, pilot, texts, csvs):
    base = ROOT / pid
    (base / "sources").mkdir(parents=True, exist_ok=True)
    (base / "pilot.json").write_text(json.dumps(pilot, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    for name, body in texts.items():
        (base / "sources" / name).write_bytes(body.strip("\n").encode("utf-8") + b"\n")
    for name, (header, rows) in csvs.items():
        with open(base / "sources" / name, "w", newline="", encoding="utf-8") as f:
            w = csv.writer(f)
            w.writerow(header)
            w.writerows(rows)


# ---------------------------------------------------------------- healthcare
CLINICS = {"Elm Street": ["dr-1", "dr-2", "dr-3", "dr-4"], "Harbor": ["dr-5", "dr-6", "dr-7", "dr-8"]}
# who wrote at least one note that week. Harbor drops after the records-system update on 24 Nov.
ACTIVE = {1: {"dr-1", "dr-2", "dr-3", "dr-4", "dr-5", "dr-6", "dr-7"},
          2: {"dr-1", "dr-2", "dr-3", "dr-4", "dr-5"},
          3: {"dr-1", "dr-2", "dr-3"}}
rows = []
for d in days():
    wk, weekday = week_of(d), d.weekday() < 5
    for clinic, docs in CLINICS.items():
        for i, doc in enumerate(docs):
            on = weekday and doc in ACTIVE[wk] and not (wk == 2 and doc == "dr-5" and d.isoformat() > "2026-11-23")
            notes = (6 + (i + d.day) % 5) if on else 0
            minutes = round(3.1 + ((i * 7 + d.day) % 9) / 10, 1) if on else ""
            rows.append([d.isoformat(), clinic, doc, notes, minutes])

write("quillnote-riverside", {
    "id": "quillnote-riverside", "industry": "Healthcare", "startup": "Quillnote", "partner": "Riverside Family Practice",
    "title": "Quillnote at Riverside Family Practice",
    "summary": "Six-week pilot of AI visit notes for the eight doctors of a two-clinic family practice in Boston.",
    "card": {"label": "Family practice · AI visit notes",
             "story": "The medical director says every doctor is on it. The usage data is complete, and it says three of eight.",
             "teaches": "When praise and complete data disagree, that is a real miss. The agent says so and won't recommend rollout."},
    "ends": "2027-01-08", "founder": "Maya Chen",
    "champion": {"name": "Priya Shah", "role": "medical director", "site": "Elm Street"},
    "budget_owner": {"name": "Tom Reyes", "role": "practice administrator"},
    "locked": {"date": "2026-11-13", "by": ["Maya Chen", "Priya Shah"]},
    "vocab": {"person": "doctor", "people": "doctors", "site": "clinic", "sites": "clinics", "action": "wrote a note"},
    "usage": {"file": "usage.csv", "user": "doctor", "count": "notes_created", "site": "clinic"},
    "sites": CLINICS, "closures": [], "weeks": WEEKS,
    "criteria": [
        {"id": "c1", "proof": "used", "kind": "active_weekly", "short": "Doctors using it",
         "text": "At least 6 of the 8 doctors use it every week", "threshold": 6,
         "keywords": ["everyone's on it", "don't see much of", "gone back to typing"],
         "meta": "Active means writing at least one note with it that week. Source: usage export."},
        {"id": "c2", "proof": "worked", "kind": "median_below", "short": "Time per note",
         "text": "A visit note takes under 5 minutes to finish", "column": "note_minutes", "threshold": 5, "unit": "min",
         "keywords": ["minutes per note", "saves me"],
         "meta": "Baseline about 12 minutes. Source: in-app timer."},
        {"id": "c3", "proof": "worked", "kind": "pct_change_below", "short": "After-hours charting",
         "text": "After-hours charting down 30% against the October baseline", "column": "after_hours", "site_column": "clinic",
         "baseline": 60.0, "threshold": -30, "keywords": ["after hours", "evenings"],
         "meta": "Hours of charting after 6 pm, both clinics. Source: records-system audit log."},
        {"id": "c4", "proof": "approved", "kind": "approval", "short": "Budget approval",
         "text": "The practice administrator agrees budget for all doctors by week 6", "person": "Tom Reyes", "due_week": 6,
         "meta": "Source: calls and email."}]},
    {"call_2026-11-13_kickoff.txt": """
# Kickoff call, pilot scope and success criteria
# Friday 13 November 2026, 12:30 to 13:05
# Participants: Maya Chen (Quillnote), Priya Shah (Riverside Family Practice)
Maya: Thanks for taking this on. Can we agree what success looks like before we start?
Priya: Sure. Right now a visit note takes our doctors about twelve minutes.
Maya: Would under five minutes per note be a fair target?
Priya: Under five would be wonderful.
Maya: How many of the eight doctors need to use it every week for you to call it a success?
Priya: Six of eight. Two of the Harbor doctors are sceptical of anything new.
Maya: You mentioned evenings spent charting.
Priya: In October we logged about sixty hours a week of charting after hours, across both clinics.
Maya: What reduction would matter?
Priya: Thirty percent would change how people feel about the job.
Maya: Who decides on buying it for everyone?
Priya: Tom Reyes, our practice administrator. He holds the budget.
""",
     "email_2026-11-30_tom-reyes.txt": """
# Email from Tom Reyes to Maya Chen
# Monday 30 November 2026, 09:12
# Subject: Re: Quillnote pilot, budget
From: Tom Reyes
Hi Maya,
Thanks for the update. I'd want to see most of the doctors using it before I can commit budget for all of them.
Let's talk once the pilot numbers are in.
Tom
""",
     "email_2026-12-01_ben-carter.txt": """
# Email from Ben Carter to Maya Chen
# Tuesday 1 December 2026, 19:48
# Subject: Notes not pasting into the chart
From: Ben Carter
Hi Maya,
Since the records system update on 24 November, the notes don't paste into the chart anymore.
Most of us at Harbor have gone back to typing until that's fixed.
Ben
""",
     "call_2026-12-03_priya-shah.txt": """
# Call with Priya Shah, medical director, Elm Street
# Thursday 3 December 2026, 13:00 to 13:20
# Participants: Maya Chen (Quillnote), Priya Shah (Riverside Family Practice)
Maya: How are the doctors finding it this week?
Priya: Everyone's on it now, it saves me an hour a day.
Maya: That's great to hear. And at Harbor?
Priya: Harbor I don't see much of, honestly. I'm at Elm Street most days.
Maya: Could Tom join a call before the pilot ends?
Priya: He wants to see the numbers first.
Maya: Understood. I'll send the week 3 numbers on Monday.
"""},
    {"usage.csv": (["date", "clinic", "doctor", "notes_created", "note_minutes"], rows),
     "after_hours.csv": (["week_start", "clinic", "after_hours"],
                         [["2026-11-16", "Elm Street", 22], ["2026-11-16", "Harbor", 26],
                          ["2026-11-23", "Elm Street", 21], ["2026-11-23", "Harbor", 30],
                          ["2026-11-30", "Elm Street", 20], ["2026-11-30", "Harbor", 32]])})

# ---------------------------------------------------------------- software
TEAMS = {"Payments API": ["eng-1", "eng-2", "eng-3", "eng-4"], "Mobile": ["eng-5", "eng-6", "eng-7", "eng-8"],
         "Platform": ["eng-9", "eng-10", "eng-11", "eng-12"]}
QUIET = {1: {"eng-10", "eng-11", "eng-12"}, 2: {"eng-11", "eng-12"}, 3: {"eng-11", "eng-12"}}   # prefer reviewing by hand
rows = []
for d in days():
    wk, weekday = week_of(d), d.weekday() < 5
    for team, engs in TEAMS.items():
        for i, e in enumerate(engs):
            on = weekday and e not in QUIET[wk]
            runs = (1 + (i + d.day) % 4) if on else 0
            hours = round(2.0 + ((i * 5 + d.day) % 12) / 10, 1) if on else ""
            rows.append([d.isoformat(), team, e, runs, hours])

write("shipcheck-northwind", {
    "id": "shipcheck-northwind", "industry": "Software", "startup": "Shipcheck", "partner": "Northwind Payments",
    "title": "Shipcheck at Northwind Payments",
    "summary": "Six-week pilot of AI code review with twelve engineers across three teams at a payments company in London.",
    "card": {"label": "Payments company · AI code review",
             "story": "Usage, speed and bug numbers all hit their targets, and the budget owner approves in writing.",
             "teaches": "The agent isn't a pessimist. When every goal is backed by a source, it says so and leaves rollout to you."},
    "ends": "2027-01-08", "founder": "Leo Martins",
    "champion": {"name": "Sam Patel", "role": "engineering manager", "site": "Payments API"},
    "budget_owner": {"name": "Dana Okafor", "role": "VP of engineering"},
    "locked": {"date": "2026-11-13", "by": ["Leo Martins", "Sam Patel"]},
    "vocab": {"person": "engineer", "people": "engineers", "site": "team", "sites": "teams", "action": "ran a review"},
    "usage": {"file": "usage.csv", "user": "engineer", "count": "reviews_run", "site": "team"},
    "sites": TEAMS, "closures": [], "weeks": WEEKS,
    "criteria": [
        {"id": "c1", "proof": "used", "kind": "active_weekly", "short": "Engineers using it",
         "text": "At least 8 of the 12 engineers use it every week", "threshold": 8,
         "keywords": ["really likes it", "prefer reviewing by hand"],
         "meta": "Active means running at least one review with it that week. Source: usage export."},
        {"id": "c2", "proof": "worked", "kind": "median_below", "short": "Time to first review",
         "text": "Pull requests get a first review in under 4 hours", "column": "review_hours", "threshold": 4, "unit": "hours",
         "keywords": ["hours", "faster"],
         "meta": "Baseline about 9 hours. Source: code host export."},
        {"id": "c3", "proof": "worked", "kind": "pct_change_below", "short": "Bugs reaching production",
         "text": "Bugs reaching production down 20% against the Q3 baseline", "column": "prod_bugs", "site_column": "team",
         "baseline": 10.0, "threshold": -20, "keywords": ["bugs"],
         "meta": "Bugs per week traced to a merged pull request. Source: incident tracker."},
        {"id": "c4", "proof": "approved", "kind": "approval", "short": "Budget approval",
         "text": "The VP of engineering agrees rollout terms by week 6", "person": "Dana Okafor", "due_week": 6,
         "meta": "Source: calls and email."}]},
    {"call_2026-11-13_kickoff.txt": """
# Kickoff call, pilot scope and success criteria
# Friday 13 November 2026, 16:00 to 16:30
# Participants: Leo Martins (Shipcheck), Sam Patel (Northwind Payments)
Leo: Before we start, can we agree what success looks like?
Sam: Sure. A pull request waits about nine hours for its first review today.
Leo: Would under four hours be a fair target?
Sam: Under four hours would be a big deal for us.
Leo: How many of the twelve engineers need to use it each week?
Sam: Eight of twelve. Platform will be the hardest to convince.
Leo: And quality?
Sam: In Q3 we had about ten bugs a week reach production. Twenty percent fewer would justify the cost.
Leo: Who signs off on a rollout?
Sam: Dana Okafor, our VP of engineering. She'll want a security review first.
""",
     "call_2026-12-03_sam-patel.txt": """
# Call with Sam Patel, engineering manager, Payments API
# Thursday 3 December 2026, 15:00 to 15:20
# Participants: Leo Martins (Shipcheck), Sam Patel (Northwind Payments)
Leo: How did this week go?
Sam: The team really likes it. A couple of people on Platform still prefer reviewing by hand, which is fine.
Leo: Any problems we should know about?
Sam: One false alarm on a config change, nothing serious.
Leo: Has Dana had a chance to look at the security review?
Sam: She has, she's emailing you today.
""",
     "email_2026-12-03_dana-okafor.txt": """
# Email from Dana Okafor to Leo Martins
# Thursday 3 December 2026, 17:41
# Subject: Shipcheck rollout
From: Dana Okafor
Hi Leo,
The security review passed with no open issues.
I approve rollout to all 40 engineers at the quoted price, starting in January, subject to the final week's numbers holding.
Dana
"""},
    {"usage.csv": (["date", "team", "engineer", "reviews_run", "review_hours"], rows),
     "prod_bugs.csv": (["week_start", "team", "prod_bugs"],
                       [["2026-11-16", "Payments API", 3], ["2026-11-16", "Mobile", 3], ["2026-11-16", "Platform", 3],
                        ["2026-11-23", "Payments API", 3], ["2026-11-23", "Mobile", 2], ["2026-11-23", "Platform", 3],
                        ["2026-11-30", "Payments API", 2], ["2026-11-30", "Mobile", 2], ["2026-11-30", "Platform", 3]])})
print("wrote quillnote-riverside and shipcheck-northwind")
