#!/usr/bin/env python3
"""v2.1.4: a missed Eurostat reply is retried, and never swaps a series for its backup.

    python3 tools/test_eurostat_fallback.py   -> "N ok, 0 failed". Offline.
"""
import os, re, sys
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import requests  # noqa: E402
import eurostat_retry as er  # noqa: E402
import series_guard as sg  # noqa: E402

ok = bad = 0
def check(cond, name):
    global ok, bad
    if cond: ok += 1
    else: bad += 1; print("FAIL", name)

URL = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/une_rt_m"
class Reply:
    def __init__(self, code): self.status_code = code

def run(replies, url=URL, budget=90.0, reset=True):
    """(result, calls, waits) for a scripted list of status codes or exceptions."""
    if reset: er._state.update(spent=0.0, dead=False)
    er.BUDGET, left, waits, calls = budget, list(replies), [], []
    def get(u, **kw):
        calls.append(u); x = left.pop(0)
        if isinstance(x, Exception): raise x
        return Reply(x)
    try: res = er.wrap(get, sleep=waits.append, clock=lambda: 0.0)(url).status_code
    except Exception as e: res = type(e).__name__
    return res, len(calls), waits

check(run([200]) == (200, 1, []), "a good reply is returned at once")
check(run([503, 200]) == (200, 2, [5.0]), "503 is retried")
check(run([requests.exceptions.ReadTimeout(), 429, 200]) == (200, 3, [5.0, 15.0]), "a timeout and a 429 are retried")
check(run([400]) == (400, 1, []), "400 is not retried")
check(run([500, 500, 500]) == (500, 3, [5.0, 15.0]), "it stops after two retries")
check(run([500], reset=False) == (500, 1, []), "after giving up, the next failure is final at once")
check(run([200], reset=False) == (200, 1, []), "and a good reply still gets through")
check(run([requests.exceptions.ConnectionError()] * 3)[0] == "ConnectionError", "the original error reaches the caller")
check(run([503], budget=0.0) == (503, 1, []), "budget 0 disables it")
check(run([503], url="https://example.org/?u=ec.europa.eu") == (503, 1, []), "other hosts are untouched")
check(getattr(requests.get, "_eurostat_retry", False), "importing the module installs it")
import oecd_turn  # noqa: E402,F401
check(getattr(requests.get, "_oecd_429", False), "the OECD retry is installed as well")

def stamp(days): return (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%MZ")
def series(label, start=2000, value=1.0, days=None):
    y = datetime.now(timezone.utc).year
    s = {"label": label, "unit": "%", "freq": "quarters", "points": [[f"{a}-Q{q}", value] for a in range(start, y) for q in (1, 2, 3, 4)]}
    if days is not None: s["confirmed_at"] = stamp(days)
    return s
PAIRS = {
    "unemployment": ("Unemployment rate, SA (Eurostat une_rt_m)", "Unemployment rate, 15+, SA (LRHUTTTTNLM156N)"),
    "gdp_real": ("Real GDP, chain-linked volume, SCA (Eurostat namq_10_gdp, CLV20_MEUR)", "Real GDP (CLVMNACSCAB1GQEL)"),
    "gdp_level": ("GDP nominal (Eurostat namq_10_gdp, CP_MNAC)", "Nominal GDP (CPMNACSCAB1GQHU)"),
    "gdp_growth": ("Growth (derived from Eurostat namq_10_gdp, CLV20_MEUR)", "Growth (derived from CLVMNACSCAB1GQEL)"),
    "participation_rate": ("Participation, SA (Eurostat lfsi_emp_q)", "Participation, NSA (Eurostat lfsq_argan)"),
    "employment_rate": ("Employment, SA (Eurostat lfsi_emp_q)", "Employment, 15-64 (LREM64TTGRQ156S)"),
}
for key, (main, backup) in PAIRS.items():
    allow = {key: "listed"}
    prev = series(main, 2009, days=1)
    out = {key: series(backup, 2000, 2.0)}
    v = sg.apply_guard(out, {key: prev}, allow_shrink=allow, log=None)
    check(v[key][0] == "held" and out[key] == prev, f"{key}: the backup does not replace the main source, and the stamp stays")
    out = {key: series(backup, 2000, 2.0)}
    sg.apply_guard(out, {key: series(main, 2009, days=sg.HOLD_DAYS + 1)}, allow_shrink=allow, log=None)
    check(out[key]["label"] == backup, f"{key}: after {sg.HOLD_DAYS} days the backup is used")
    out = {key: series(main, 2009, 3.0)}
    sg.apply_guard(out, {key: series(backup, 2000, days=0)}, allow_shrink=allow, log=None)
    check(out[key]["label"] == main, f"{key}: the main source replaces the backup")
    out = {key: series(main, 2009, 3.0)}
    sg.apply_guard(out, {key: prev}, allow_shrink=allow, log=None)
    check(out[key]["points"][0][1] == 3.0, f"{key}: revisions from the main source still arrive")
new = series("Real GDP (national statistics office)", 2009, 2.0)
check(sg.merge_series("gdp_real", new, series(PAIRS["gdp_real"][0], 2009, days=1))[1] == "new", "a deliberate move to a new source is not held")

for f in sorted(os.listdir(ROOT)):
    if f.startswith("fetch_") and f.endswith(".py"):
        src = open(os.path.join(ROOT, f), encoding="utf-8").read()
        if "ec.europa.eu/eurostat/api" in src:
            check(any(f"import {m}" in src for m in ("oecd_turn", "eurostat_retry", "intl_fetch")), f"{f} retries Eurostat")

# a backup must be the country's own series (four scripts had carried Estonia's codes)
ID = re.compile(r'\(\s*"(?:(?:CP|CLV)MNAC(?:SCA|NSA|SA)B1GQ|LR(?:HUTTTT|UN64TT|AC64TT|EM64TT)|(?:IRLTLT|XTNTVA)01)([A-Z]{2})(?:[MQA]\w*)?"')
SELF = {"uk": {"GB", "UK"}, "gr": {"GR", "EL"}, "ez": {"EZ", "EA"}}
seen = 0
for f in sorted(os.listdir(ROOT)):
    m = re.fullmatch(r"fetch_([a-z]{2})\.py", f)
    if m:
        ids = ID.findall(open(os.path.join(ROOT, f), encoding="utf-8").read()); seen += len(ids)
        check(set(ids) <= SELF.get(m.group(1), {m.group(1).upper()}), f"{f} asks only for its own country's series ({sorted(set(ids))})")
check(seen >= 100, f"enough series codes read to make this meaningful ({seen})")

print(f"{ok} ok, {bad} failed")
sys.exit(1 if bad else 0)
