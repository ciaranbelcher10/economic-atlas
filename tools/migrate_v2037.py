#!/usr/bin/env python3
"""v2.0.37: the page edits of this release. Idempotent; safe on whatever main holds.

    python3 tools/migrate_v2037.py

- Source labels cut at the first comma inside a bracket get their closing bracket back:
  "BIS central bank policy rates (WS_CBPOL)", not "... (WS_CBPOL".
- style.css 66 -> 67 (dark mode: the open section's tab is highlighted again).
- Ethiopia: the exchange-rate wording names the conversion factor used for a year with no
  official average yet.
"""
import glob
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LABEL_OLD = "if(c && c[1].length >= 8) out = c[1]; }\n  return out;"
LABEL_NEW = 'if(c && c[1].length >= 8) out = c[1]; if((out.match(/\\(/g)||[]).length > (out.match(/\\)/g)||[]).length) out += ")"; }\n  return out;'
FX_OLD = "ETB/USD rate (World Bank PA.NUS.FCRF, annual average)."
FX_NEW = "ETB/USD rate (World Bank PA.NUS.FCRF, annual average; a year with no official average yet uses the World Bank's conversion factor, PA.NUS.ATLS)."
n = {"label": 0, "css": 0, "fx": 0}
for p in sorted(glob.glob(os.path.join(ROOT, "*.html")) + [os.path.join(ROOT, "generate_indicator_pages.py")]):
    old = t = open(p, encoding="utf-8").read()
    if LABEL_OLD in t:
        t = t.replace(LABEL_OLD, LABEL_NEW); n["label"] += 1
    if "style.css?v=66" in t:
        t = t.replace("style.css?v=66", "style.css?v=67"); n["css"] += 1
    if os.path.basename(p) == "ethiopia.html" and FX_OLD in t:
        t = t.replace(FX_OLD, FX_NEW); n["fx"] += 1
    if t != old:
        open(p, "w", encoding="utf-8").write(t)
print("migrate_v2037: files changed:", n)
