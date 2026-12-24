#!/usr/bin/env python3
"""v2.1.0: page edits (tools/migrate_v2040.py), then release the 20 preview economies (80 -> 100).

    python3 tools/release_v210.py

Needs their data-XX.json (and partner files) in the repo root. Builds every page first, then
releases every economy, then regenerates the generated pages and cards: releasing one at a time
leaves stale counts and menus. Running it again does nothing once all 20 are released.
"""
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import preview  # noqa: E402

CODES = "rs ci tz uy az ug jo tn py bh np hn ge ba zm al am mn jm mk".split()


def run(*cmd):
    r = subprocess.run([sys.executable, *cmd], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"release_v210: {' '.join(cmd)} failed\n{(r.stdout + r.stderr)[-1500:]}")
    return r.stdout.strip().splitlines()


print(run("tools/migrate_v2040.py")[-1])   # the page edits of this release, first
specs = {c: json.load(open(f"tools/country_specs/{c}.json", encoding="utf-8")) for c in CODES}
waiting = [c for c in CODES if specs[c]["name"] in preview.load()]
if not waiting:
    sys.exit("release_v210: all 20 are already released; nothing to do")
missing = [f"data-{c}.json" for c in waiting if not os.path.exists(f"data-{c}.json")]
if missing:
    sys.exit("release_v210: missing " + ", ".join(missing))
for c in waiting:
    run("tools/build_country_page.py", f"tools/country_specs/{c}.json", "--preview", "--force")
print(f"built {len(waiting)} pages")
for c in waiting:
    print(run("tools/promote_country.py", f"tools/country_specs/{c}.json")[-1].split(". Next")[0])
print(run("generate_indicator_pages.py")[-1])
r = subprocess.run([sys.executable, "generate_og_images.py"], capture_output=True, text=True)
print("social cards drawn" if r.returncode == 0 else "social cards not drawn here; the next Refresh data run draws them")
