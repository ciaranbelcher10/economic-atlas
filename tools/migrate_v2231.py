"""v2.0.23.1 migration: remove every personal reference added by v2.0.23.

By decision (2 Dec 2026) the site carries no personal name or
credentials. On every page (about 1,200) this removes:
  - the footer line "Built by ... economist." and its "About the author" button;
  - on about.html: the "Who builds it" section (#author) and the Person JSON-LD;
  - on index.html: the "founder" Person in the Organization node.
generate_indicator_pages.py and tools/migrate_v223.py ship without them, so
neither the hourly regeneration nor a re-run of migrate_v223 adds them back.

Run on deploy (idempotent; a second run prints "nothing to do"):
    python3 tools/migrate_v2231.py
"""
from __future__ import annotations

import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FOOT = re.compile(r' ?<p class="foot-author"[^>]*>[^<]*(?:<a [^>]*href="(?:\.\./)?about#author"[^>]*>[^<]*</a>)?</p>\n')
SECTION = re.compile(r'<section class="panel ind-panel doc-sec" id="author">\n<h2>Who builds it</h2>\n.*?</section>\n', re.S)
PERSON = re.compile(r'<script type="application/ld\+json">\n\{\n "@context": "https://schema.org",\n "@type": "Person".*?</script>\n', re.S)
FOUNDER = re.compile(r',\n      "founder": \{"@id": "https://theeconomicatlas\.com/about#author", "@type": "Person", "name": "[^"]*"\}')


def clean(rel: str, s: str) -> str:
    s = FOOT.sub("", s)
    if rel == "about.html":
        s = SECTION.sub("", s)
        s = PERSON.sub("", s)
    if rel == "index.html":
        s = FOUNDER.sub("", s)
    return s


def main() -> int:
    files = set()
    for pat in ("*.html", "*/*.html", "*/*/*.html"):
        files.update(f for f in glob.glob(os.path.join(ROOT, pat)) if "node_modules" not in f)
    changed = 0
    for f in sorted(files):
        rel = os.path.relpath(f, ROOT).replace(os.sep, "/")
        s = open(f, encoding="utf-8").read()
        t = clean(rel, s)
        if t != s:
            for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', t, re.S):
                json.loads(b)
            open(f, "w", encoding="utf-8").write(t)
            changed += 1
    print(f"migrate_v2231: personal references removed from {changed} file(s)" if changed else "migrate_v2231: nothing to do")
    return 0


if __name__ == "__main__":
    sys.exit(main())
