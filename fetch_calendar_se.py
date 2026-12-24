"""Fetch upcoming Riksbank policy rate decisions and write data-calendar-se.json.

Run:  python3 fetch_calendar_se.py        (no key: the Riksbank's public calendar pages)

Each year has a page: this year's is /calendar/ and other years are /calendar/calendar-YYYY/.
The entry used is "5 May 2027 Publication of monetary policy decision, including the policy
rate, ... Wed 09:30": the day the decision is announced (v2.0.40). Until then the reader took
the date in "The decision on the level of the policy rate will apply from ...", which is the
day the rate takes effect, about a week later. Next year's page is best effort.
"""
from __future__ import annotations

import re
import sys
from datetime import date

import requests

from calendar_common import page_lines, run_single

OUT = "data-calendar-se.json"
BASE = "https://www.riksbank.se/en-gb/press-and-published/calendar/"
SRC = "riksbank.se/en-gb/press-and-published/calendar (official Riksbank calendar)"
MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
ENTRY_RE = re.compile(r"(\d{1,2})\s+([A-Za-z]{3,9})\.?\s+(\d{4})\s*(?:\|\s*)?Publication of (?:the )?monetary policy decision", re.I)


def parse(page: str) -> tuple[list[dict], list[str]]:
    days = set()
    problems = []
    for m in ENTRY_RE.finditer(" ".join(page_lines(page))):
        mon = m.group(2)[:3].lower()
        try:
            days.add(date(int(m.group(3)), MONTHS.index(mon) + 1, int(m.group(1))))
        except ValueError:
            problems.append(f"not a date: {m.group(0)!r}")
    per_year = {}
    for d in days:
        per_year[d.year] = per_year.get(d.year, 0) + 1
    problems += [f"{n} decisions in {y}; expected about 8" for y, n in per_year.items() if n > 12]
    return [{"date": d.isoformat(), "country": "Sweden", "concept": "rate_decision",
             "name": "Riksbank policy rate decision", "source": SRC, "time": "9:30am CET"}
            for d in sorted(days)], problems


def fetch_events(s, today: str) -> list[dict]:
    y, out, notes = int(today[:4]), [], []
    for url in (BASE, f"{BASE}calendar-{y}/", f"{BASE}calendar-{y + 1}/"):
        try:
            r = s.get(url, timeout=40)
            r.raise_for_status()
        except requests.RequestException as e:   # a year's own page may not exist yet
            notes.append(f"{url}: {e}")
            continue
        events, problems = parse(r.text)
        if problems:
            raise ValueError("; ".join(problems))
        out += events
    if not out:
        raise ValueError("no decision entries read; " + "; ".join(notes))
    return out


def main() -> int:
    return run_single(OUT, "Sweden", fetch_events, "Sweden")


if __name__ == "__main__":
    sys.exit(main())
