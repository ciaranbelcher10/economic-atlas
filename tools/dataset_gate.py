"""v2.0.24 gate: every schema.org Dataset on the site meets Google's Dataset rules.

Checks every Dataset (page-level, inside @graph, and inside the homepage
DataCatalog) in the root pages, indicators/ and rankings/: a description of 50
to 5,000 characters (critical in Search Console), plus creator and license
(Search Console: critical and warning). Run after a generator run.
    python3 tools/dataset_gate.py      -> exit 1 on any failure
"""
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def main() -> int:
    total, fails = 0, []
    files = [glob.glob(os.path.join(ROOT, p)) for p in ("*.html", "indicators/*.html", "rankings/*.html")]
    for f in sorted(sum(files, [])):
        for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', open(f, encoding="utf-8").read(), re.S):
            d = json.loads(block)
            for x in d.get("@graph", [d]):
                items = [x] if x.get("@type") == "Dataset" else x.get("dataset", []) if x.get("@type") == "DataCatalog" else []
                for y in items:
                    total += 1
                    n = len(y.get("description") or "")
                    why = [w for w, bad in (("description %d chars" % n, not 50 <= n <= 5000),
                                            ("no creator", not y.get("creator")), ("no license", not y.get("license"))) if bad]
                    if why:
                        fails.append(f"{os.path.relpath(f, ROOT)}: {y.get('name')}: {', '.join(why)}")
    for line in fails[:20]:
        print("FAIL", line)
    print(f"dataset gate: {total} Datasets, {len(fails)} failures")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
