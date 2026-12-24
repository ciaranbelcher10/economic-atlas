#!/usr/bin/env python3
"""v2.1.1: the Country Breakdowns menu keeps to its two rows of six columns on every page."""
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import nav_split as N  # noqa: E402

fails = n = 0


def check(ok, what):
    global fails, n
    n += 1
    if not ok:
        fails += 1
        print("FAIL", what)


def panel(t):
    a = t.index(N.PANEL)
    return t[a:t.index("</div>\n </div>\n", a) + len("</div>")]


seen = set()
for p in ["generate_indicator_pages.py"] + sorted(glob.glob(os.path.join(ROOT, "*.html"))) + sorted(glob.glob(os.path.join(ROOT, "rankings", "*.html"))):
    with open(os.path.join(ROOT, p), encoding="utf-8") as f:
        t = f.read()
    if N.PANEL not in t:
        continue
    name = os.path.relpath(os.path.join(ROOT, p), ROOT)
    check(N.layout(t) == t, f"{name}: the menu is not laid out by nav_split")
    check(sorted(re.findall(N.LINK, panel(N.merge(t)))) == sorted(re.findall(N.LINK, panel(t))), f"{name}: links lost")
    seen.add(re.sub(r' class="[^"]*"(?=>[^<]*</a>)|\.\./', "", panel(t)))
check(len(seen) == 1, f"{len(seen)} different menus across the site")

rows, regions, last = {"": 0, "dlow": 0, "dend": 0}, {}, None
for cls, body in re.findall(r'<div class="dcol([^"]*)">(.*?)</div>', seen.pop(), re.S):
    head = re.search(r'dhead">([^<]+)', body)
    check(bool(head) != ("dcont" in cls), "a region's first column has the heading, the others do not")
    last = head.group(1) if head else last
    regions.setdefault(last, []).append(re.findall(r">([^<]+)</a>", body))
    rows["dend" if "dend" in cls else "dlow" if "dlow" in cls else ""] += 1
check(rows == {"": 6, "dlow": 5, "dend": 2}, f"columns per row: {rows}")
for r, cols in regions.items():
    names = [x for c in cols for x in c]
    check(names == sorted(names, key=str.lower), f"{r} is not alphabetical")
check(sum(len(c) for cols in regions.values() for c in cols) >= 100, "at least 100 economies")
check(max(len(c) for cols in regions.values() for c in cols) <= 12, "no column is longer than 12: give the region another column")
print(f"test_nav_layout: {n} checks, {fails} failures")
sys.exit(1 if fails else 0)
