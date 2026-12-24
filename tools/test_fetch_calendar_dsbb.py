#!/usr/bin/env python3
"""v2.1.3: the IMF release-calendar reader. Rows copied from the pages as they stood on 24 Dec 2026."""
import contextlib
import io
import json
import os
import re
import sys
import tempfile
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import fetch_calendar_dsbb as D  # noqa: E402

fails = n = 0
T, M = date(2026, 12, 24), ["Dec", "Jan", "Feb", "Mar"]


def check(got, want, what):
    global fails, n
    n += 1
    if got != want:
        fails += 1
        print(f"FAIL {what}\n  got  {got}\n  want {want}")


def dates(country, code, *cells, months=M, today=T):
    return [e["date"] for e in D.parse(country, {"months": months, "rows": [{"code": code, "cells": list(cells)}]}, today)[0]]


check(dates("US", "CPI00", "10 (Nov/26)", "13 (Dec/26)", "11 (Jan/27)", "10 (Feb/27)"), ["2027-01-13", "2027-02-11", "2027-03-10"], "US CPI, past date dropped")
check(dates("Greece", "UEM00", "04 (Q3/26)", "", "", "05 (Q4/26)"), ["2027-03-05"], "leading zero, empty months")
check(dates("Mexico", "CPI00", "9, 23 (Nov/30/26, Dec/15/26)", "7, 22 (Dec/31/26, Jan/15/27)", "9, 24 (Jan/31/27, Feb/15/27)", "9, 23 (Feb/28/27, Mar/15/27)"),
      ["2027-01-07", "2027-01-22", "2027-02-09", "2027-02-24", "2027-03-09", "2027-03-23"], "two releases a month")
check(dates("Italy", "CPI00", "", "5 (Dec/26)", "2 (Jan/27)", "2,31 (Feb/27, Mar/27)"), ["2027-01-05", "2027-02-02", "2027-03-02", "2027-03-31"], "no space after the comma")
check(dates("Finland", "NAG00", "", "", "26 (q4/26)", ""), [], "a single date on the month's last working day")
check(dates("Germany", "NAG00", "", "", "NLT 25 (Q4/26)", ""), [], "no later than")
check(dates("Singapore", "UEM00", "", "28-29 (Q4/26)", "", ""), [], "a range")
check(dates("Sri Lanka", "MET00", "31 (Nov/26)", "29 (Dec/26)", "26 (Jan/27)", "31 (Feb/27)"), [], "last working day every month")
check(dates("Jordan", "PPI00", "30 (Nov/26)", "31 (Dec/26)", "28 (Jan/27)", "31 (Feb/27)"), [], "last day every month, Friday and Saturday weekend")
check(dates("Uruguay", "MET00", "30 (Nov/26)", "29 (Dec/26)", "26 (Jan/27)", "30 (Feb/27)"), [], "thirty days after the period")
check(dates("Turkey", "CPI00", "7 (Nov/26)", "7 (Dec/26)", "7 (Jan/27)", "7 (Feb/27)"), [], "a date on a weekend")
check(dates("Jordan", "NAG00", "30 (Q3/26)", "", "", "31 (Q4/26)"), [], "Jordan's GDP: latest dates by its own notes")
check(dates("Georgia", "NAG00", "30 (Q3/26)", "", "", "31 (Q4/26)"), [], "Georgia's GDP: month ends only, left out")
check(dates("Belgium", "CPI00", "23 (Dec/26)", "28 (Jan/27)", "25 (Feb/27)", "30 (Mar/27)"), ["2027-01-28", "2027-02-25", "2027-03-30"], "Belgium's CPI, within its own month")
check(dates("Belgium", "CPI00", "28 (Jan/27)", "25 (Feb/27)", "30 (Mar/27)", "29 (Apr/27)", months=["Jan", "Feb", "Mar", "Apr"], today=date(2027, 1, 4)),
      ["2027-01-28", "2027-02-25", "2027-03-30", "2027-04-29"], "Belgium's CPI once December is gone")
check(dates("Germany", "UEM00", "", "5, 29 (Nov/26, Dec/26)", "26 (Jan/27)", "31 (Feb/27)"), ["2027-01-05", "2027-01-29", "2027-02-26", "2027-03-31"], "Germany's unemployment")
check(dates("France", "CPI00", "11 (Nov/25)", "15 (Dec/25)", "12 (Jan/26)", "12 (Feb/26)"), [], "a page nobody updated for a year")
check(dates("US", "CPI00", "13 (Dec/26)", "11 (Jan/27)", "10 (Feb/27)", "13 (Mar/27)"[:0], months=["Jan", "Feb", "Mar", "Apr"], today=date(2026, 12, 31)),
      ["2027-01-13", "2027-02-11", "2027-03-10"], "January first, read on 31 December")
try:
    dates("US", "CPI00", "1 (Nov/26)", "", "", "", months=["Dec", "Feb", "Mar", "Apr"])
    check("no error", "ValueError", "months out of order")
except ValueError:
    check(1, 1, "")
ev = D.parse("Netherlands", {"months": M, "rows": [{"code": "NAG00", "cells": ["", "", "16 (Q4/26)", ""]}]}, T)[0][0]
check((ev["name"], ev["source"], ev["concept"]), ("GDP (Q4 2026)", "dsbb.imf.org, release calendar supplied to the IMF by the Netherlands", "gdp"), "name and source")


def run(read, files):
    here = os.getcwd()
    with tempfile.TemporaryDirectory() as d:
        os.chdir(d)
        try:
            for f, evs in files.items():
                json.dump({"events": evs}, open(f, "w"))
            with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
                rc = D.main(read, T)
            return rc, json.load(open(D.OUT))["events"] if os.path.exists(D.OUT) else None
        finally:
            os.chdir(here)


us = {"months": M, "rows": [{"code": "CPI00", "cells": ["", "13 (Dec/26)", "", ""]}, {"code": "UEM00", "cells": ["", "8 (Dec/26)", "", ""]}]}
own = {"date": "2027-01-13", "country": "US", "concept": "cpi", "name": "x"}
rc, evs = run(lambda c: {"US": us, "France": "TimeoutError"}, {"data-calendar-us.json": [own], D.OUT: [
    {"date": "2027-01-15", "country": "France", "concept": "cpi", "name": "kept"}, {"date": "2026-12-01", "country": "France", "concept": "cpi", "name": "past"}]})
check((rc, [(e["country"], e["concept"], e["date"]) for e in evs]), (0, [("US", "jobs", "2027-01-08"), ("France", "cpi", "2027-01-15")]),
      "a national reader wins; a failed page keeps its last dates")
check(run(lambda c: {}, {D.OUT: [own]}), (1, [own]), "nothing read: the file is untouched")

cal = open(os.path.join(ROOT, "calendar.html"), encoding="utf-8").read()
listed = "".join(re.findall(r"var (?:ECB_MEMBERS|COUNTRIES_WITH_DATA) = \[(.*?)\]", cal, re.S))
regions = re.search(r"var REGION_GROUPS = \[(.*?)\n\];", cal, re.S).group(1)
colours = re.search(r"var COUNTRY_COLOR = \{(.*?)\};", cal, re.S).group(1)
for c in D.COUNTRIES:
    check((f'"{c}"' in listed, f'"{c}"' in regions, re.search(rf'(?:^|[,{{ ])"?{re.escape(c)}"?:\s*"#', colours) is not None), (True, True, True), f"{c}: listed, in a region and coloured in calendar.html")
check(D.OUT in cal, True, "calendar.html loads the file")
print(f"test_fetch_calendar_dsbb: {n} checks, {fails} failures")
sys.exit(1 if fails else 0)
