"""Fetch Russia's economic series and write data-ru.json.

Run:  python3 fetch_ru.py   (FRED is not used)
In GitHub Actions this runs with the other fetchers.

INTERNATIONAL SOURCES ONLY, by decision (26 Nov 2026): no Bank of Russia,
Rosstat, customs or Ministry of Finance endpoint is ever called. Every series
below comes from the IMF, the BIS or the World Bank. Probe: 26 Nov 2026
(claude/phase5-probe-russia.md); rebuilt on fresh main 13 Dec 2026.
Not served by OECD: OECD stopped most Russian series in 2021-22.

- cpi / cpi_mom: IMF CPI dataflow, all items, the rates as published
  (RUS.CPI._T.YOY_PCH_PA_PT.M and .POP_PCH_PA_PT.M), to one decimal place.
- policy_rate: BIS central bank policy rates, M.RU, the Bank of Russia's key
  rate, from September 2013 (when the key rate replaced the refinancing rate),
  extended past BIS's last monthly value with BIS's daily series.
- gdp_real: IMF quarterly national accounts (QNEA) RUS.B1GQ.Q.NSA.XDC.Q,
  roubles, scaled to million, not seasonally adjusted (the IMF holds no
  seasonally adjusted series for Russia), from 2014-Q1: the price base breaks
  before that.
- gdp_growth_yoy: from gdp_real, change on the same quarter a year earlier.
- exports / imports / trade_balance: IMF international trade in goods (ITG),
  FOB, US$, converted to roubles at the BIS monthly average rate
  (WS_XRU M.RU.RUB.A).
- gdp_level / gdp_growth: World Bank annual national accounts, roubles.
- unemployment / debt_gdp / deficit: IMF World Economic Outlook, actual years.
- current_account / fdi: World Bank, annual.
- fx_to_usd: World Bank PA.NUS.FCRF, roubles per US$, annual average, from
  1996 (fx_config.SERIES_START: the 1998 redenomination restates earlier years).
Not served: 10-year bond yield (no international series is current: IMF
MFS_IR stops June 2024, OECD has none), monthly labour data, business
confidence.
"""
from __future__ import annotations

import redact_stream  # noqa: F401  (v1.7.42: masks api_key= in all output)
import csv
import io
import json
import re
import sys
from datetime import datetime, timezone

import requests

import bis_daily
import imf_weo
import series_guard

ISO3 = "RUS"
OUT_FILE = "data-ru.json"
UA = {"User-Agent": "economic-atlas/0.1 (+https://theeconomicatlas.com)"}
ALLOW_SHRINK: dict = {}
MONTHLY_MAX_AGE = 120
TRADE_MAX_AGE = 200
QUARTERLY_MAX_AGE = 230
KEY_RATE_START = "2013-09"   # the key rate became the Bank of Russia's policy rate on 13 Sep 2013
REAL_GDP_START = "2014-Q1"   # the IMF's real series breaks its price base before 2014
FX_FLOOR = "1996"

IMF = "https://api.imf.org/external/sdmx/3.0/data/dataflow/IMF.STA/"
CPI_YOY_URL = IMF + "CPI/~/RUS.CPI._T.YOY_PCH_PA_PT.M?c[TIME_PERIOD]=ge:2000-M01"
CPI_MOM_URL = IMF + "CPI/~/RUS.CPI._T.POP_PCH_PA_PT.M?c[TIME_PERIOD]=ge:2000-M01"
QNEA_URL = IMF + "QNEA/~/RUS.B1GQ.Q.NSA.XDC.Q?c[TIME_PERIOD]=ge:2000-Q1"
ITG_URL = IMF + "ITG/~/RUS.*.*.M?c[TIME_PERIOD]=ge:2000-M01"
BIS_POLICY_URL = "https://stats.bis.org/api/v2/data/dataflow/BIS/WS_CBPOL/1.0/M.RU?format=csv"
BIS_FX_AVG_URL = "https://stats.bis.org/api/v2/data/dataflow/BIS/WS_XRU/1.0/M.RU.RUB.A?format=csv"
WB_URL = "https://api.worldbank.org/v2/country/RUS/indicator/{code}?format=json&per_page=200"

# ---------------------------------------------------------------- helpers
def _period_end(per: str) -> datetime | None:
    m = re.fullmatch(r"(\d{4})-(\d{2})", per)
    if m:
        y, mo = int(m.group(1)), int(m.group(2))
        return datetime(y + (mo == 12), mo % 12 + 1, 1, tzinfo=timezone.utc)
    m = re.fullmatch(r"(\d{4})-Q([1-4])", per)
    if m:
        y, q = int(m.group(1)), int(m.group(2))
        return datetime(y + (q == 4), (q * 3) % 12 + 1, 1, tzinfo=timezone.utc)
    if re.fullmatch(r"\d{4}", per):
        return datetime(int(per) + 1, 1, 1, tzinfo=timezone.utc)
    return None


def require_current(points: list, max_days: int, what: str) -> list:
    if not points:
        raise ValueError(f"{what}: no observations")
    end = _period_end(points[-1][0])
    if end and (datetime.now(timezone.utc) - end).days > max_days:
        raise ValueError(f"{what}: series ends {points[-1][0]}, too old to show as current")
    return points


def _back(p: str, n: int) -> str | None:
    if re.fullmatch(r"\d{4}-\d{2}", p):
        t = int(p[:4]) * 12 + int(p[5:]) - 1 - n
        return f"{t // 12}-{t % 12 + 1:02d}"
    if re.fullmatch(r"\d{4}-Q[1-4]", p):
        t = int(p[:4]) * 4 + int(p[6]) - 1 - n
        return f"{t // 4}-Q{t % 4 + 1}"
    if re.fullmatch(r"\d{4}", p):
        return str(int(p) - n)
    return None


def pct_change(points: list, lag: int, dp: int = 1) -> list:
    by = dict(points)
    out = []
    for p, v in points:
        back = _back(p, lag)
        if back in by and by[back]:
            out.append([p, round((v / by[back] - 1) * 100, dp)])
    return out


def imf_csv(url: str, tag: str) -> list:
    r = requests.get(url, timeout=90, headers=dict(UA, Accept="text/csv"))
    print(f"  [imf] {tag} status={r.status_code}")
    r.raise_for_status()
    return list(csv.DictReader(io.StringIO(r.text)))


def monthly(rows: list, match: dict) -> list:
    pts = {}
    for row in rows:
        if any(row.get(k) != v for k, v in match.items()):
            continue
        per = (row.get("TIME_PERIOD") or "").replace("-M", "-")
        try:
            v = float(row.get("OBS_VALUE") or "")
        except ValueError:
            continue
        if re.fullmatch(r"\d{4}-\d{2}", per):
            pts[per] = v
    return sorted([[p, v] for p, v in pts.items()])


def fetch_worldbank(code: str, max_days: int = 900) -> list:
    r = requests.get(WB_URL.format(code=code), timeout=60, headers=UA)
    r.raise_for_status()
    payload = r.json()
    if not isinstance(payload, list) or len(payload) < 2 or not payload[1]:
        raise ValueError(f"World Bank {code}: empty response")
    pts = sorted([[str(d["date"]), round(float(d["value"]), 4)] for d in payload[1]
                  if d.get("value") is not None])
    return require_current(pts, max_days, f"World Bank {code}")


def put(out, key, pts, label, unit, freq):
    out["series"][key] = {"label": label, "unit": unit, "freq": freq, "points": pts}
    print(f"  ok  {key:<20} {len(pts):>5} observations ({pts[0][0]} to {pts[-1][0]}, {freq})")


def write(out: dict, prev_full: dict, failures: list) -> int:
    series_guard.apply_guard(out["series"], prev_full.get("series", {}), allow_shrink=ALLOW_SHRINK)
    if not out["series"]:
        print("\nNothing fetched.")
        return 1
    prev_meta = prev_full.get("new_points_meta") or {}
    new_meta = {}
    for k, v in out["series"].items():
        period = v["points"][-1][0]
        prior = prev_meta.get(k)
        same = prior and prior.get("period") == period
        new_meta[k] = {"period": period, "first_seen": prior["first_seen"] if same else out["updated"]}
    out["new_points_meta"] = new_meta
    out["new_points"] = {k: m["period"] for k, m in new_meta.items() if m["first_seen"] == out["updated"]}
    with open(OUT_FILE, "w") as f:
        json.dump(out, f)
    print(f"\nWrote {OUT_FILE} with {len(out['series'])} series.")
    if failures:
        print(f"Missing: {', '.join(failures)} (carried over where a previous run had them).")
    return 0


def run(series: list, extra) -> int:
    out = {"updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "sample": False, "series": {}}
    failures = []
    for key, fn, label, unit, freq in series:
        try:
            res = fn()
        except Exception as exc:
            failures.append(key)
            print(f"FAIL  {key:<20} {exc}")
            continue
        if isinstance(res, dict):
            for k, pts in res.items():
                put(out, k, pts, label[k], unit, freq)
        elif res:
            put(out, key, res, label, unit, freq)
    try:
        with open(OUT_FILE) as f:
            prev_full = json.load(f)
    except Exception:
        prev_full = {}
    extra(out, prev_full)
    return write(out, prev_full, failures)


# ---------------------------------------------------------------- BCRP
MESES = {"Ene": 1, "Feb": 2, "Mar": 3, "Abr": 4, "May": 5, "Jun": 6,
         "Jul": 7, "Ago": 8, "Sep": 9, "Set": 9, "Oct": 10, "Nov": 11, "Dic": 12}


# ---------------------------------------------------------------- series
def quarterly(rows: list) -> list:
    pts = {}
    for row in rows:
        per = (row.get("TIME_PERIOD") or "").replace("-Q", "-Q")
        try:
            v = float(row.get("OBS_VALUE") or "")
        except ValueError:
            continue
        if re.fullmatch(r"\d{4}-Q[1-4]", per):
            pts[per] = v
    return sorted([[p, v] for p, v in pts.items()])


def _q_back(p: str, n: int) -> str:
    t = int(p[:4]) * 4 + int(p[-1]) - 1 - n
    return f"{t // 4}-Q{t % 4 + 1}"


def fetch_gdp_real() -> list:
    pts = [[p, round(v / 1e6, 1)] for p, v in quarterly(imf_csv(QNEA_URL, "QNEA RUS real")) if p >= REAL_GDP_START]
    bad = [p for p in pts if not 5_000_000 < p[1] < 200_000_000]
    if bad:
        raise ValueError(f"IMF real GDP: implausible quarter {bad[0]} (RUB million)")
    return require_current(pts, QUARTERLY_MAX_AGE, "IMF QNEA real GDP")


def fetch_gdp_growth_yoy() -> list:
    by = dict(fetch_gdp_real())
    out = [[p, round((v / by[_q_back(p, 4)] - 1) * 100, 1)] for p, v in sorted(by.items()) if _q_back(p, 4) in by]
    bad = [p for p in out if not -25 < p[1] < 25]
    if bad:
        raise ValueError(f"GDP growth y/y: implausible quarter {bad[0]}")
    return out


def _bis(url: str, tag: str) -> list:
    r = requests.get(url, timeout=60, headers=dict(UA, Accept="text/csv"))
    print(f"  [bis] {tag} status={r.status_code}")
    r.raise_for_status()
    return [row for row in csv.DictReader(io.StringIO(r.text)) if row.get("OBS_VALUE") not in (None, "", "NaN")]


def fetch_policy_rate() -> list:
    pts = sorted([[row["TIME_PERIOD"], float(row["OBS_VALUE"])] for row in _bis(BIS_POLICY_URL, "WS_CBPOL M.RU")])
    pts = [p for p in pts if p[0] >= KEY_RATE_START]
    pts = bis_daily.extend(pts, "RU", "key rate")
    bad = [p for p in pts if not (0 < p[1] < 40)]
    if bad:
        raise ValueError(f"BIS key rate: implausible value {bad[0]}")
    return require_current(pts, MONTHLY_MAX_AGE, "BIS key rate")


def fetch_trade() -> dict:
    rate = {row["TIME_PERIOD"]: float(row["OBS_VALUE"]) for row in _bis(BIS_FX_AVG_URL, "WS_XRU M.RU.RUB.A")
            if re.fullmatch(r"\d{4}-\d{2}", row.get("TIME_PERIOD", ""))}
    bad = [k for k, v in rate.items() if k >= "1999" and not 5 < v < 200]
    if bad:
        raise ValueError(f"BIS RUB rate: implausible value {bad[0]} {rate[bad[0]]}")
    rows = imf_csv(ITG_URL, "ITG RUS")
    out = {}
    for key, ind in (("exports", "XG"), ("imports", "MG")):
        usd = monthly(rows, {"INDICATOR": ind, "VALUATION": "FOB", "UNIT": "USD"})
        if not usd:
            raise ValueError(f"IMF ITG {ind}/FOB/USD: no rows")
        usd = [[p, v / 1e6] for p, v in usd]
        bad = [p for p in usd if not 1_000 < p[1] < 100_000]
        if bad:
            raise ValueError(f"IMF ITG {ind}: implausible month {bad[0]} (US$ million)")
        pts = [[p, round(v * rate[p], 1)] for p, v in usd if p in rate]
        out[key] = require_current(pts, TRADE_MAX_AGE, f"IMF {ind} (roubles)")
    common = set(dict(out["exports"])) & set(dict(out["imports"]))
    out = {k: [p for p in v if p[0] in common] for k, v in out.items()}
    m = dict(out["imports"])
    out["trade_balance"] = [[p, round(v - m[p], 1)] for p, v in out["exports"] if p in m]
    if not out["trade_balance"]:
        raise ValueError("IMF trade: no month with exports, imports and a BIS rate")
    return out


def wb_scaled(code: str) -> list:
    return [[p, round(v / 1e6, 1)] for p, v in fetch_worldbank(code) if p >= FX_FLOOR]


def fetch_gdp_growth() -> list:
    return pct_change(fetch_worldbank("NY.GDP.MKTP.KN"), 1)


def imf_rate(url: str, tag: str) -> list:
    pts = [[p, round(v, 1)] for p, v in monthly(imf_csv(url, tag), {})]
    return require_current(pts, MONTHLY_MAX_AGE, f"IMF {tag}")


SERIES = [
    ("cpi", lambda: imf_rate(CPI_YOY_URL, "CPI RUS y/y"),
     "CPI, all items, change on same month a year earlier (IMF CPI)", "%", "months"),
    ("cpi_mom", lambda: imf_rate(CPI_MOM_URL, "CPI RUS m/m"),
     "CPI, all items, change on previous month, not seasonally adjusted (IMF CPI)", "%", "months"),
    ("policy_rate", fetch_policy_rate,
     "Bank of Russia key rate (BIS central bank policy rates, M.RU, from September 2013)", "%", "months"),
    ("gdp_real", fetch_gdp_real,
     "Real GDP, roubles, not seasonally adjusted, from 2014 (IMF quarterly national accounts)", "RUBm", "quarters"),
    ("gdp_growth_yoy", fetch_gdp_growth_yoy,
     "Real GDP growth, change on same quarter a year earlier (IMF quarterly national accounts)", "%", "quarters"),
    ("trade", fetch_trade, {
        "exports": "Exports of goods, FOB, US$ converted to roubles at the BIS monthly average rate (IMF international trade in goods)",
        "imports": "Imports of goods, FOB, US$ converted to roubles at the BIS monthly average rate (IMF international trade in goods)",
        "trade_balance": "Trade balance, goods, exports less imports, both FOB, roubles (IMF, converted at the BIS monthly average rate)",
    }, "RUBm", "months"),
    ("gdp_level", lambda: wb_scaled("NY.GDP.MKTP.CN"), "GDP, current prices, annual, from 1996 (World Bank)", "RUBm", "years"),
    ("gdp_growth", fetch_gdp_growth, "Real GDP growth, change on previous year (World Bank)", "%", "years"),
    ("unemployment", lambda: imf_weo.fetch(ISO3, "LUR"),
     "Unemployment rate, national definition, annual, actual years (IMF World Economic Outlook, LUR)", "%", "years"),
    ("debt_gdp", lambda: imf_weo.fetch(ISO3, imf_weo.DEBT), "General government gross debt, % of GDP (IMF WEO)", "%", "years"),
    ("deficit", lambda: imf_weo.fetch(ISO3, imf_weo.DEFICIT), "General government net lending/borrowing, % of GDP (IMF WEO)", "%", "years"),
    ("current_account", lambda: fetch_worldbank("BN.CAB.XOKA.GD.ZS"), "Current account balance, % of GDP (World Bank)", "%", "years"),
    ("fdi", lambda: fetch_worldbank("BX.KLT.DINV.WD.GD.ZS"), "FDI net inflows, % of GDP (World Bank)", "%", "years"),
]


def extra(out: dict, prev_full: dict) -> None:
    try:
        fx = [p for p in fetch_worldbank("PA.NUS.FCRF") if p[1] > 0]
        out["fx_to_usd"] = {"pair": "RUB/USD", "rate": fx[-1][1], "as_of": fx[-1][0], "direction": "divide", "history": fx,
                           # Dollarise leaves out pre-1996 years (fx_config.SERIES_START)
                           "floor": FX_FLOOR}
        print(f"  ok  fx_to_usd            {fx[-1][1]} roubles per US$ ({fx[-1][0]}, World Bank PA.NUS.FCRF annual average)")
    except Exception as exc:
        print(f"FAIL  fx_to_usd            {exc}")
    if not out.get("fx_to_usd") and prev_full.get("fx_to_usd"):
        out["fx_to_usd"] = prev_full["fx_to_usd"]
        print("CARRIED OVER fx_to_usd from previous run")


def main() -> int:
    return run(SERIES, extra)


if __name__ == "__main__":
    sys.exit(main())
