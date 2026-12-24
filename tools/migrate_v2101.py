#!/usr/bin/env python3
"""v2.1.1: the page edits of this release. Idempotent; safe on whatever main holds.

    python3 tools/migrate_v2101.py

- Country Breakdowns menu: laid out again on every page and in the generator (tools/nav_split.py).
- style.css 68 -> 69.
- US calendar: removes the false FOMC decision on 26 January 2027 (the meeting ends on the 27th).
"""
import glob
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import nav_split  # noqa: E402


def main():
    n = {"menu": 0, "css": 0, "calendar": 0}
    paths = [os.path.join(ROOT, "generate_indicator_pages.py")]
    for d in ("", "indicators", "rankings"):
        paths += sorted(glob.glob(os.path.join(ROOT, d, "*.html")))
    for p in paths:
        with open(p, encoding="utf-8", newline="") as f:
            old = f.read()
        t = nav_split.layout(old)
        n["menu"] += t != old
        if "style.css?v=68" in t:
            t = t.replace("style.css?v=68", "style.css?v=69")
            n["css"] += 1
        if t != old:
            with open(p, "w", encoding="utf-8", newline="") as f:
                f.write(t)

    p = os.path.join(ROOT, "data-calendar-us.json")
    with open(p, encoding="utf-8") as f:
        raw = f.read()
    cal = json.loads(raw)
    fomc = {e["date"] for e in cal["events"] if e.get("concept") == "fomc"}
    if {"2027-01-26", "2027-01-27"} <= fomc:
        keep = [e for e in cal["events"] if not (e.get("concept") == "fomc" and e["date"] == "2027-01-26")]
        n["calendar"] = len(cal["events"]) - len(keep)
        cal["events"] = keep
        with open(p, "w", encoding="utf-8") as f:
            f.write(json.dumps(cal, indent=2 if raw.startswith("{\n") else None, ensure_ascii=raw.isascii()) + ("\n" if raw.endswith("\n") else ""))
    print("migrate_v2101: changes:", n)


if __name__ == "__main__":
    main()
