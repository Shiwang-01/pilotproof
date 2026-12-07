"""Weeks run Monday to Sunday (week 3 is 30 Nov to 6 Dec 2026).

Writes the synthetic usage and payroll exports for the Maison Lumière demo pilot.

The story it encodes (all fictional):
  week 1: all 6 managers build a schedule while learning (20-30 min each)
  week 2: Part-Dieu manager pd-2 is off sick, 5 of 6 build
  week 3: Croix-Rousse is closed on 30 Nov, and its export is missing 1-2 Dec.
          Observed: 3 confirmed active. The late file adds cr-1 building on 1 Dec, making 4.
"""
import csv
from datetime import date, timedelta
from pathlib import Path

HERE = Path(__file__).parent / "pilots" / "maison-lumiere" / "sources"
SITES = {"Vieux-Lyon": ["vl-1", "vl-2"], "Part-Dieu": ["pd-1", "pd-2"], "Croix-Rousse": ["cr-1", "cr-2"]}
SITE_OF = {m: s for s, ms in SITES.items() for m in ms}

# (manager, date) -> minutes spent building that week's schedule
BUILDS = {
    ("vl-1", "2026-11-16"): 22, ("vl-2", "2026-11-16"): 27, ("pd-1", "2026-11-17"): 25,
    ("pd-2", "2026-11-17"): 30, ("cr-1", "2026-11-18"): 24, ("cr-2", "2026-11-18"): 28,
    ("vl-1", "2026-11-23"): 15, ("vl-2", "2026-11-23"): 14, ("pd-1", "2026-11-24"): 18,
    ("cr-1", "2026-11-25"): 16, ("cr-2", "2026-11-25"): 17,
    ("vl-1", "2026-11-30"): 10, ("vl-2", "2026-11-30"): 12, ("pd-1", "2026-12-01"): 13,
}
LATE = {("cr-1", "2026-12-01"): 12}           # arrives after sign-off
MISSING = {("Croix-Rousse", "2026-12-01"), ("Croix-Rousse", "2026-12-02")}
CLOSED = {("Croix-Rousse", "2026-11-30")}


def days(start, end):
    d = date.fromisoformat(start)
    while d <= date.fromisoformat(end):
        yield d.isoformat()
        d += timedelta(days=1)


def row(m, d, builds):
    mins = builds.get((m, d))
    return {"date": d, "site": SITE_OF[m], "manager": m, "schedules_built": 1 if mins else 0, "build_minutes": mins or ""}


with open(HERE / "usage.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=["date", "site", "manager", "schedules_built", "build_minutes"])
    w.writeheader()
    for d in days("2026-11-16", "2026-12-06"):
        for m, s in SITE_OF.items():
            if (s, d) in MISSING or (s, d) in CLOSED:
                continue
            w.writerow(row(m, d, BUILDS))

with open(HERE.parent / "late" / "usage_croix-rousse_1-2dec.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=["date", "site", "manager", "schedules_built", "build_minutes"])
    w.writeheader()
    for d in ["2026-12-01", "2026-12-02"]:
        for m in SITES["Croix-Rousse"]:
            w.writerow(row(m, d, LATE))

with open(HERE / "payroll.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["week_start", "site", "overtime_hours"])
    for wk, split in {"2026-11-16": (44, 38, 36), "2026-11-23": (41, 37, 35), "2026-11-30": (40.4, 36, 34)}.items():
        for s, h in zip(SITES, split):
            w.writerow([wk, s, h])
print("wrote usage.csv, payroll.csv and the late Croix-Rousse file")
