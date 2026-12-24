"""Fetch upcoming Bank of Japan policy meeting dates and write data-calendar-jp.json.

Run:  python3 fetch_calendar_jp.py        (no key: the Bank of Japan's public schedule page)

The page has one table per year, a row per meeting, e.g. "Jan. 21 (Thurs.), 22 (Fri.)", or
"Oct. 31 (Thurs.), Nov. 1 (Fri.)" across a month end. The rows carry no year, so the year is
the one in which both printed weekdays are right (v2.0.40). Until then every row was given
the current year, which dropped next year's meetings and would have shown this year's rows on
next year's dates after 1 January. A date keeps the same weekday in no two neighbouring years.
The decision comes on day 2, at no fixed time (the Bank's own practice).
"""
from __future__ import annotations

import re
import sys
from datetime import date

from calendar_common import page_lines, run_single

OUT = "data-calendar-jp.json"
URL = "https://www.boj.or.jp/en/mopo/mpmsche_minu/index.htm"
SRC = "boj.or.jp/en/mopo/mpmsche_minu"
MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
MEETING_RE = re.compile(r"\b([A-Za-z]{3,9})\.?\s+(\d{1,2})\s*\(([A-Za-z]{3,9})\.?\)\s*,\s*"
                        r"(?:([A-Za-z]{3,9})\.?\s+)?(\d{1,2})\s*\(([A-Za-z]{3,9})\.?\)")


def parse(page: str, years) -> tuple[list[dict], list[str]]:
    events, problems = [], []
    for m in MEETING_RE.finditer("\n".join(page_lines(page))):
        m1 = m.group(1)[:3].lower()
        m2 = (m.group(4) or m.group(1))[:3].lower()
        if m1 not in MONTHS or m2 not in MONTHS:
            continue
        hits = []
        for y in years:
            try:
                a = date(y, MONTHS.index(m1) + 1, int(m.group(2)))
                b = date(y, MONTHS.index(m2) + 1, int(m.group(5)))
            except ValueError:
                continue
            if (DAYS[a.weekday()] == m.group(3)[:3].lower() and DAYS[b.weekday()] == m.group(6)[:3].lower()
                    and (b - a).days == 1):
                hits.append((a, b))
        if len(hits) == 1:
            a, b = hits[0]
            events.append({"date": a.isoformat(), "end_date": b.isoformat(), "country": "Japan",
                           "concept": "rate_decision", "name": "BoJ Monetary Policy Meeting", "source": SRC,
                           "time": "No fixed time; decision expected on day 2"})
    if not events:
        problems.append("no meeting whose weekdays fit " + " or ".join(map(str, years)))
    return events, problems


def fetch_events(s, today: str) -> list[dict]:
    r = s.get(URL, timeout=40)
    r.raise_for_status()
    y = int(today[:4])
    events, problems = parse(r.text, (y - 1, y, y + 1))
    if problems:
        raise ValueError("; ".join(problems))
    return events


def main() -> int:
    return run_single(OUT, "Japan", fetch_events, "Japan")


if __name__ == "__main__":
    sys.exit(main())
