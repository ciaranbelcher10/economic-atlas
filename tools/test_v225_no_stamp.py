"""v2.0.25: no run-time stamp is baked into the generated pages.

Before v2.0.25 the GDP indicator pages embedded fx_to_usd.confirmed_at (when the
exchange rate was last checked). It changed every run, so every run rewrote all
GDP pages and dated them as changed in the sitemap although nothing a reader sees
had moved. Run after generate_indicator_pages.py:
    python3 tools/test_v225_no_stamp.py      -> exit 1 if any page carries the stamp
"""
import glob
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
files = glob.glob(os.path.join(ROOT, "indicators", "*.html")) + glob.glob(os.path.join(ROOT, "embed", "*.html"))
bad = [os.path.relpath(f, ROOT) for f in files if '"confirmed_at"' in open(f, encoding="utf-8").read()]
for b in bad[:10]:
    print("FAIL", b, "embeds confirmed_at")
print(f"test_v225_no_stamp: {len(files)} pages, {len(bad)} failures")
sys.exit(1 if bad else 0)
