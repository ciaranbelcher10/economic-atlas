"""v2.0.26 migration: cache-bust mobile.js and mobile.css together (house rule).

mobile.js gains the date each homepage "Latest:" item reached the site
("02/12 - France Unemployment 8.3% Oct 2026"); mobile.css styles it. Bumps
mobile.js?v=52 -> 53 and mobile.css?v=54 -> 55 on every page and in
generate_indicator_pages.py, so regenerated pages keep the new versions.

Run on deploy (idempotent; a second run prints "nothing to do"):
    python3 tools/migrate_v226.py
"""
import glob
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUMPS = [("mobile.js?v=52", "mobile.js?v=53"), ("mobile.css?v=54", "mobile.css?v=55")]


def main() -> int:
    files = set()
    for pat in ("*.html", "*/*.html", "*/*/*.html"):
        files.update(f for f in glob.glob(os.path.join(ROOT, pat)) if "node_modules" not in f)
    files.add(os.path.join(ROOT, "generate_indicator_pages.py"))
    changed = 0
    for f in sorted(files):
        s = open(f, encoding="utf-8").read()
        t = s
        for a, b in BUMPS:
            t = t.replace(a, b)
        if t != s:
            open(f, "w", encoding="utf-8").write(t)
            changed += 1
    print(f"migrate_v226: mobile.js v53 and mobile.css v55 in {changed} file(s)" if changed else "migrate_v226: nothing to do")
    return 0


if __name__ == "__main__":
    sys.exit(main())
