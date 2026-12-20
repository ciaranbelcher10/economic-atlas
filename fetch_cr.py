"""Fetch Costa Rica's economic series and write data-cr.json.

Run:  python3 fetch_cr.py   (FRED is not used)
In GitHub Actions this runs with the other fetchers.

Costa Rica joined the OECD in May 2021, so the OECD republishes INEC's and
the Central Bank of Costa Rica's (BCCR) figures in the shape the site's
other OECD fetchers read. BCCR's own web service needs a registered token,
so it is not called. BIS carries no Costa Rica policy rate; the IMF does.
Probe: tools/probe_country.py CRI CR, 13 Dec 2026. Built v2.0.28 from
fetch_is.py. Run 1 made in the sandbox 13 Dec 2026.

OECD requests run only in this script's oecd_turn group; in the other runs
oecd_turn.check() raises NotThisHour, the series is left out, and
series_guard carries the previous one over.

- gdp_level: OECD quarterly national accounts (DF_QNA), T0102, current
  prices, colones million, seasonally adjusted, quarterly, from 1991.
- gdp_real: DF_QNA T0102, chain-linked volume (PRICE_BASE L), colones
  million, seasonally adjusted.
- gdp_growth / gdp_growth_yoy: DF_QNA T0102 G1 / GY, seasonally adjusted.
- cpi / cpi_mom: INEC's national CPI, the all-items index from the OECD
  (oecd_prices.fetch_cpi_index, monthly), rates computed to one decimal place.
- unemployment: OECD infra-annual labour statistics (DF_IALFS_UNE_M), 15+,
  seasonally adjusted, monthly (INEC's continuous employment survey), from
  August 2010.
- policy_rate: IMF monetary and financial statistics (MFS_IR, MFS166), the
  BCCR's monetary policy rate (TPM), monthly, from March 2006.
- bond_yield_10y: OECD long-term interest rate (DF_FINMARK, IRLT), monthly.
- business_confidence: OECD BCICP, amplitude-adjusted, monthly.
- exports / imports / trade_balance: IMF international trade in goods (ITG),
  exports FOB, imports CIF, US$, converted to colones at the BIS monthly
  average rate (WS_XRU M.CR.CRC.A). The OECD trade dataflow does not answer
  for Costa Rica.
- debt_gdp / deficit: IMF World Economic Outlook via imf_weo.py.
- current_account / fdi: World Bank, annual.
- fx_to_usd: World Bank PA.NUS.FCRF, colones per US$, annual average.
"""
from __future__ import annotations

import redact_stream  # noqa: F401  (v1.7.42: masks api_key= in all output)
import csv
import io
import json
import re
import sys
import time
from datetime import datetime, timezone

import requests

import imf_weo
import oecd_prices
import oecd_turn
import series_guard

ISO3 = "CRI"
OUT_FILE = "data-cr.json"
UA = {"User-Agent": "economic-atlas/0.1 (+https://theeconomicatlas.com)"}
ALLOW_SHRINK: dict = {}

QNA_URL = ("https://sdmx.oecd.org/public/rest/data/OECD.SDD.NAD,DSD_NAMAIN1@DF_QNA,1.1/"
           "Q..CRI..........?format=csvfile&startPeriod=1991-Q1")
LFS_URL = ("https://sdmx.oecd.org/public/rest/data/OECD.SDD.TPS,DSD_LFS@DF_IALFS_UNE_M,1.0/"
           "CRI.UNE_LF_M.._Z.Y._T.Y_GE15..M?format=csvfile")
FINMARK_URL = ("https://sdmx.oecd.org/public/rest/data/OECD.SDD.STES,DSD_STES@DF_FINMARK/"
               "CRI.M.........?format=csvfile&startPeriod=1990-01")
BCI_URL = ("https://sdmx.oecd.org/public/rest/data/OECD.SDD.STES,DSD_STES@DF_CLI/"
           "CRI.M.........?format=csvfile&startPeriod=1990-01")
MFS_URL = ("https://api.imf.org/external/sdmx/3.0/data/dataflow/IMF.STA/MFS_IR/~/"
           "CRI.MFS166_RT_PT_A_PT.M")
ITG_URL = ("https://api.imf.org/external/sdmx/3.0/data/dataflow/IMF.STA/ITG/~/"
           "CRI.*.*.M?c[TIME_PERIOD]=ge:2000-M01")
BIS_FX_AVG_URL = "https://stats.bis.org/api/v2/data/dataflow/BIS/WS_XRU/1.0/M.CR.CRC.A?format=csv"
WB_URL = "https://api.worldbank.org/v2/country/CRI/indicator/{code}?format=json&per_page=200"
OECD_PAUSE = 2

MONTHLY_MAX_AGE = 120
QUARTERLY_MAX_AGE = 230
TRADE_MAX_AGE = 200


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


def norm_period(p: str) -> str:
    """OECD/IMF period labels to the site's: 2026-Q2, 2026-07, 2024."""
    p = (p or "").strip()
    return p.replace("-M", "-")


def pct_change(points: list, lag: int, dp: int = 1) -> list:
    by = dict(points)
    out = []
    for p, v in points:
        back = _back(p, lag)
        if back in by and by[back]:
            out.append([p, round((v / by[back] - 1) * 100, dp)])
    return out


def _back(p: str, n: int) -> str | None:
    if re.fullmatch(r"\d{4}-\d{2}", p):
        t = int(p[:4]) * 12 + int(p[5:]) - 1 - n
        return f"{t // 12}-{t % 12 + 1:02d}"
    if re.fullmatch(r"\d{4}-Q[1-4]", p):
        t = int(p[:4]) * 4 + int(p[6]) - 1 - n
        return f"{t // 4}-Q{t % 4 + 1}"
    return None


def oecd_csv(url: str, tag: str) -> list:
    """Rows of one OECD CSV reply. Only in this script's OECD turn."""
    oecd_turn.check()
    time.sleep(OECD_PAUSE)
    r = requests.get(url, timeout=90, headers=dict(UA, Accept="text/csv"))
    print(f"  [oecd] {tag} status={r.status_code}")
    r.raise_for_status()
    return list(csv.DictReader(io.StringIO(r.text)))


def select(rows: list, value_dp: int | None = None, **want) -> list:
    out = {}
    for row in rows:
        if all((row.get(k) or "") == v for k, v in want.items()):
            try:
                v = float(row.get("OBS_VALUE") or "")
            except ValueError:
                continue
            out[norm_period(row.get("TIME_PERIOD"))] = round(v, value_dp) if value_dp is not None else v
    return sorted([[p, v] for p, v in out.items()])


# ---------------------------------------------------------------- GDP
_QNA: list = []


def qna() -> list:
    if not _QNA:
        _QNA.extend(oecd_csv(QNA_URL, "DF_QNA CRI"))
    return _QNA


def _gdp(price_base: str, transformation: str, unit: str, what: str) -> list:
    pts = select(qna(), 1, TRANSACTION="B1GQ", TABLE_IDENTIFIER="T0102", PRICE_BASE=price_base,
                 ADJUSTMENT="Y", TRANSFORMATION=transformation, UNIT_MEASURE=unit)
    return require_current(pts, QUARTERLY_MAX_AGE, f"OECD QNA {what}")


def fetch_cpi() -> tuple[list, list]:
    oecd_turn.check()
    ix = oecd_prices.fetch_cpi_index(("CRI",), "M", label="CRI")
    if not ix:
        raise ValueError("OECD CPI index: none")
    ix = require_current([[norm_period(p), v] for p, v in ix], MONTHLY_MAX_AGE, "OECD CPI index")
    return pct_change(ix, 12), pct_change(ix, 1)


def fetch_unemployment() -> list:
    pts = select(oecd_csv(LFS_URL, "DF_IALFS_UNE_M CRI M"), 1, MEASURE="UNE_LF_M", ADJUSTMENT="Y",
                 SEX="_T", AGE="Y_GE15", FREQ="M")
    if len(pts) < 120:
        raise ValueError(f"OECD unemployment: only {len(pts)} months")
    bad = [p for p in pts if not 0 < p[1] < 35]
    if bad:
        raise ValueError(f"OECD unemployment: implausible value {bad[0]}")
    return require_current(pts, MONTHLY_MAX_AGE, "OECD unemployment")


def fetch_bond() -> list:
    pts = select(oecd_csv(FINMARK_URL, "DF_FINMARK IRLT CRI"), 2, MEASURE="IRLT")
    return require_current(pts, MONTHLY_MAX_AGE, "OECD IRLT")


def fetch_bci() -> list:
    pts = select(oecd_csv(BCI_URL, "DF_CLI BCICP CRI"), 2, MEASURE="BCICP")
    return require_current(pts, MONTHLY_MAX_AGE, "OECD BCICP")


def fetch_policy_rate() -> list:
    r = requests.get(MFS_URL, timeout=90, headers=dict(UA, Accept="text/csv"))
    print(f"  [imf] MFS_IR CRI MFS166 status={r.status_code}")
    r.raise_for_status()
    pts = select(list(csv.DictReader(io.StringIO(r.text))), 2)
    bad = [p for p in pts if not 0 < p[1] < 30]
    if bad:
        raise ValueError(f"IMF policy rate: implausible value {bad[0]}")
    return require_current(pts, MONTHLY_MAX_AGE, "IMF MFS_IR policy rate")


def fetch_trade() -> dict:
    r = requests.get(BIS_FX_AVG_URL, timeout=60, headers=dict(UA, Accept="text/csv"))
    print(f"  [bis] WS_XRU M.CR.CRC.A status={r.status_code}")
    r.raise_for_status()
    rate = {row["TIME_PERIOD"]: float(row["OBS_VALUE"]) for row in csv.DictReader(io.StringIO(r.text))
            if row.get("OBS_VALUE") not in (None, "", "NaN") and re.fullmatch(r"\d{4}-\d{2}", row.get("TIME_PERIOD", ""))}
    bad = [k for k, v in rate.items() if k >= "2000" and not 250 < v < 800]
    if bad:
        raise ValueError(f"BIS CRC rate: implausible value {bad[0]} {rate[bad[0]]}")
    r = requests.get(ITG_URL, timeout=90, headers=dict(UA, Accept="text/csv"))
    print(f"  [imf-itg] CRI status={r.status_code}")
    r.raise_for_status()
    rows = list(csv.DictReader(io.StringIO(r.text)))
    out = {}
    for key, ind, val in (("exports", "XG", "FOB"), ("imports", "MG", "CIF")):
        usd = select(rows, None, INDICATOR=ind, VALUATION=val, UNIT="USD")
        usd = [[p, v / 1e6] for p, v in usd if re.fullmatch(r"\d{4}-\d{2}", p)]
        bad = [p for p in usd if not 100 < p[1] < 20_000]
        if bad:
            raise ValueError(f"IMF ITG {ind}: implausible month {bad[0]} (US$ million)")
        pts = [[p, round(v * rate[p], 1)] for p, v in usd if p in rate]
        out[key] = require_current(pts, TRADE_MAX_AGE, f"IMF {ind} (colones)")
    common = set(dict(out["exports"])) & set(dict(out["imports"]))
    out = {k: [p for p in v if p[0] in common] for k, v in out.items()}
    m = dict(out["imports"])
    out["trade_balance"] = [[p, round(v - m[p], 1)] for p, v in out["exports"] if p in m]
    if not out["trade_balance"]:
        raise ValueError("IMF trade: no month with exports, imports and a BIS rate")
    return out


def fetch_worldbank(code: str) -> list:
    r = requests.get(WB_URL.format(code=code), timeout=60, headers=UA)
    r.raise_for_status()
    payload = r.json()
    if not isinstance(payload, list) or len(payload) < 2 or not payload[1]:
        raise ValueError(f"World Bank {code}: empty response")
    pts = sorted([[str(d["date"]), round(float(d["value"]), 4)] for d in payload[1]
                  if d.get("value") is not None])
    return require_current(pts, 900, f"World Bank {code}")


SERIES = [
    ("gdp_level", lambda: _gdp("V", "N", "XDC", "nominal GDP"),
     "GDP, current prices, seasonally adjusted (BCCR via OECD quarterly national accounts, T0102)", "CRCm", "quarters"),
    ("gdp_real", lambda: _gdp("L", "N", "XDC", "real GDP"),
     "Real GDP, chain-linked volume, seasonally adjusted (BCCR via OECD, T0102)", "CRCm", "quarters"),
    ("gdp_growth", lambda: _gdp("L", "G1", "PC", "real GDP G1"),
     "Real GDP growth, change on previous quarter, seasonally adjusted (BCCR via OECD, T0102)", "%", "quarters"),
    ("gdp_growth_yoy", lambda: _gdp("L", "GY", "PC", "real GDP GY"),
     "Real GDP growth, change on same quarter a year earlier, seasonally adjusted (BCCR via OECD, T0102)", "%", "quarters"),
    ("unemployment", fetch_unemployment,
     "Unemployment rate, 15+, seasonally adjusted, monthly (INEC continuous employment survey via OECD)", "%", "months"),
    ("policy_rate", fetch_policy_rate,
     "BCCR monetary policy rate (IMF monetary and financial statistics, MFS_IR)", "%", "months"),
    ("bond_yield_10y", fetch_bond, "10-year government bond yield (OECD long-term interest rate, IRLT)", "%", "months"),
    ("business_confidence", fetch_bci,
     "Business confidence (OECD BCICP, amplitude-adjusted, long-term average = 100)", "index", "months"),
    ("trade", fetch_trade, {
        "exports": "Exports of goods, FOB, US$ converted to colones at the BIS monthly average rate (IMF international trade in goods)",
        "imports": "Imports of goods, CIF, US$ converted to colones at the BIS monthly average rate (IMF international trade in goods)",
        "trade_balance": "Trade balance, goods, exports FOB less imports CIF, colones (IMF, converted at the BIS monthly average rate)",
    }, "CRCm", "months"),
    ("debt_gdp", lambda: imf_weo.fetch(ISO3, imf_weo.DEBT), "General government gross debt, % of GDP (IMF WEO)", "%", "years"),
    ("deficit", lambda: imf_weo.fetch(ISO3, imf_weo.DEFICIT), "General government net lending/borrowing, % of GDP (IMF WEO)", "%", "years"),
    ("current_account", lambda: fetch_worldbank("BN.CAB.XOKA.GD.ZS"), "Current account balance, % of GDP (World Bank)", "%", "years"),
    ("fdi", lambda: fetch_worldbank("BX.KLT.DINV.WD.GD.ZS"), "FDI net inflows, % of GDP (World Bank)", "%", "years"),
]
CPI_LABEL = {
    "cpi": "CPI, all items, change on same month a year earlier, from INEC's all-items index (via OECD)",
    "cpi_mom": "CPI, all items, change on previous month, not seasonally adjusted, from INEC's all-items index (via OECD)",
}


def put(out, key, pts, label, unit, freq):
    out["series"][key] = {"label": label, "unit": unit, "freq": freq, "points": pts}
    print(f"  ok  {key:<20} {len(pts):>5} observations ({pts[0][0]} to {pts[-1][0]}, {freq})")


def main() -> int:
    out = {"updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "sample": False, "series": {}}
    failures = []

    def attempt(key, fn):
        try:
            return fn()
        except oecd_turn.NotThisHour as exc:
            print(f"SKIP  {key:<20} {exc}")
        except Exception as exc:
            failures.append(key)
            print(f"FAIL  {key:<20} {exc}")
        return None

    for key, fn, label, unit, freq in SERIES:
        res = attempt(key, fn)
        if isinstance(res, dict):
            for k, pts in res.items():
                put(out, k, pts, label[k], unit, freq)
        elif res:
            put(out, key, res, label, unit, freq)

    rates = attempt("cpi", fetch_cpi)
    if rates:
        put(out, "cpi", rates[0], CPI_LABEL["cpi"], "%", "months")
        put(out, "cpi_mom", rates[1], CPI_LABEL["cpi_mom"], "%", "months")

    try:
        with open(OUT_FILE) as f:
            prev_full = json.load(f)
    except Exception:
        prev_full = {}

    try:
        fx = fetch_worldbank("PA.NUS.FCRF")
        out["fx_to_usd"] = {"pair": "CRC/USD", "rate": fx[-1][1], "as_of": fx[-1][0], "direction": "divide", "history": fx}
        print(f"  ok  fx_to_usd            {fx[-1][1]} colones per US$ ({fx[-1][0]}, World Bank PA.NUS.FCRF annual average)")
    except Exception as exc:
        print(f"FAIL  fx_to_usd            {exc}")
    if not out.get("fx_to_usd") and prev_full.get("fx_to_usd"):
        out["fx_to_usd"] = prev_full["fx_to_usd"]
        print("CARRIED OVER fx_to_usd from previous run")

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


if __name__ == "__main__":
    sys.exit(main())
