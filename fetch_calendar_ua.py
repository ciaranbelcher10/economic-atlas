"""NBU (Ukraine) Board monetary policy meetings -> data-calendar-ua.json.

v2.0.34, new. The schedule page has one table per year, each under an <h3>YEAR</h3>.
The column "Meeting of the NBU Board on Monetary Policy" is the decision day (the rate
is published at 14:00 Kyiv time that day), written "29 January".
"""
from __future__ import annotations

import html
import re
import sys
from datetime import date

import requests

from calendar_common import UA
from fetch_calendar_cal34_common import check, event, write

URL = "https://bank.gov.ua/en/monetary/schedule"
OUT = "data-calendar-ua.json"
NAME = "NBU key policy rate decision"
SRC = "bank.gov.ua Schedule of Meetings and Key Publications on Monetary Policy"
COL = "Meeting of the NBU Board on Monetary Policy"
MON = ["", "January", "February", "March", "April", "May", "June", "July", "August",
       "September", "October", "November", "December"]


def cell(c: str) -> str:
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c)).replace("\xa0", " ")).strip()


def parse(markup: str) -> tuple[list[dict], list[str]]:
    blocks = re.findall(r"<h3[^>]*>\s*(20\d\d)\s*</h3>\s*(<table[\s\S]*?</table>)", markup, re.I)
    if not blocks:
        return [], ["no year heading followed by a table (changed page?)"]
    events, problems = [], []
    for year, t in blocks:
        cols = [cell(c) for c in re.findall(r"<th[^>]*>([\s\S]*?)</th>", t, re.I)]
        if COL not in cols:
            problems.append(f"{year}: no '{COL}' column")
            continue
        k = cols.index(COL)
        for row in re.findall(r"<tr[^>]*>([\s\S]*?)</tr>", t, re.I):
            tds = [cell(c) for c in re.findall(r"<td[^>]*>([\s\S]*?)</td>", row, re.I)]
            if len(tds) <= k or not tds[k]:
                continue
            m = re.fullmatch(r"(\d{1,2}) (" + "|".join(MON[1:]) + r")", tds[k])
            if not m:
                problems.append(f"{year}: board cell not read: {tds[k]!r}")
                continue
            events.append(event(date(int(year), MON.index(m.group(2)), int(m.group(1))), "Ukraine", NAME, SRC))
    events.sort(key=lambda e: e["date"])
    return events, problems + check(events, 10)


def fetch():
    r = requests.get(URL, headers=UA, timeout=40)
    r.raise_for_status()
    return parse(r.content.decode("utf-8", "replace"))


if __name__ == "__main__":
    sys.exit(write(OUT, "Ukraine", "NBU", fetch))
