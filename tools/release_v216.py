#!/usr/bin/env python3
"""v2.1.6: release Cuba (100 -> 101) and let Compare show an economy that has no exchange rate.

    python3 tools/release_v216.py

Needs data-cu.json in the repo root. Compare: a money card with only such an economy selected is
shown in its own currency instead of "n/a"; beside any other currency it still has no dollar figure.
Running it again changes nothing.
"""
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import preview  # noqa: E402

SPEC = "tools/country_specs/cu.json"
OLD = '  return fx && fx.pair ? String(fx.pair).split("/")[0] : null;\n}\nfunction cardCurrency('
NEW = ('  if(fx && fx.pair) return String(fx.pair).split("/")[0];\n'
       '  var own = /^([A-Z]{3})(m|bn|tn)?$/.exec(String(unit || ""));   // v2.1.6: no exchange rate, the unit names the currency\n'
       '  return own ? own[1] : null;\n}\nfunction cardCurrency(')


def run(*cmd):
    r = subprocess.run([sys.executable, *cmd], capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"release_v216: {' '.join(cmd)} failed\n{(r.stdout + r.stderr)[-1500:]}")
    return r.stdout.strip().splitlines()


if not os.path.exists("data-cu.json"):
    sys.exit("release_v216: data-cu.json is missing; nothing changed")
page = open("compare.html", encoding="utf-8").read()
if NEW not in page:
    if page.count(OLD) != 1:
        sys.exit("release_v216: compare.html is not as expected; nothing changed")
    open("compare.html", "w", encoding="utf-8").write(page.replace(OLD, NEW))
    print("compare.html: an economy with no exchange rate keeps its own currency")
if json.load(open(SPEC, encoding="utf-8"))["name"] not in preview.load():
    sys.exit("release_v216: Cuba is already released; nothing more to do")
run("tools/build_country_page.py", SPEC, "--preview", "--force")
print(run("tools/promote_country.py", SPEC)[-1].split(". Next")[0])
print(run("generate_indicator_pages.py")[-1])
r = subprocess.run([sys.executable, "generate_og_images.py"], capture_output=True, text=True)
print("social cards drawn" if r.returncode == 0 else "social cards not drawn here; the next Refresh data run draws them")
