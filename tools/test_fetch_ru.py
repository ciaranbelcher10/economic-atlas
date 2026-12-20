"""Offline tests for fetch_ru.py and fetch_ru_trade_partners.py (no network).
Run: python3 tools/test_fetch_ru.py"""
import os
import re
import sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import fetch_ru as k
import fetch_ru_trade_partners as tp

fails = 0


def check(ok, what):
    global fails
    print(("ok    " if ok else "FAIL  ") + what)
    fails += not ok


# International sources only (decision 26 Nov 2026): no Russian state host anywhere.
for f in ("fetch_ru.py", "fetch_ru_trade_partners.py"):
    src = open(os.path.join(ROOT, f), encoding="utf-8").read()
    hosts = set(re.findall(r"https?://([A-Za-z0-9.-]+)", src))
    check(not any(h.endswith(".ru") for h in hosts), f"{f}: no .ru host ({sorted(hosts)})")
    check(hosts <= {"api.imf.org", "stats.bis.org", "api.worldbank.org", "theeconomicatlas.com"}, f"{f}: IMF, BIS, World Bank only")

check(k.quarterly([{"TIME_PERIOD": "2026-Q2", "OBS_VALUE": "5"}, {"TIME_PERIOD": "2026-Q1", "OBS_VALUE": ""}]) == [["2026-Q2", 5.0]],
      "quarterly parser skips blanks")
check(k._q_back("2026-Q1", 4) == "2025-Q1" and k._q_back("2026-Q1", 1) == "2025-Q4", "quarter arithmetic")
check(k.REAL_GDP_START == "2014-Q1" and k.KEY_RATE_START == "2013-09" and k.FX_FLOOR == "1996", "start points as documented")
keys = [s[0] for s in k.SERIES]
check("bond_10y" not in keys and "policy_rate" in keys, "key rate served, no bond yield")
check(all(s[3] == "RUBm" for s in k.SERIES if s[0] in ("gdp_level", "gdp_real", "trade")), "levels in rouble million")
import fx_config
check(fx_config.SERIES_START.get("RUB", ("",))[0] == k.FX_FLOOR, "fx_config floor matches the data file floor")

# Partner filter: aggregates out, ISO numeric codes in
check(tp.ISO["CHN"][0] == "156" and tp.ISO["IND"][0] == "356", "ISO numeric codes")
check(not any(c.startswith(("G0", "GX", "TX")) for c in tp.ISO), "no aggregate codes in the ISO table")
print(f"\n{fails} failure(s)")
sys.exit(1 if fails else 0)
