#!/usr/bin/env python3
"""v2.0.39: the exchange-rate notes name the IMF as the backup for the BIS. Idempotent.

    python3 tools/migrate_v2039.py
"""
import glob
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PAIRS = [("Settlements' average rate for the month, or the nearest month it has.",
          "Settlements' average rate for the month, or the nearest month it has (the IMF's when the BIS is unavailable)."),
         ("months after the World Bank's latest year use the Bank for International Settlements' monthly averages. The",
          "months after the World Bank's latest year use the Bank for International Settlements' monthly averages, or the "
          "IMF's when the BIS is unavailable. The")]
files = changes = 0
for p in (sorted(glob.glob(os.path.join(ROOT, "*.html"))) + sorted(glob.glob(os.path.join(ROOT, "tools", "country_specs", "*.json")))
          + [os.path.join(ROOT, "data-metric-sources.json")]):
    old = t = open(p, encoding="utf-8").read()
    for a, b in PAIRS:
        changes += t.count(a)
        t = t.replace(a, b)
    if t != old:
        files += 1
        open(p, "w", encoding="utf-8").write(t)
print(f"migrate_v2039: {changes} notes in {files} files")
