"""Fetch upcoming Central Bank of Chile monetary policy meetings and write data-calendar-cl.json.

Run:  python3 fetch_calendar_cl.py        (no key: the bank's public calendar page)

The page has a "Monetary Policy Meetings (MPM) YYYY" list per year. A meeting is one day or
two; the last day is the decision. Two layouts are read (v2.0.40): "April 27 and 28" (2026) and
"Monday, April 26 and Tuesday, April 27" (2027). Until then only the first year on the page
was read. Where weekdays are printed they must fit the date.
"""
from __future__ import annotations

import re
import sys
from datetime import date

from calendar_common import page_lines, run_single

OUT = "data-calendar-cl.json"
URL = "https://www.bcentral.cl/en/news-and-publications/press/monetary-and-financial-policy-calendar"
SRC = "bcentral.cl/en/news-and-publications/press/monetary-and-financial-policy-calendar"
MONTHS = ["january", "february", "march", "april", "may", "june",
          "july", "august", "september", "october", "november", "december"]
DAYS = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]
MON, DAY = "|".join(MONTHS), "|".join(DAYS)
HEAD_RE = re.compile(r"Monetary Policy Meetings? \(MPM\)\s+(\d{4})", re.I)
END_RE = re.compile(r"\(MPM\) Minutes|Minutes of|Monetary Policy Reports?|Financial (?:Policy|Stability)", re.I)
MEETING_RE = re.compile(rf"(?:({DAY}),?\s+)?({MON})\s+(\d{{1,2}})\b"
                        rf"(?:\s+and\s+(?:({DAY}),?\s+)?(?:({MON})\s+)?(\d{{1,2}})\b)?", re.I)


def parse(page: str) -> tuple[list[dict], list[str]]:
    text = " \n ".join(page_lines(page))
    heads, days, problems = list(HEAD_RE.finditer(text)), set(), []
    if not heads:
        return [], ["no 'Monetary Policy Meetings (MPM) YYYY' heading (changed page?)"]
    for i, h in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(text)
        stop = END_RE.search(text, h.end(), end)
        found = 0
        for m in MEETING_RE.finditer(text, h.end(), stop.start() if stop else min(end, h.end() + 2000)):
            two = m.group(6) is not None
            wd, mon, dd = ((m.group(4), m.group(5) or m.group(2), m.group(6)) if two else m.group(1, 2, 3))
            try:
                d = date(int(h.group(1)), MONTHS.index(mon.lower()) + 1, int(dd))
            except ValueError:
                problems.append(f"not a date: {m.group(0)!r} {h.group(1)}")
                continue
            if wd and DAYS[d.weekday()] != wd.lower():
                problems.append(f"{m.group(0)!r} is not a {wd} in {h.group(1)}")
                continue
            days.add(d)
            found += 1
        if found > 12:
            problems.append(f"{found} meetings in {h.group(1)}; expected 8")
    if not days:
        problems.append("no meeting dates under the headings")
    return [{"date": d.isoformat(), "country": "Chile", "concept": "rate_decision",
             "name": "Central Bank of Chile monetary policy meeting", "source": SRC, "time": None}
            for d in sorted(days)], problems


def fetch_events(s, today: str) -> list[dict]:
    r = s.get(URL, timeout=40)
    r.raise_for_status()
    events, problems = parse(r.text)
    if problems:
        raise ValueError("; ".join(problems))
    return events


def main() -> int:
    return run_single(OUT, "Chile", fetch_events, "Chile")


if __name__ == "__main__":
    sys.exit(main())
