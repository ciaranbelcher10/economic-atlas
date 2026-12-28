#!/usr/bin/env python3
"""v2.1.4: put back the Eurostat series that the 24 Dec 2026 data runs swapped for a backup.

    python3 tools/migrate_v214_restore_eurostat.py

Reads each series as committed in GOOD, the last data run before the swaps, from git history.
Only a series that is on a known backup now and was on its preferred Eurostat dataset in GOOD is
restored, with the GDP per capita derived from it. Safe to repeat: a second run changes nothing.
"""
import glob, json, os, subprocess, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import series_guard as sg  # noqa: E402

GOOD = "51e10a09"

def swapped(now, then):
    a, b = str(now.get("label")), str(then.get("label"))
    return any(d in b and d not in a and rx.search(a) for d, rx in sg.PREFERRED.items())

if subprocess.run(["git", "cat-file", "-e", GOOD + "^{commit}"], cwd=ROOT, capture_output=True).returncode:
    sys.exit(f"commit {GOOD} is not in this clone; nothing changed")

total = 0
for path in sorted(glob.glob(os.path.join(ROOT, "data-??.json"))):
    name = os.path.basename(path)
    got = subprocess.run(["git", "show", f"{GOOD}:{name}"], cwd=ROOT, capture_output=True)
    if got.returncode:
        continue    # a country added since; it had no such series to swap
    then = json.loads(got.stdout)["series"]
    data = json.load(open(path, encoding="utf-8"))
    now = data["series"]
    keys = [k for k in now if k in then and swapped(now[k], then[k])]
    if not keys:
        continue
    if "gdp_level" in keys and "gdp_per_capita" in then:
        keys.append("gdp_per_capita")
    for k in keys:
        now[k] = then[k]
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(data, fh)
    total += len(keys)
    print(f"  {name}: {', '.join(keys)}")
print(f"{total} series restored")
