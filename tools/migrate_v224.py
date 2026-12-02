"""v2.0.24 migration: complete the homepage DataCatalog Datasets for Google.

Search Console (Data sets, 2 Dec 2026) reported the 62 Datasets in
index.html's DataCatalog as invalid for a missing 'creator' (critical) and
missing 'license' (warning). Each gets the same creator and licence every
other Dataset on the site already carries (the country and indicator pages):
creator The Economic Atlas, licence https://theeconomicatlas.com/terms.
compare.html's Dataset (the 63rd 'license' warning) gets the same licence.
tools/add_country.py writes both for new countries; country_surfaces_gate
checks them.

Run on deploy (idempotent; a second run prints "nothing to do"):
    python3 tools/migrate_v224.py
"""
from __future__ import annotations

import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ADD = ('   "creator": {"@type": "Organization", "name": "The Economic Atlas", "url": "https://theeconomicatlas.com/"},\n'
       '   "license": "https://theeconomicatlas.com/terms",\n')
ENTRY = re.compile(r'(\{\n   "@type": "Dataset",\n   "name": "[^"\n]+ economic data",\n   "description": "[^"\n]*",\n)(.*?\n  \})', re.S)


def main() -> int:
    p = os.path.join(ROOT, "index.html")
    s = open(p, encoding="utf-8").read()
    n = 0

    def add(m):
        nonlocal n
        if '"creator"' in m.group(2):
            return m.group(0)
        n += 1
        return m.group(1) + ADD + m.group(2)

    t = ENTRY.sub(add, s)
    cp = os.path.join(ROOT, "compare.html")
    c = open(cp, encoding="utf-8").read()
    cmp_old = '"creator": {"@type": "Organization", "name": "The Economic Atlas", "url": "https://theeconomicatlas.com"},\n  "variableMeasured"'
    cmp_new = '"creator": {"@type": "Organization", "name": "The Economic Atlas", "url": "https://theeconomicatlas.com"},\n  "license": "https://theeconomicatlas.com/terms",\n  "variableMeasured"'
    if cmp_old in c and '"license"' not in c.split('"Country economic rankings and comparisons"', 1)[1].split("</script>", 1)[0]:
        open(cp, "w", encoding="utf-8").write(c.replace(cmp_old, cmp_new, 1))
        print("migrate_v224: license added to compare.html's Dataset")
    if n:
        cat = [b for b in re.findall(r'<script type="application/ld\+json">(.*?)</script>', t, re.S) if '"DataCatalog"' in b]
        ds = json.loads(cat[0])["dataset"]
        assert all(d.get("creator") and d.get("license") for d in ds), "a catalog Dataset still lacks creator or license"
        open(p, "w", encoding="utf-8").write(t)
        print(f"migrate_v224: creator and license added to {n} catalog Dataset(s)")
    else:
        print("migrate_v224: nothing to do")
    return 0


if __name__ == "__main__":
    sys.exit(main())
