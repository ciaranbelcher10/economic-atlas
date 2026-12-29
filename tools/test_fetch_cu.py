#!/usr/bin/env python3
"""v2.1.5: Cuba's fetcher, offline.   python3 tools/test_fetch_cu.py -> "N ok, 0 failed" """
import copy, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT); os.chdir(ROOT)
import fetch_cu, fx_config, intl_fetch as F  # noqa: E402,E401

ok = bad = 0
def check(cond, name):
    global ok, bad
    if cond: ok += 1
    else: bad += 1; print("FAIL", name)
def raises(fn, *a):
    try: fn(*a)
    except (ValueError, KeyError): return True
    return False

# the shape of a CEPALSTAT reply; index values as published for 2025 and 2026
V = {2025: "451.99 464.41 470.06 471.94 475.88 479.44 481.81 487.37 491.06 495.76 500.77 505.18".split(),
     2026: "508.56 521.7 533.15 541.45 551.47 567.03 581.56 610.15 630.74 657.88 691.67".split()}
IDS = [516, 517, 518, 519, 825, 821, 822, 823, 824, 826, 827, 828]
REPLY = {"body": {"data": [{"value": v, "iso3": "CUB", "dim_29117": 27170 + y, "dim_515": IDS[i], "dim_208": 249} for y, vs in V.items() for i, v in enumerate(vs)],
         "dimensions": [{"id": 208, "name": "Country__ESTANDAR", "members": [{"id": 249, "name": "Cuba", "order": 140}]},
                        {"id": 515, "name": "Months", "members": [{"id": d, "name": str(i), "order": i + 1} for i, d in enumerate(IDS)]},
                        {"id": 29117, "name": "Years__ESTANDAR", "members": [{"id": 27170 + y, "name": str(y), "order": y} for y in V]}]}}
idx = F.eclac_index(REPLY, "CUB")
check(len(idx) == 23 and idx[0] == ["2025-01", 451.99] and idx[-1] == ["2026-11", 691.67], "months and years are read from the reply's own labels")
yoy, mom = dict(F.pct_change(idx, 12)), dict(F.pct_change(idx, 1))
check([yoy[p] for p in ("2026-07", "2026-08", "2026-10", "2026-11")] == [20.7, 25.2, 32.7, 38.1], "annual rates match the ones Cuba's statistics office announced")
check([mom[p] for p in ("2026-09", "2026-10", "2026-11")] == [3.4, 4.3, 5.1], "monthly rates match too")
gap = [p for p in idx if p[0] != "2025-04"]
check("2026-04" not in dict(F.pct_change(gap, 12)) and "2025-05" not in dict(F.pct_change(gap, 1)), "a missing month leaves its rates out, never bridged")
other = copy.deepcopy(REPLY); other["body"]["data"][3]["iso3"] = "CRI"
check(raises(F.eclac_index, other, "CUB"), "another country's row is refused")
twice = copy.deepcopy(REPLY); twice["body"]["data"].append(dict(twice["body"]["data"][0], value="1"))
check(raises(F.eclac_index, twice, "CUB"), "two values for one month are refused")
check(raises(F.require_current, [["2026-05", 1.0]], F.MONTHLY_MAX_AGE, "x", F.datetime(2026, 12, 28, tzinfo=F.timezone.utc)), "a CPI that stops is not shown as current")

check(fetch_cu.CFG.cpi_start == "2016-01", "inflation starts after the break in the index at January 2015")
keys = [s[0] for s in fetch_cu.SERIES]
check(sorted(keys) == ["cpi", "gdp_growth", "gdp_level", "gdp_real", "trade", "unemployment"], f"only the series with a current source ({keys})")
real = F.worldbank
F.worldbank = lambda cfg, code, *a: [["2019", 1034e8], ["2020", 1073e8], ["2021", 5452e8], ["2022", 6331e8]]
check([p for p, _ in F.wb_level(fetch_cu.CFG, "NY.GDP.MKTP.CN")] == ["2021", "2022"], "nominal GDP starts after the 2021 currency unification")
F.worldbank = lambda cfg, code, *a: [["2024", 1607e6], ["2025", 1620e6]] if code.startswith("TX") else [["2024", 8757e6], ["2025", 8746e6]]
t = F.trade_wto(fetch_cu.CFG)
check(t["trade_balance"] == [["2024", -7150.0], ["2025", -7126.0]] and dict((s[0], s[3]) for s in fetch_cu.SERIES)["trade"] == "$m", "trade is the WTO's annual total, in US$")
F.worldbank = real
check(fetch_cu.CFG.fx is False and fx_config.COUNTRY_FX["Cuba"] == ("CUP", "cu", []), "no exchange rate and no currency pair")
import fetch_jo  # noqa: E402
check(fetch_jo.CFG.fx is True and len(fetch_jo.SERIES) == 9, f"other economies are unchanged ({len(fetch_jo.SERIES)})")
hosts = set(re.findall(r"https?://([A-Za-z0-9.-]+)", open("fetch_cu.py", encoding="utf-8").read()))
check(not hosts, "fetch_cu.py calls no host of its own")
print(f"{ok} ok, {bad} failed")
sys.exit(1 if bad else 0)
