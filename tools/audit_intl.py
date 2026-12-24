#!/usr/bin/env python3
"""Audit a v2.0.29 international-source data file against independent series.

    python3 tools/audit_intl.py ua [bd ...]

Each check compares a served series with a different dataset or publisher,
so a parsing, unit or conversion error cannot pass by agreeing with itself:
  1. CPI: the annual average of the monthly y/y rates (IMF CPI) against the
     IMF WEO's annual inflation (PCPIPCH), within 1.5 points; for annual CPI
     (World Bank) the WEO figure within 1.5 points.
  2. Nominal GDP: World Bank GDP at current prices against IMF WEO NGDP,
     both in local currency, within 5% (the two vintages and fiscal years
     can differ slightly).
  3. Real GDP growth: World Bank annual growth against WEO NGDP_RPCH, within
     1.5 points; quarterly real GDP rolled into years against the same.
  4. Trade: the year's 12 months of exports and imports (local currency, as
     served) divided by the World Bank annual rate, against the WTO's annual
     merchandise trade (World Bank TX/TM.VAL.MRCH.CD.WT, US$), within 7%.
  5. Exchange rate: the BIS monthly average rolled into years against the
     World Bank annual rate, within 3% (only where BIS has the currency).
  6. CPI: each month's y/y rate against its twelve m/m rates compounded,
     within 1 point.
Exit status 1 if any check fails.
"""
from __future__ import annotations

import json
import os
import sys
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import intl_fetch as F  # noqa: E402
import imf_weo  # noqa: E402

YEARS = range(2016, 2026)
# The latest year of the WTO's merchandise trade is provisional (Oman 2025:
# the WTO's $55.4bn against the IMF's $60.5bn, with 2024 identical): it is
# shown, not failed.
TRADE_LAST_FIRM = "2024"
# Known differences of index, checked against a published value instead.
CPI_INDEX = {
    # The IMF's CPI for Sri Lanka is the national NCPI (Department of Census
    # and Statistics); the WEO and World Bank use the Colombo CCPI. NCPI
    # January 2023, as published: 53.2%.
    # (v2.0.31: Sri Lanka now uses the WEO's annual CPI, so no entry is needed)
}
# v2.0.36: differences from the usual benchmark, each settled against a named third source.
# GDP level in local currency, millions. "from": first year in which the WEO differs
GDP_REF = {
    "tz": {"2019": 144300000.0, "from": "2018", "tol": 0.001,
           "source": "National Bureau of Statistics benchmark for the United Republic, 2019 base, TZS 144.3tn; the WEO has the old mainland-only series"},
    "mk": {"from": "2020", "tol": 0.001, "2023": 954068.0, "2024": 1031678.1, "2025": 1105239.4,
           "source": "Eurostat nama_10_gdp (18 Dec 2026); the WEO has the figures from before the revision"},
}
# Years where the WEO still has a preliminary estimate: {code: {year: (growth %, source)}}
GROWTH_REF = {
    "zm": {"2025": (5.4, "Zambia Statistics Agency final 2025 estimate, September 2026; the WEO has the preliminary 3.8%")},
}
# Year-ends for economies whose WEO inflation is on fiscal years: the month the year ends in
FISCAL_END = {"np": 7}
# Trade tolerance where one year is known to be wider than 7%
TRADE_TOL = {"np": (0.08, "2024 exports are 7.5% below the WTO's; every other year is within 4%")}
fails = 0


def check(ok: bool, what: str) -> None:
    global fails
    print(("ok    " if ok else "FAIL  ") + what)
    fails += not ok


def annual_mean(points: list) -> dict:
    by = defaultdict(list)
    for p, v in points:
        by[p[:4]].append(v)
    return {y: sum(v) / len(v) for y, v in by.items() if len(v) == 12}


def annual_sum(points: list, n: int) -> dict:
    by = defaultdict(list)
    for p, v in points:
        by[p[:4]].append(v)
    return {y: sum(v) for y, v in by.items() if len(v) == n}


def audit(code: str) -> None:
    mod = __import__(f"fetch_{code}")
    cfg = mod.CFG
    data = json.load(open(os.path.join(ROOT, cfg.out)))
    s = {k: v["points"] for k, v in data["series"].items()}
    print(f"\n== {cfg.name} ({cfg.out})")
    weo_cpi = dict(imf_weo.fetch(cfg.iso3, "PCPIPCH") or [])
    weo_gdp = dict(imf_weo.fetch(cfg.iso3, "NGDP") or [])
    weo_g = dict(imf_weo.fetch(cfg.iso3, "NGDP_RPCH") or [])
    # 1. CPI
    mine = annual_mean(s["cpi"]) if data["series"]["cpi"]["freq"] == "months" else dict(s["cpi"])
    try:
        wb_cpi = dict(F.worldbank(cfg, "FP.CPI.TOTL.ZG"))
    except Exception:
        wb_cpi = {}
    # WEO inflation is on fiscal years for some economies, and the World
    # Bank's sometimes on another index: a year passes if either agrees.
    if code in FISCAL_END:
        m_, pts_ = FISCAL_END[code], dict(s["cpi"])
        mine = {}
        for y in map(str, YEARS):
            ms = [F.back(f"{y}-{m_:02d}", k) for k in range(12)]
            if all(x in pts_ for x in ms):
                mine[y] = sum(pts_[x] for x in ms) / 12
        print(f"note  CPI averaged over fiscal years ending in month {m_}, as the WEO's are")
    pairs = [(y, mine[y], weo_cpi.get(y), wb_cpi.get(y)) for y in map(str, YEARS) if y in mine and (y in weo_cpi or y in wb_cpi)]
    def gap(t):
        return min(abs(t[1] - o) for o in t[2:] if o is not None)
    worst = max(pairs, key=gap) if pairs else None
    if code in CPI_INDEX:
        per, val, why = CPI_INDEX[code]
        check(dict(s["cpi"]).get(per) == val, f"CPI {per} = {val}, as published ({why})")
        print(f"note  CPI vs WEO/WB worst {worst and (worst[0], round(worst[1], 1), worst[2], worst[3])}: a different index")
    else:
      check(bool(pairs) and gap(worst) <= 1.5,
            f"CPI vs WEO PCPIPCH or WB FP.CPI.TOTL.ZG, {len(pairs)} years, worst {worst and (worst[0], round(worst[1], 1), worst[2] and round(worst[2], 1), worst[3] and round(worst[3], 1))}")
    # 1b. the y/y rate against the twelve m/m rates compounded (two IMF
    # series, so a shifted or mislabelled month shows up), within 1 point
    if "cpi_mom" in s:
        mom = dict(s["cpi_mom"])
        diffs = []
        for p, v in s["cpi"]:
            ms = [F.back(p, k) for k in range(12)]
            if all(m in mom for m in ms) and p >= "2016":
                comp = 1.0
                for m in ms:
                    comp *= 1 + mom[m] / 100
                diffs.append((p, v, round((comp - 1) * 100, 1)))
        worst = max(diffs, key=lambda t: abs(t[1] - t[2])) if diffs else None
        check(bool(diffs) and abs(worst[1] - worst[2]) <= 1.0,
              f"CPI y/y vs compounded m/m, {len(diffs)} months, worst {worst}")
    if getattr(cfg, "gdp", "wb") == "weo":
        # v2.0.36: a WEO series cannot be checked against itself; show the gap to the World Bank's
        try:
            wbl = dict(F.worldbank(cfg, "NY.GDP.MKTP.CN"))
            lv = dict(s["gdp_level"])
            gaps = {y: f"{lv[y] * 1e6 / wbl[y] - 1:+.1%}" for y in map(str, YEARS) if y in lv and y in wbl}
            print(f"note  GDP level is the WEO's; against the World Bank: {gaps}")
        except Exception as exc:
            print(f"note  GDP level is the WEO's; no World Bank comparison ({exc})")
    # 2. nominal GDP
    lvl = dict(s["gdp_level"])
    pairs = [(y, lvl[y] * 1e6, weo_gdp[y]) for y in map(str, YEARS) if y in lvl and y in weo_gdp]
    if code in GDP_REF:
        ref = GDP_REF[code]
        check(all(abs(lvl[y] / ref[y] - 1) < ref["tol"] for y in ref if y in lvl), f"GDP level = {ref['source']}")
        pairs = [x for x in pairs if x[0] < ref["from"]]
    elif code in GROWTH_REF:
        pairs = [x for x in pairs if x[0] not in GROWTH_REF[code]]
    worst = max(pairs, key=lambda t: abs(t[1] / t[2] - 1)) if pairs else None
    check(bool(pairs) and abs(worst[1] / worst[2] - 1) <= 0.05,
          f"GDP level vs WEO NGDP, {len(pairs)} years, worst {worst and (worst[0], f'{worst[1] / worst[2] - 1:+.1%}')}")
    # 3. growth
    g = dict(s["gdp_growth"])
    pairs = [(y, g[y], weo_g[y]) for y in map(str, YEARS) if y in g and y in weo_g]
    for y, (val, why) in GROWTH_REF.get(code, {}).items():
        check(g.get(y) == val, f"GDP growth {y} = {val}, as published ({why})")
        pairs = [x for x in pairs if x[0] != y]
    worst = max(pairs, key=lambda t: abs(t[1] - t[2])) if pairs else None
    check(bool(pairs) and abs(worst[1] - worst[2]) <= 1.5,
          f"GDP growth vs WEO NGDP_RPCH, {len(pairs)} years, worst {worst and (worst[0], worst[1], round(worst[2], 1))}")
    if data["series"]["gdp_real"]["freq"] == "quarters":
        q = defaultdict(list)
        for p, v in s["gdp_real"]:
            q[p[:4]].append(v)
        yr = {y: sum(v) for y, v in q.items() if len(v) == 4}
        # v2.0.36: the closer of the WEO and the World Bank (Bosnia 2001: both the QNEA and the World Bank say 2.4%, the WEO 7.5%)
        pairs = [(y, (yr[y] / yr[str(int(y) - 1)] - 1) * 100, weo_g[y]) for y in yr if str(int(y) - 1) in yr and y in weo_g]
        try:
            wbg = dict(F.pct_change(F.worldbank(cfg, "NY.GDP.MKTP.KN"), 1))
        except Exception:
            wbg = {}
        pairs = [(y, a_, min((b_, wbg.get(y, b_)), key=lambda o: abs(a_ - o))) for y, a_, b_ in pairs]
        worst = max(pairs, key=lambda t: abs(t[1] - t[2])) if pairs else None
        check(bool(pairs) and abs(worst[1] - worst[2]) <= 1.5,
              f"QNEA real GDP, annual growth vs WEO, {len(pairs)} years, worst {worst and (worst[0], round(worst[1], 1), round(worst[2], 1))}")
        yoy = dict(s["gdp_growth_yoy"])
        by = dict(s["gdp_real"])
        recompute = all(abs(v - round((by[p] / by[F.back(p, 4)] - 1) * 100, 1)) < 0.05 for p, v in yoy.items())
        check(recompute, "gdp_growth_yoy recomputes from gdp_real")
    elif getattr(cfg, "gdp_yoy", None):   # v2.1.3: a published quarterly rate beside annual real GDP
        mine = {}
        for p, v in s["gdp_growth_yoy"]:
            mine.setdefault(p[:4], []).append(v)
        pairs = [(y, sum(v) / 4, min((weo_g[y], g.get(y, weo_g[y])), key=lambda o: abs(sum(v) / 4 - o))) for y, v in mine.items() if len(v) == 4 and y in weo_g]
        worst = max(pairs, key=lambda t: abs(t[1] - t[2]))
        check(abs(worst[1] - worst[2]) <= 1.0, f"quarterly growth, year average vs WEO or World Bank, {len(pairs)} years, worst {(worst[0], round(worst[1], 1), round(worst[2], 1))}")
    # 4. trade
    if "exports" in s:
        fx = dict(data["fx_to_usd"]["history"])
        # The IMF's annual IMTS "world" totals are partner sums and are
        # incomplete for several of these economies (Oman 2019: a third of
        # the true figure), so the benchmark is the WTO's merchandise trade
        # as the World Bank publishes it.
        for key, ind in (("exports", "TX.VAL.MRCH.CD.WT"), ("imports", "TM.VAL.MRCH.CD.WT")):
            imts = {p: v / 1e6 for p, v in F.worldbank(cfg, ind)}
            mine = annual_sum(s[key], 12)
            late = [(y, mine[y] / fx[y], imts[y]) for y in mine if y > TRADE_LAST_FIRM and y in fx and y in imts]
            for y, a_, b_ in late:
                print(f"note  {key} {y} vs WTO (provisional): {a_ / b_ - 1:+.1%}")
            pairs = [(y, mine[y] / fx[y], imts[y]) for y in mine if y <= TRADE_LAST_FIRM and y in fx and y in imts]
            worst = max(pairs, key=lambda t: abs(t[1] / t[2] - 1)) if pairs else None
            tol, why = TRADE_TOL.get(code, (0.07, ""))
            if why:
                print(f"note  {why}")
            check(bool(pairs) and abs(worst[1] / worst[2] - 1) <= tol,
                  f"{key} (12 months, at the WB annual rate) vs WTO {ind}, {len(pairs)} years, worst {worst and (worst[0], f'{worst[1] / worst[2] - 1:+.1%}')}")
        bal = dict(s["trade_balance"])
        ex, im = dict(s["exports"]), dict(s["imports"])
        check(all(abs(bal[p] - (ex[p] - im[p])) < 0.2 for p in bal), "trade_balance = exports - imports")
    # 5. BIS vs World Bank exchange rate
    try:
        rows = F.bis_rows(f"WS_XRU/1.0/M.{cfg.iso2}.{cfg.cur}.A", "WS_XRU")
        bis = annual_mean([[r["TIME_PERIOD"], float(r["OBS_VALUE"])] for r in rows])
        fx = dict(data["fx_to_usd"]["history"])
        pairs = [(y, bis[y], fx[y]) for y in map(str, YEARS) if y in bis and y in fx]
        worst = max(pairs, key=lambda t: abs(t[1] / t[2] - 1)) if pairs else None
        check(bool(pairs) and abs(worst[1] / worst[2] - 1) <= 0.03,
              f"BIS annual mean vs World Bank rate, {len(pairs)} years, worst {worst and (worst[0], f'{worst[1] / worst[2] - 1:+.1%}')}")
    except Exception as exc:
        print(f"skip  BIS exchange rate ({exc})")
    # every series has a label, unit and frequency, and no duplicate periods
    for k, v in data["series"].items():
        ps = [p for p, _ in v["points"]]
        check(len(ps) == len(set(ps)) and ps == sorted(ps) and v["label"] and v["unit"], f"{k}: sorted, unique, labelled")


if __name__ == "__main__":
    for c in sys.argv[1:]:
        audit(c)
    print(f"\n{fails} failure(s)")
    sys.exit(1 if fails else 0)
