#!/usr/bin/env python3
"""v2.0.38: this year's BIS months after the World Bank's annual rates. No network needed."""
import glob
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import fx_config as C                       # noqa: E402
import fx_recent as F                       # noqa: E402
import generate_indicator_pages as G        # noqa: E402

fails = n = 0


def check(ok, what):
    global fails, n
    n += 1
    if not ok:
        fails += 1
        print("FAIL", what)


annual = [["2024", 10.0], ["2025", 20.0]]
y25 = {f"2025-{m:02d}": 20.0 for m in range(1, 13)}
y26 = {"2026-01": 24.0, "2026-02": 25.0, "2026-03": 26.0}
new, _ = F.recent_months(annual, {**y25, **y26})
check(new == [["2026-01", 24.0], ["2026-02", 25.0], ["2026-03", 26.0]], "months after the last year are appended")
check(F.recent_months(annual, {**{k: 21.0 for k in y25}, **y26})[0] is None, "a 5% disagreement stops it")
check(F.recent_months(annual, {**y25, "2026-01": 45.0})[0] is None, "a jump of more than 2x stops it")
check(F.recent_months(annual, y25)[0] is None, "nothing later, nothing added")
check(F.recent_months(annual, y26)[0] is None, "nothing to check against, nothing added")
hist = annual + new
check(F.annual_history(hist) == annual, "annual_history drops the months")
check(F.annual_history(new) == new, "a monthly history is left alone")
R = G.rate_for_period
for p, want in (("2026-Q1", 25.0), ("2026-02", 25.0), ("2026", 25.0), ("2025-Q4", 20.0), ("2025-12", 20.0), ("2025", 20.0),
                ("2024-Q1", 10.0), ("2026-Q2", 26.0), ("2027", 26.0)):
    check(abs(R(p, hist) - want) < 1e-9, f"Python rate for {p}: {R(p, hist)} not {want}")

# The pages' own rateForPeriod() must agree with Python's, on made-up and real histories
real = []
for f in sorted(glob.glob(os.path.join(ROOT, "data-*.json"))):
    if not re.fullmatch(r"data-[a-z]{2}\.json", os.path.basename(f)):
        continue
    fx = json.load(open(f, encoding="utf-8")).get("fx_to_usd") or {}
    h = fx.get("history") or []
    if h and any(re.fullmatch(r"\d{4}", str(p[0])) for p in h):
        real.append(h)
        ks = [str(p[0]) for p in h]
        yrs = [k for k in ks if len(k) == 4]
        check(ks == sorted(ks) and len(set(ks)) == len(ks), f"{f}: periods in order")
        check(all(k[:4] > yrs[-1] for k in ks if len(k) == 7), f"{f}: months only after the last annual rate")
periods = ["2024", "2025", "2026", "2025-Q4", "2026-Q1", "2026-Q3", "2025-12", "2026-06", "2026-12", "2001-Q2"]
hists = [hist] + real


def js_fn(path, name):
    t = open(os.path.join(ROOT, path), encoding="utf-8").read()
    i = t.index("function " + name + "(")
    d, j = 0, t.index("{", i)
    while True:
        d += (t[j] == "{") - (t[j] == "}")
        j += 1
        if d == 0:
            return t[i:j]


want = [[R(p, h) for p in periods] for h in hists]
for page in ("kenya.html", "compare.html", "dashboard.html", "chartmaker.html", "indicator-kit.js"):
    src = js_fn(page, "monthKey") + "\n" + js_fn(page, "rateForPeriod")
    code = src + f"\nconst H={json.dumps(hists)},P={json.dumps(periods)};console.log(JSON.stringify(H.map(h=>P.map(p=>rateForPeriod(p,h)))))"
    r = subprocess.run(["node", "-e", code], capture_output=True, text=True) if len(code) < 100000 else subprocess.run(["node", "-"], input=code, capture_output=True, text=True)
    if r.returncode:
        check(False, f"{page}: {r.stderr[-300:]}")
        continue
    got = json.loads(r.stdout)
    bad = [(i, p, g, w) for i, (gs, ws) in enumerate(zip(got, want)) for p, g, w in zip(periods, gs, ws) if abs(g - w) > 1e-9 * abs(w)]
    check(not bad, f"{page}: rateForPeriod differs from Python: {bad[:3]}")
# v2.0.39: with the BIS down, the IMF fills in, and committed (BIS) months win over the IMF's
import tempfile  # noqa: E402
keep = F.fetch, F.fetch_imf, F.committed_months
with tempfile.TemporaryDirectory() as d:
    def run(imf, kept):
        with open(os.path.join(d, "data-tr.json"), "w") as f:
            json.dump({"fx_to_usd": {"direction": "divide", "rate": 20.0, "as_of": "2025", "history": annual}}, f)
        F.fetch = lambda areas, start: {}
        F.fetch_imf = lambda areas, start: imf
        F.committed_months = lambda *a: kept
        F.extend(d)
        return json.load(open(os.path.join(d, "data-tr.json")))["fx_to_usd"]
    both = {"TR": {**y25, **y26}}
    check(run(both, [])["history"] == hist, "BIS down: the IMF's months are used")
    check(run(both, [["2026-01", 24.1]])["history"][2:] == [["2026-01", 24.1]] + new[1:], "committed months win over the IMF's")
    check(run({}, [["2026-01", 24.1]])["history"][2:] == [["2026-01", 24.1]], "both down: committed months are kept")
    check(run({}, [])["history"] == annual, "both down, nothing committed: annual rates")
F.fetch, F.fetch_imf, F.committed_months = keep
homes = {f[5:7].upper() for n_, (h_, s_, _q) in C.COUNTRY_FX.items() if h_ in C.ANNUAL for f in [C.data_file(s_)]}
check(homes - set(F.ISO3) == {"CU", "ET", "TZ"}, f"every annual-rate economy but Cuba (no rate), Ethiopia and Tanzania has an IMF code: {homes - set(F.ISO3)}")

# Compare's yearly currency change must not notice the months
src = js_fn("compare.html", "fxChangeSeries")
code = src + f"\nconst f=h=>JSON.stringify(fxChangeSeries({{direction:'divide',history:h}}));console.log(f({json.dumps(annual)})===f({json.dumps(hist)}), {json.dumps([[h, F.annual_history(h)] for h in real])}.every(([a,b])=>f(a)===f(b)&&f(a)!=='null'))"
r = subprocess.run(["node", "-"], input=code, capture_output=True, text=True)
check(r.stdout.strip() == "true true", f"compare.html fxChangeSeries: {r.stdout}{r.stderr[-200:]}")
print(f"test_fx_recent: {n} checks, {len(real)} economies with annual rates, {fails} failures")
sys.exit(1 if fails else 0)
