"""Offline tests for intl_fetch.py, intl_partners.py and the v2.0.29 fetchers
(no network). Run: python3 tools/test_intl_fetch.py"""
import glob
import os
import re
import sys
from datetime import datetime, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import fx_config  # noqa: E402
import intl_fetch as F  # noqa: E402
import intl_partners as P  # noqa: E402

CODES = "ua bd ke ae kz dz qa kw et do gh gt uz om ao lk".split()
CODES += "rs ci tz uy az ug jo tn py bh np hn ge ba zm al am mn jm mk".split()   # v2.0.36
fails = 0


def check(ok, what):
    global fails
    print(("ok    " if ok else "FAIL  ") + what)
    fails += not ok


def raises(fn, *a):
    try:
        fn(*a)
    except ValueError:
        return True
    return False


# International sources only: IMF, BIS, World Bank (and the site itself).
ALLOWED = {"api-cepalstat.cepal.org", "api.imf.org", "stats.bis.org", "api.worldbank.org", "ec.europa.eu", "theeconomicatlas.com"}
for f in ["intl_fetch.py", "intl_partners.py"] + [f"fetch_{c}.py" for c in CODES] + [f"fetch_{c}_trade_partners.py" for c in CODES]:
    src = open(f, encoding="utf-8").read()
    hosts = set(re.findall(r"https?://([A-Za-z0-9.-]+)", src))
    check(hosts <= ALLOWED, f"{f}: IMF, BIS, World Bank, Eurostat only ({sorted(hosts)})")

# Parsing
rows = [{"TIME_PERIOD": "2026-M02", "OBS_VALUE": "2"}, {"TIME_PERIOD": "2026-M01", "OBS_VALUE": "1"},
        {"TIME_PERIOD": "2026-M03", "OBS_VALUE": ""}]
check(F.monthly(rows, {}) == [["2026-01", 1.0], ["2026-02", 2.0]], "monthly parser sorts and skips blanks")
check(raises(F.monthly, rows + [{"TIME_PERIOD": "2026-M01", "OBS_VALUE": "9"}], {}), "two values for one month are refused")
check(F.quarterly([{"TIME_PERIOD": "2026-Q2", "OBS_VALUE": "5"}]) == [["2026-Q2", 5.0]], "quarterly parser")
check(F.back("2026-01", 1) == "2025-12" and F.back("2026-Q1", 4) == "2025-Q1" and F.back("2026", 1) == "2025", "period arithmetic")
check(F.pct_change([["2025-Q1", 100.0], ["2026-Q1", 103.0]], 4) == [["2026-Q1", 3.0]], "y/y change")

# Guards
check(raises(F.check_level, [["2020-03", 2732.0], ["2020-04", 300.0]], "x"), "a >5x jump is refused")
check(not raises(F.check_level, [["2020-03", 2732.0], ["2020-04", 520.0]], "x", F.TRADE_JUMP_FACTOR),
      "Bangladesh's real April 2020 fall passes the trade factor")
check(raises(F.check_level, [["2015", 1.0], ["2018", 1.1]], "x"), "a gap in a level series is refused")
check(raises(F.check_level, [["2015", 0.0]], "x"), "a zero level is refused")
check(raises(F.check_band, [["2026-01", 61.0]], 0, 60, "x"), "out-of-band rate is refused")
now = datetime(2026, 12, 20, tzinfo=timezone.utc)
check(raises(F.require_current, [["2026-07", 1.0]], F.MONTHLY_MAX_AGE, "x", now), "a monthly series ending July is stale in December")
check(not raises(F.require_current, [["2026-09", 1.0]], F.MONTHLY_MAX_AGE, "x", now), "a monthly series ending September is current")
check(raises(F.require_current, [["2026-Q1", 1.0]], F.QUARTERLY_MAX_AGE, "x", now), "a quarter ending March is stale in December")

# Every v2.0.29 config agrees with fx_config and its data file
for c in CODES:
    mod = __import__(f"fetch_{c}")
    cfg = mod.CFG
    check(cfg.out == f"data-{c}.json", f"{c}: output file")
    check(cfg.cur in fx_config.ANNUAL and cfg.cur in fx_config.NAME, f"{c}: {cfg.cur} wired in fx_config")
    if cfg.fx_floor:
        check(fx_config.SERIES_START.get(cfg.cur, ("",))[0] == cfg.fx_floor, f"{c}: fx_config floor = data file floor {cfg.fx_floor}")
    keys = [s[0] for s in mod.SERIES]
    check("bond_yield_10y" not in keys and "business_confidence" not in keys, f"{c}: no bond yield or confidence (none current)")
    check(("policy_rate" in keys) == bool(cfg.policy), f"{c}: policy rate only where configured")
    if cfg.policy:
        check(cfg.policy[0] in ("bis", "mfs") and re.fullmatch(r"\d{4}-\d{2}", cfg.policy[1]), f"{c}: policy source and start")
check(__import__("fetch_bd").CFG.policy is None,
      "bd: no policy rate (IMF MFS166 for Bangladesh is the bank rate, 4.0% since 2022, not the repo rate)")
check(__import__("fetch_uz").CFG.gdp == "weo", "uz: annual GDP from the WEO (World Bank series breaks in 2017)")
check(__import__("fetch_lk").CFG.qnea == ("NSA", "2015-Q1"), "lk: QNEA from 2015-Q1 (price-base break)")

# v2.0.36: series the IMF publishes under the right name but with the wrong content
for c, why in (("np", "MFS166 is the bank rate, 5.75%, not the 4.25% policy rate"),
               ("jo", "MFS166 read 5.50% in July 2026, when the main rate was kept at 5.75%"),
               ("mn", "MFS166 is an average, 7.64% in November 2020 when the policy rate was 6%"),
               ("ba", "currency board")):
    check(__import__(f"fetch_{c}").CFG.policy is None, f"{c}: no policy rate ({why})")
check(__import__("fetch_am").CFG.qnea is None, "am: no QNEA (its volume series grew 20.4% in 2022, real GDP 12.6%)")
check(__import__("fetch_hn").CFG.trade is None, "hn: no ITG trade (exports are half of the WTO's)")
check(__import__("fetch_ug").CFG.gdp == "weo", "ug: calendar-year GDP from the WEO (the World Bank's is fiscal-year)")
check(__import__("fetch_np").CFG.cpi_start == "2007-08", "np: y/y CPI from 2007-08 (the IMF repeats a year of the index before then)")

# Partner coverage guard
rows = [{"TIME_PERIOD": "2025", "INDICATOR": f, "COUNTERPART_COUNTRY": c, "OBS_VALUE": "1"}
        for f in ("XG_FOB_USD", "MG_CIF_USD") for c in list(P.ISO)[:120]]
good = {"XG_FOB_USD": {"2025": 120.0}, "MG_CIF_USD": {"2025": 120.0}}
low = {"XG_FOB_USD": {"2025": 240.0}, "MG_CIF_USD": {"2025": 120.0}}
check(P.build("XXX", "X", rows, good) is not None, "partner file written at 100% coverage")
check(P.build("XXX", "X", rows, low) is None, "partner file refused at 50% coverage")
check(P.build("XXX", "X", rows, {"XG_FOB_USD": {}, "MG_CIF_USD": {}}) is None, "partner file refused with no WTO total")
check(not any(k.startswith(("G0", "GX", "TX")) for k in P.ISO) and P.ISO["CHN"][0] == "156", "ISO table: no aggregates")

print(f"\n{fails} failure(s)")
sys.exit(1 if fails else 0)
