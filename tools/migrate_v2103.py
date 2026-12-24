#!/usr/bin/env python3
"""v2.1.3: calendar.html loads the IMF release calendars and lists the economies they add. Idempotent.

    python3 tools/migrate_v2103.py
"""
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NEW = {   # region -> economies the calendar did not list; colours are Compare's
    "Europe": ["North Macedonia", "Romania"],
    "North America": ["Costa Rica"],
    "Asia": ["Armenia", "Georgia", "Kazakhstan", "Mongolia", "Philippines", "Sri Lanka"],
    "Middle East": ["Jordan", "Saudi Arabia"],
    "South America": ["Paraguay", "Peru", "Uruguay"],
    "Africa": ["Egypt"],
}
BACK = ["Mexico", "Morocco", "Poland"]   # in a region and coloured already, but not listed since v1.9.49
SUB_OLD = '''      : "Scheduled release date, taken from the publishing agency's own calendar.",'''
SUB_NEW = '''      : /^dsbb\\.imf\\.org/.test(ev.source || "") ? "Scheduled release date, as given to the IMF by the country's own agencies. Dates can change."
      : "Scheduled release date, taken from the publishing agency's own calendar.",'''


def main():
    p = os.path.join(ROOT, "calendar.html")
    with open(p, encoding="utf-8", newline="") as f:
        old = t = f.read()
    with open(os.path.join(ROOT, "compare.html"), encoding="utf-8") as f:
        palette = dict((a or b, c) for a, b, c in re.findall(r'(?:"([^"]+)"|\b([A-Za-z]+)):"(#[0-9A-F]{6})"', re.search(r"var COUNTRY_COLOR = \{(.*?)\};", f.read()).group(1)))

    def once(a, b):
        nonlocal t
        assert t.count(a) == 1, f"calendar.html: expected once, found {t.count(a)}: {a[:70]}"
        t = t.replace(a, b)

    if '"data-calendar-dsbb.json"' not in t:
        once('"data-calendar-ua.json", "data-calendar-gh.json"\n', '"data-calendar-ua.json", "data-calendar-gh.json",\n  "data-calendar-dsbb.json"\n')
        new = BACK + [c for g in NEW.values() for c in g]
        once('"Guatemala", "Ukraine", "Ghana"].concat(ECB_MEMBERS);',
             '"Guatemala", "Ukraine", "Ghana",\n  // v2.1.3: dates from the release calendars countries give the IMF (fetch_calendar_dsbb.py)\n  '
             + ", ".join(json.dumps(c) for c in sorted(new)) + "].concat(ECB_MEMBERS);")
        for region, add in NEW.items():
            m = re.search(r'(\{name: "%s", countries: \[)([^\]]*)(\]\})' % region, t)
            have = json.loads("[" + m.group(2) + "]")
            t = t[:m.start()] + m.group(1) + ",".join(json.dumps(c) for c in have + [c for c in add if c not in have]) + m.group(3) + t[m.end():]
        m = re.search(r"var COUNTRY_COLOR = \{(.*?)\};", t)
        euro = json.loads("[" + re.search(r"var ECB_MEMBERS = \[(.*?)\]", t).group(1) + "]")
        more = [c for c in new + euro if not re.search(r'(?:^|[, ])"?%s"?:"#' % re.escape(c), m.group(1))]
        t = t[:m.end() - 2] + "".join(f', {json.dumps(c)}:"{palette[c]}"' for c in more) + t[m.end() - 2:]
        once(SUB_OLD, SUB_NEW)
        once("  // v1.9.49: Mexico (Banxico page moved, INEGI captcha) and Poland (NBP bot wall) moved here\n"
             "  // from COUNTRIES_WITH_DATA until the calendar workflow can drive a headless browser.\n", "")
    print("migrate_v2103: calendar.html " + ("changed" if t != old else "already done"))
    if t != old:
        with open(p, "w", encoding="utf-8", newline="") as f:
            f.write(t)


if __name__ == "__main__":
    main()
