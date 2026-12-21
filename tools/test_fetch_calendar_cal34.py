"""v2.0.34: Guatemala, Ukraine and Ghana calendar readers against saved real pages."""
import io
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
from pypdf import PdfReader  # noqa: E402
import fetch_calendar_gt as GT, fetch_calendar_ua as UA_, fetch_calendar_gh as GH  # noqa: E402

FX = os.path.join(HERE, "fixtures_cal34")
fails = 0


def check(ok, msg):
    global fails
    print(("PASS " if ok else "FAIL ") + msg)
    fails += 0 if ok else 1


def rd(n):
    return open(os.path.join(FX, n), encoding="utf-8").read()


ev, pr = GT.parse(rd("gt_calendar.html"))
d = [e["date"] for e in ev]
check(not pr, f"Guatemala parses cleanly {pr}")
check(d == ["2026-02-18", "2026-03-25", "2026-04-29", "2026-05-27", "2026-06-24",
            "2026-08-26", "2026-09-23", "2026-11-25"], "Guatemala: the eight 2026 sessions")
check(GT.parse("<html>nothing</html>")[1], "Guatemala: changed page is refused")

ev, pr = UA_.parse(rd("ua_schedule.html"))
d = [e["date"] for e in ev]
check(not pr, f"Ukraine parses cleanly {pr}")
check(len(d) == 8 and d[0] == "2026-01-29" and "2026-12-17" in d, f"Ukraine: eight 2026 board days {d}")
check(UA_.parse("<h3>2027</h3><table><tr><th>x</th></tr></table>")[1], "Ukraine: missing column is refused")

link = GH.pdf_link(rd("gh_mpc_2027.html"), 2027)
check(link and link.endswith("MPC-Meeting-Dates-2027-Calendar-update-1.pdf"), "Ghana: PDF link found")
t = PdfReader(open(os.path.join(FX, "gh2027.pdf"), "rb")).pages[0].extract_text()
ev, pr = GH.parse_pdf_text(t, 2027)
d = [e["date"] for e in ev]
check(not pr, f"Ghana parses cleanly {pr}")
check(d == ["2027-01-20", "2027-03-17", "2027-05-19", "2027-07-21", "2027-09-22", "2027-11-17"], "Ghana: six 2027 decisions")
check(GH.parse_pdf_text(t.replace("Wednesday, 20", "Thursday, 20"), 2027)[1], "Ghana: wrong weekday is refused")
check(GH.parse_pdf_text(t, 2028)[1], "Ghana: wrong-year PDF is refused")
for e in ev:
    check(e["concept"] == "rate_decision" and e["time"] is None, f"Ghana event shape {e['date']}") if e is ev[0] else None

sys.exit(1 if fails else 0)
