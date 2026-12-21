"""Bank of Ghana MPC decisions -> data-calendar-gh.json.

v2.0.34, new. The Bank posts each year's calendar as a news item ("MPC Meeting Dates
for 2027") linking a one-page PDF. Its rows read "January 18 - 20 Wednesday, 20": the
meeting days, then the press-release day, which is the decision announcement. The
reader checks the named weekday against the date.
"""
from __future__ import annotations

import io
import re
import sys
from datetime import date, datetime, timezone

import requests
from pypdf import PdfReader

from calendar_common import UA
from fetch_calendar_cal34_common import check, event, write

NEWS = "https://www.bog.gov.gh/news/mpc-meeting-dates-for-{y}/"
OUT = "data-calendar-gh.json"
NAME = "Bank of Ghana MPC policy rate decision"
SRC = "bog.gov.gh MPC Meeting Dates calendar"
MON = ["", "January", "February", "March", "April", "May", "June", "July", "August",
       "September", "October", "November", "December"]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def pdf_link(markup: str, year: int) -> str | None:
    links = re.findall(r'href="(https://www\.bog\.gov\.gh/wp-content/uploads/[^"]*MPC-Meeting-Dates-%d[^"]*\.pdf)"' % year, markup, re.I)
    return links[-1] if links else None


def parse_pdf_text(t: str, year: int) -> tuple[list[dict], list[str]]:
    if f"{year} CALENDAR" not in t.upper():
        return [], [f"PDF does not say '{year} CALENDAR'"]
    events, problems = [], []
    rows = re.findall(r"(" + "|".join(MON[1:]) + r")\s+(\d{1,2})\s*-\s*(\d{1,2})\s+(" + "|".join(DAYS) + r"),\s*(\d{1,2})", t)
    for mon, d1, d2, wd, dr in rows:
        try:
            day = date(year, MON.index(mon), int(dr))
        except ValueError:
            problems.append(f"impossible date {mon} {dr}")
            continue
        if DAYS[day.weekday()] != wd:
            problems.append(f"{day} is not a {wd}")
            continue
        if not int(d1) <= int(dr) <= int(d2):
            problems.append(f"{mon} release day {dr} outside meeting {d1}-{d2}")
            continue
        events.append(event(day, "Ghana", NAME, SRC))
    lines = len(re.findall(r"^(?:" + "|".join(MON[1:]) + r")\b", t, re.M))
    if lines != len(rows):
        problems.append(f"{lines} month rows but {len(rows)} read")
    return events, problems + check(events, 8)


def fetch():
    this_year = datetime.now(timezone.utc).year
    events, problems, got = [], [], 0
    for y in (this_year, this_year + 1):
        r = requests.get(NEWS.format(y=y), headers=UA, timeout=40)
        if r.status_code == 404:
            continue
        r.raise_for_status()
        link = pdf_link(r.content.decode("utf-8", "replace"), y)
        if not link:
            problems.append(f"{y}: no calendar PDF link on the news page")
            continue
        p = requests.get(link, headers=UA, timeout=60)
        p.raise_for_status()
        t = "\n".join(pg.extract_text() or "" for pg in PdfReader(io.BytesIO(p.content)).pages)
        ev, pr = parse_pdf_text(t, y)
        events += ev
        problems += [f"{y}: {x}" for x in pr]
        got += 1
    if not got:
        problems.append("no calendar page for this year or next")
    return events, problems


if __name__ == "__main__":
    sys.exit(write(OUT, "Ghana", "BoG", fetch))
