#!/usr/bin/env python3
"""v2.0.40: calendar readers put each date in its own year. Fixtures copy the wording of the live pages (24 Dec 2026)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import fetch_calendar_cl as CL  # noqa: E402
import fetch_calendar_jp as JP  # noqa: E402
import fetch_calendar_se as SE  # noqa: E402
import fetch_calendar_us as US  # noqa: E402

fails = n = 0


def check(got, want, what):
    global fails, n
    n += 1
    if got != want:
        fails += 1
        print(f"FAIL {what}\n  got  {got}\n  want {want}")


def days(ev):
    return [e["date"] for e in ev[0]]


row = "<tr><td>{}</td><td>Oct. 29 (Thurs.)</td></tr>"
jp = "<h2>2026</h2><table>" + "".join(row.format(x) for x in ("Oct. 28 (Wed.), 29 (Thurs.)", "Dec. 16 (Wed.), 17 (Thurs.)")) + \
     "</table><h2>2027</h2><table>" + "".join(row.format(x) for x in (
         "Jan. 21 (Thurs.), 22 (Fri.)", "Mar. 17 (Wed.), 18 (Thurs.)", "June 10 (Thurs.), 11 (Fri.)", "Sept. 21 (Tues.), 22 (Wed.)",
         "Dec. 16 (Thurs.), 17 (Fri.)")) + "</table>"
want = ["2026-10-28", "2026-12-16", "2027-01-21", "2027-03-17", "2027-06-10", "2027-09-21", "2027-12-16"]
check(days(JP.parse(jp, (2025, 2026, 2027))), want, "Japan, read in December 2026")
check(days(JP.parse(jp, (2026, 2027, 2028))), want, "Japan, the same page read in January 2027")
check(JP.parse("<td>Oct. 31 (Sat.), Nov. 1 (Sun.)</td>", (2026,))[0][0]["end_date"], "2026-11-01", "Japan, across a month end")
check(days(JP.parse("<td>Jan. 21 (Mon.), 22 (Tues.)</td>", (2025, 2026, 2027))), [], "Japan, weekdays that fit no year")

cl = ("<h3>Monetary Policy Meetings (MPM) 2026</h3><ul><li>January 26 and 27</li><li>March 24</li><li>December 15</li></ul>"
      "<h3>Monetary Policy Meetings (MPM) 2027</h3><ul><li>Monday, January 25 and Tuesday, January 26</li><li>Tuesday, March 30</li>"
      "<li>Monday, April 26 and Tuesday, April 27</li><li>Tuesday, December 14</li></ul>"
      "<h3>Monetary Policy Reports 2027</h3><ul><li>March 31</li></ul>")
check(days(CL.parse(cl)), ["2026-01-27", "2026-03-24", "2026-12-15", "2027-01-26", "2027-03-30", "2027-04-27", "2027-12-14"], "Chile, both years and layouts")
check(bool(CL.parse(cl.replace("Tuesday, March 30", "Friday, March 30"))[1]), True, "Chile, a weekday that does not fit is refused")

se = ("<li><span>4 May 2027</span><h3>Monetary policy meeting: Decision on monetary policy including the policy rate</h3> Tue 09:00</li>"
      "<li><span>5 May 2027</span><h3>Publication of monetary policy decision, including the policy rate, and the Monetary Policy Update</h3> Wed 09:30"
      "<p>The decision on the level of the policy rate will apply from 12 May 2027.</p></li>"
      "<li><span>23 Sept 2027</span><h3>Publication of monetary policy decision, including the policy rate, and the Monetary Policy Report</h3></li>"
      "<li><span>29 Sept 2027</span><h3>Publication of the minutes from the monetary policy meeting</h3></li>")
check(days(SE.parse(se)), ["2027-05-05", "2027-09-23"], "Sweden, the announcement and not the day the rate applies")

us = ('<h4><a>2027 FOMC Meetings</a></h4><div><strong>January</strong></div><div>26-27</div><div><strong>March</strong></div><div>16-17*</div>'
      '<div><strong>October</strong></div><div>26-27</div><h4><a>2026 FOMC Meetings</a></h4><div><strong>December</strong></div><div>8-9*</div>'
      '<p>Minutes: (Released December 30, 2026)</p><h4>2025 FOMC Meetings</h4><div><strong>Jan/Feb</strong></div><div>31-1</div>')
check(US.parse_fomc(us), ["2025-02-01", "2026-12-09", "2027-01-27", "2027-03-17", "2027-10-27"], "FOMC, every year on the page")
note = us.replace("<h4><a>2026 FOMC", "<p>The Committee also set a meeting for January 25-26, 2028.</p><h4><a>2026 FOMC")
check(note != us and US.parse_fomc(note), US.parse_fomc(us), "FOMC, a note about a later year's meeting is not read as this year's")
try:
    US.parse_fomc("<p>nothing here</p>")
    check("no error", "ValueError", "FOMC, an empty page is refused")
except ValueError:
    check(1, 1, "")
print(f"test_calendar_years: {n} checks, {fails} failures")
sys.exit(1 if fails else 0)
