"""Shared fetcher for economies built from international sources only
(v2.0.29, 20 Dec 2026). Each fetch_<cc>.py holds one Config and calls run().

The pattern is fetch_ru.py's (v2.0.28), made generic so that every v2.0.29
economy gets the same guards:
- every series must be current (require_current), or it is left out and the
  previous run's copy is carried over by series_guard;
- every level is checked for zeros, negatives and month-to-month jumps of
  more than JUMP_FACTOR; every rate is checked against a plausible band;
- IMF World Economic Outlook years are actuals only (imf_weo), and an
  unemployment series is shown only if its last actual year is recent;
- no national-office or central-bank host is ever called: IMF, BIS, the World
  Bank and Eurostat only (tools/test_intl_fetch.py checks every fetch_<cc>.py).

Sources, by key:
- cpi / cpi_mom: IMF CPI dataflow, all items, the rates as published; or,
  where the IMF's monthly series is not current, the World Bank's annual
  inflation (FP.CPI.TOTL.ZG), and then no cpi_mom.
  Serbia (v2.1.3): Eurostat's monthly HICP, the harmonised index (prc_hicp_minr).
- policy_rate: BIS central bank policy rates (WS_CBPOL, extended with BIS's
  daily series) or IMF MFS_IR MFS166 (monetary policy-related rate).
- gdp_real: IMF quarterly national accounts (QNEA), volume, in the stated
  adjustment, with gdp_growth_yoy (change on the same quarter a year
  earlier, whatever the adjustment); otherwise World Bank NY.GDP.MKTP.KN, annual.
  North Macedonia (v2.1.3): annual, plus Eurostat's published quarterly growth rate (namq_10_gdp).
- exports / imports / trade_balance: IMF international trade in goods (ITG),
  US$, converted to local currency at the BIS monthly average rate.
- gdp_level, gdp_growth, current_account, fdi, fx_to_usd: World Bank; where
  the World Bank's GDP series breaks (Uzbekistan from 2017), gdp_level,
  gdp_real and gdp_growth come from the IMF WEO instead (gdp="weo").
- unemployment: IMF WEO LUR, or the World Bank's ILO modelled estimate; Eurostat's
  Labour Force Survey rate, monthly (une_rt_m) or quarterly (une_rt_q), where it has one (v2.1.3).
- debt_gdp, deficit: IMF WEO, actual years.
- Cuba (v2.1.5) is not an IMF member: cpi="eclac" (the national index as CEPALSTAT, the
  UN's Latin American database, republishes it), trade="wto" (annual totals in US$), and
  fx=False: no exchange rate, so nothing is converted. omit= names series no source has.
"""
from __future__ import annotations

import redact_stream  # noqa: F401
import csv
import io
import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone

import time

import requests

import bis_daily
import eurostat_retry  # noqa: F401  (retries Eurostat; see that module)
import imf_weo
import series_guard

UA = {"User-Agent": "economic-atlas/0.1 (+https://theeconomicatlas.com)"}
IMF = "https://api.imf.org/external/sdmx/3.0/data/dataflow/IMF.STA/"
BIS = "https://stats.bis.org/api/v2/data/dataflow/BIS/"
EUROSTAT = "https://ec.europa.eu/eurostat/api/dissemination/statistics/1.0/data/"
ECLAC = "https://api-cepalstat.cepal.org/cepalstat/api/v1/indicator/{ind}/data?members={member}&lang=en&format=json&in=1"
WB_URL = "https://api.worldbank.org/v2/country/{iso3}/indicator/{code}?format=json&per_page=200"
MONTHLY_MAX_AGE = 120
TRADE_MAX_AGE = 200
QUARTERLY_MAX_AGE = 230
ANNUAL_MAX_AGE = 900       # a World Bank or WEO year: the last full year is fine
LUR_MAX_YEARS = 3          # WEO unemployment older than this many years is not shown
JUMP_FACTOR = 5.0          # a level that moves more than 5x between periods is rejected
TRADE_JUMP_FACTOR = 8.0    # monthly goods trade: Bangladesh's exports fell 5.3x in April 2020 (real)


@dataclass
class Config:
    name: str                      # "Ukraine"
    iso3: str                      # "UKR"
    iso2: str                      # "UA" (BIS code)
    cur: str                       # "UAH"
    cur_word: str                  # "hryvnias" (labels: "converted to hryvnias")
    out: str                       # "data-ua.json"
    cpi: str = "imf"               # "imf" monthly, "wb" annual, "weo" annual (v2.0.31, Sri Lanka) or "hicp" monthly (v2.1.3, Serbia)
    policy: tuple | None = None    # ("bis"|"mfs", start "YYYY-MM", "label", max_pct)
    qnea: tuple | None = None      # ("SA"|"NSA", start "YYYY-Qn") or None -> World Bank annual
    trade: tuple | str | None = None     # (exports valuation, imports valuation), e.g. ("FOB", "CIF")
    trade_start: str = "2000-01"   # first month, after any gap in the IMF's series
    unemployment: str = "weo"      # "weo", "wb", "une_rt_m" or "une_rt_q" (Eurostat, v2.1.3)
    gdp_yoy: str | None = None     # "eurostat": quarterly growth beside annual real GDP (v2.1.3, North Macedonia)
    cpi_start: str = "2000-01"  # v2.0.36: first month of the y/y rate (Nepal: 2007-08, see fetch_np.py)
    cpi_mom_start: str = "2000-01"  # v2.0.31: first month of cpi_mom (Ghana: 2013, see fetch_gh.py)
    gdp: str = "wb"                # annual GDP level/real/growth: "wb" or "weo" (where WB's series breaks)
    fx_floor: str | None = None    # first year of fx_to_usd (and so of "Dollarise")
    level_floor: str | None = None # first year of the annual level series; defaults to fx_floor
    nominal_floor: str | None = None  # v2.1.5: first year of nominal GDP alone (Cuba: 2021, see fetch_cu.py)
    eclac_member: int | None = None   # v2.1.5: the economy's member id in CEPALSTAT
    fx: bool = True                # v2.1.5: False = no usable exchange rate; the page has no US$ conversion
    omit: tuple = ()               # v2.1.5: standard series that no source publishes for this economy
    allow_shrink: dict = field(default_factory=dict)

    @property
    def lfloor(self) -> str | None:
        return self.level_floor or self.fx_floor

    @property
    def unit(self) -> str:
        return f"{self.cur}m"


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


def require_current(points: list, max_days: int, what: str, now: datetime | None = None) -> list:
    if not points:
        raise ValueError(f"{what}: no observations")
    end = _period_end(points[-1][0])
    now = now or datetime.now(timezone.utc)
    if end and (now - end).days > max_days:
        raise ValueError(f"{what}: series ends {points[-1][0]}, too old to show as current")
    return points


def back(p: str, n: int) -> str | None:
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
        b = back(p, lag)
        if b in by and by[b]:
            out.append([p, round((v / by[b] - 1) * 100, dp)])
    return out


def check_level(points: list, what: str, factor: float = JUMP_FACTOR) -> list:
    """No zero or negative values, no jump of more than JUMP_FACTOR between
    consecutive observations (catches a unit or scale switch mid-series)."""
    for p, v in points:
        if v <= 0:
            raise ValueError(f"{what}: non-positive value at {p}")
    for (p0, v0), (p1, v1) in zip(points, points[1:]):
        if max(v0, v1) / min(v0, v1) > factor:
            raise ValueError(f"{what}: jump of more than {factor}x from {p0} to {p1}")
        if back(p1, 1) != p0:
            raise ValueError(f"{what}: gap between {p0} and {p1}")
    return points


def check_band(points: list, lo: float, hi: float, what: str) -> list:
    bad = [p for p in points if not lo < p[1] < hi]
    if bad:
        raise ValueError(f"{what}: implausible value {bad[0]}")
    return points


def imf_rows(path: str, tag: str) -> list:
    r = requests.get(IMF + path, timeout=120, headers=dict(UA, Accept="text/csv"))
    print(f"  [imf] {tag} status={r.status_code}")
    r.raise_for_status()
    return list(csv.DictReader(io.StringIO(r.text)))


def by_period(rows: list, match: dict, pattern: str) -> list:
    pts = {}
    for row in rows:
        if any(row.get(k) != v for k, v in match.items()):
            continue
        per = (row.get("TIME_PERIOD") or "").replace("-M", "-")
        try:
            v = float(row.get("OBS_VALUE") or "")
        except ValueError:
            continue
        if re.fullmatch(pattern, per):
            if per in pts and pts[per] != v:
                raise ValueError(f"two different values for {per} in one IMF reply ({match})")
            pts[per] = v
    return sorted([[p, v] for p, v in pts.items()])


def monthly(rows: list, match: dict) -> list:
    return by_period(rows, match, r"\d{4}-\d{2}")


def quarterly(rows: list, match: dict | None = None) -> list:
    return by_period(rows, match or {}, r"\d{4}-Q[1-4]")


def bis_rows(path: str, tag: str) -> list:
    r = requests.get(BIS + path + "?format=csv", timeout=60, headers=dict(UA, Accept="text/csv"))
    print(f"  [bis] {tag} status={r.status_code}")
    r.raise_for_status()
    return [row for row in csv.DictReader(io.StringIO(r.text)) if row.get("OBS_VALUE") not in (None, "", "NaN")]


def worldbank(cfg: Config, code: str, max_days: int = ANNUAL_MAX_AGE) -> list:
    r = requests.get(WB_URL.format(iso3=cfg.iso3, code=code), timeout=60, headers=UA)
    r.raise_for_status()
    payload = r.json()
    if not isinstance(payload, list) or len(payload) < 2 or not payload[1]:
        raise ValueError(f"World Bank {code}: empty response")
    pts = sorted([[str(d["date"]), round(float(d["value"]), 4)] for d in payload[1]
                  if d.get("value") is not None])
    return require_current(pts, max_days, f"World Bank {code}")


def eurostat(dataset: str, max_days: int, **dims) -> list:
    """v2.1.3: one Eurostat series. The query must pin every dimension but time."""
    for wait in (0, 5, 15):   # its API answers some requests with a passing 500
        time.sleep(wait)
        r = requests.get(EUROSTAT + dataset, params={"format": "JSON", "lang": "EN", **dims}, headers=UA, timeout=60)
        print(f"  [eurostat] {dataset} {dims.get('geo')} status={r.status_code}")
        if r.status_code < 500:
            break
    r.raise_for_status()
    j = r.json()
    if j["id"][-1] != "time" or any(n != 1 for n in j["size"][:-1]):
        raise ValueError(f"Eurostat {dataset}: expected one series, got dimensions {j['size']}")
    vals = j.get("value") or {}
    pts = sorted([p, float(vals[str(i)])] for p, i in j["dimension"]["time"]["category"]["index"].items() if vals.get(str(i)) is not None)
    have = {p for p, _ in pts}
    for p, _ in pts[1:]:
        if back(p, 1) not in have:
            raise ValueError(f"Eurostat {dataset}: gap before {p}")
    return require_current(pts, max_days, f"Eurostat {dataset}")


# ---------------------------------------------------------------- series
def cpi_hicp(cfg: Config) -> dict:
    out = {}
    for key, unit in (("cpi", "RCH_A"), ("cpi_mom", "RCH_M")):
        out[key] = check_band(eurostat("prc_hicp_minr", MONTHLY_MAX_AGE, geo=cfg.iso2, coicop18="TOTAL", unit=unit), -30, 100, f"HICP {key}")
    cpi_cross_check(cfg, out["cpi"], "Eurostat HICP")
    return out


def cpi_imf(cfg: Config) -> dict:
    out = {}
    for key, tr in (("cpi", "YOY_PCH_PA_PT"), ("cpi_mom", "POP_PCH_PA_PT")):
        rows = imf_rows(f"CPI/~/{cfg.iso3}.CPI._T.{tr}.M?c[TIME_PERIOD]=ge:2000-M01", f"CPI {cfg.iso3} {key}")
        pts = [[p, round(v, 1)] for p, v in monthly(rows, {"COICOP_1999": "_T", "TYPE_OF_TRANSFORMATION": tr})]
        lo, hi = (-30, 400) if key == "cpi" else (-30, 100)
        check_band(pts, lo, hi, f"IMF CPI {key}")
        first = cfg.cpi_mom_start if key == "cpi_mom" else cfg.cpi_start
        pts = [p for p in pts if p[0] >= first]
        out[key] = require_current(pts, MONTHLY_MAX_AGE, f"IMF CPI {key}")
    cpi_cross_check(cfg, out["cpi"])
    return out


def eclac_index(payload: dict, iso3: str) -> list:
    """v2.1.5: [[YYYY-MM, index]] from one CEPALSTAT monthly CPI reply (indicator 365)."""
    body = payload["body"]
    dims = {d["name"]: d for d in body["dimensions"]}
    months = {m["id"]: int(m["order"]) for m in dims["Months"]["members"]}
    years = {m["id"]: m["name"] for m in dims["Years__ESTANDAR"]["members"]}
    my, yy = f"dim_{dims['Months']['id']}", f"dim_{dims['Years__ESTANDAR']['id']}"
    out = {}
    for row in body["data"]:
        if row["iso3"] != iso3:
            raise ValueError(f"CEPALSTAT: row for {row['iso3']}, expected {iso3}")
        mo = months[row[my]]
        if not 1 <= mo <= 12:
            raise ValueError(f"CEPALSTAT: month {mo}")
        per, v = f"{years[row[yy]]}-{mo:02d}", float(row["value"])
        if out.get(per, v) != v:
            raise ValueError(f"CEPALSTAT: two values for {per}")
        out[per] = v
    return sorted([p, v] for p, v in out.items())


def cpi_eclac(cfg: Config) -> dict:
    r = requests.get(ECLAC.format(ind=365, member=cfg.eclac_member), timeout=90, headers=UA)
    print(f"  [eclac] CPI {cfg.iso3} status={r.status_code}")
    r.raise_for_status()
    idx = eclac_index(r.json(), cfg.iso3)
    out = {}
    for key, lag, hi in (("cpi", 12, 400), ("cpi_mom", 1, 100)):
        pts = [p for p in pct_change(idx, lag) if p[0] >= cfg.cpi_start]
        check_band(pts, -30, hi, f"CEPALSTAT {key}")
        out[key] = require_current(pts, MONTHLY_MAX_AGE, f"CEPALSTAT {key}")
    return out


CROSS_YEARS = 8        # v2.0.31: last full years checked
CROSS_TOL = 2.5        # points
# Economies whose WEO inflation is on fiscal years, so the calendar-year average is
# compared with the World Bank's instead.
WEO_FISCAL = {"BGD", "ETH"}


def cpi_cross_check(cfg: Config, monthly_yoy: list, what: str = "IMF CPI") -> None:
    """v2.0.31: the year's average of the IMF's monthly y/y rates must agree, within
    CROSS_TOL points, with the IMF WEO's annual inflation (the World Bank's for the
    fiscal-year economies in WEO_FISCAL), for each of the last CROSS_YEARS full years.
    Catches a break in the IMF's index, which the series cannot show on its own: Sri
    Lanka's reads -10.4% for January 2025 where the official NCPI was -4.0%. The World
    Bank's annual figure is not used as the reference elsewhere because it is derived
    from the same IMF series and carries the same break."""
    by = {}
    for p, v in monthly_yoy:
        by.setdefault(p[:4], []).append(v)
    mine = {y: sum(v) / 12 for y, v in by.items() if len(v) == 12}
    years = sorted(mine)[-CROSS_YEARS:]
    if cfg.iso3 in WEO_FISCAL:
        ref, name = dict(worldbank(cfg, "FP.CPI.TOTL.ZG")), "World Bank"
    else:
        ref, name = dict(imf_weo.fetch(cfg.iso3, "PCPIPCH") or []), "IMF WEO"
    checked = [y for y in years if y in ref]
    if not checked:
        raise ValueError(f"{what}: no {name} annual inflation to check it against")
    for y in checked:
        if abs(mine[y] - ref[y]) > CROSS_TOL:
            raise ValueError(f"{what} {y} average {mine[y]:.1f}% disagrees with the {name}'s {ref[y]:.1f}% "
                             f"by more than {CROSS_TOL} points: a break in the index?")
    print(f"  ok  CPI cross-check: {len(checked)} years within {CROSS_TOL} points of the {name}")


def cpi_weo(cfg: Config) -> list:
    pts = [[p, round(v, 1)] for p, v in weo(cfg, "PCPIPCH") if not cfg.lfloor or p >= cfg.lfloor]
    return check_band(pts, -30, 400, "IMF WEO inflation")


def cpi_wb(cfg: Config) -> list:
    pts = [[p, round(v, 1)] for p, v in worldbank(cfg, "FP.CPI.TOTL.ZG")]
    if cfg.lfloor:
        pts = [p for p in pts if p[0] >= cfg.lfloor]
    return check_band(pts, -30, 400, "World Bank inflation")


def policy_rate(cfg: Config) -> list:
    kind, start, _label, top = cfg.policy
    if kind == "bis":
        pts = sorted([[r["TIME_PERIOD"], float(r["OBS_VALUE"])] for r in bis_rows(f"WS_CBPOL/1.0/M.{cfg.iso2}", "WS_CBPOL")])
        pts = [p for p in pts if p[0] >= start]
        pts = bis_daily.extend(pts, cfg.iso2, "policy rate")
    else:
        rows = imf_rows(f"MFS_IR/~/{cfg.iso3}.MFS166_RT_PT_A_PT.M", f"MFS_IR {cfg.iso3} MFS166")
        pts = [[p, round(v, 2)] for p, v in monthly(rows, {}) if p >= start]
    check_band(pts, 0, top, "policy rate")
    return require_current(pts, MONTHLY_MAX_AGE, "policy rate")


def gdp_quarterly(cfg: Config) -> dict:
    adj, start = cfg.qnea
    rows = imf_rows(f"QNEA/~/{cfg.iso3}.B1GQ.Q.{adj}.XDC.Q?c[TIME_PERIOD]=ge:2000-Q1", f"QNEA {cfg.iso3} {adj}")
    pts = [[p, round(v / 1e6, 1)] for p, v in quarterly(rows, {"S_ADJUSTMENT": adj, "PRICE_TYPE": "Q"}) if p >= start]
    check_level(pts, "IMF QNEA real GDP")
    require_current(pts, QUARTERLY_MAX_AGE, "IMF QNEA real GDP")
    by = dict(pts)
    missing = [p for p in pts if back(p[0], 1) not in by and p is not pts[0]]
    if missing:
        raise ValueError(f"IMF QNEA real GDP: gap before {missing[0][0]}")
    out = {"gdp_real": pts}
    yoy = check_band(pct_change(pts, 4), -40, 40, "GDP growth y/y")
    out["gdp_growth_yoy"] = yoy
    return out


def gdp_growth_eurostat(cfg: Config) -> dict:
    """v2.1.3: Eurostat's published growth rate, not one worked out from its volume levels: North
    Macedonia's levels drop about 2% at 2018-Q1, a break the published rates do not have (2018: the
    levels give 0.6%, the published rates 2.7%, the World Bank 2.9%). So the levels are never used."""
    pts = check_band(eurostat("namq_10_gdp", QUARTERLY_MAX_AGE, geo=cfg.iso2, na_item="B1GQ", unit="CLV_PCH_SM", s_adj="SCA"), -40, 40, "GDP growth y/y")
    by = {}
    for p, v in pts:
        by.setdefault(p[:4], []).append(v)
    for y, v in pct_change(worldbank(cfg, "NY.GDP.MKTP.KN"), 1):
        if len(by.get(y, [])) == 4 and abs(sum(by[y]) / 4 - v) > 1.5:
            raise ValueError(f"Eurostat GDP growth {y} averages {sum(by[y]) / 4:.1f}%, the World Bank has {v}%")
    return {"gdp_growth_yoy": pts}


def gdp_real_annual(cfg: Config) -> list:
    pts = [[p, round(v / 1e6, 1)] for p, v in worldbank(cfg, "NY.GDP.MKTP.KN") if not cfg.lfloor or p >= cfg.lfloor]
    return check_level(pts, "World Bank real GDP")


def trade(cfg: Config) -> dict:
    xval, mval = cfg.trade
    rate = {r["TIME_PERIOD"]: float(r["OBS_VALUE"]) for r in bis_rows(f"WS_XRU/1.0/M.{cfg.iso2}.{cfg.cur}.A", f"WS_XRU {cfg.cur}")
            if re.fullmatch(r"\d{4}-\d{2}", r.get("TIME_PERIOD", ""))}
    rows = imf_rows(f"ITG/~/{cfg.iso3}.*.*.M?c[TIME_PERIOD]=ge:2000-M01", f"ITG {cfg.iso3}")
    out = {}
    for key, ind, val in (("exports", "XG", xval), ("imports", "MG", mval)):
        usd = [p for p in monthly(rows, {"INDICATOR": ind, "VALUATION": val, "UNIT": "USD"}) if p[0] >= cfg.trade_start]
        if not usd:
            raise ValueError(f"IMF ITG {ind}/{val}/USD: no rows")
        usd = check_level([[p, v / 1e6] for p, v in usd], f"IMF ITG {ind} (US$)", TRADE_JUMP_FACTOR)
        used = sorted([p, rate[p]] for p, _ in usd if p in rate)
        check_level(used, f"BIS {cfg.cur} rate")
        pts = [[p, round(v * rate[p], 1)] for p, v in usd if p in rate]
        out[key] = require_current(pts, TRADE_MAX_AGE, f"IMF {ind} ({cfg.cur_word})")
    common = set(dict(out["exports"])) & set(dict(out["imports"]))
    out = {k: [p for p in v if p[0] in common] for k, v in out.items()}
    m = dict(out["imports"])
    out["trade_balance"] = [[p, round(v - m[p], 1)] for p, v in out["exports"] if p in m]
    if not out["trade_balance"]:
        raise ValueError("IMF trade: no month with exports, imports and a BIS rate")
    return out


def trade_wto(cfg: Config) -> dict:
    """v2.1.5: the WTO's annual merchandise totals, kept in US$."""
    out = {}
    for key, code in (("exports", "TX.VAL.MRCH.CD.WT"), ("imports", "TM.VAL.MRCH.CD.WT")):
        pts = [[p, round(v / 1e6, 1)] for p, v in worldbank(cfg, code) if p >= cfg.trade_start[:4]]
        out[key] = check_level(pts, f"WTO {key}")
    m = dict(out["imports"])
    out["trade_balance"] = [[p, round(v - m[p], 1)] for p, v in out["exports"] if p in m]
    return out


def unemployment(cfg: Config) -> list:
    if cfg.unemployment == "weo":
        pts = imf_weo.fetch(cfg.iso3, "LUR")
        if not pts:
            raise ValueError("IMF WEO LUR: no current edition")
        if int(pts[-1][0]) < datetime.now(timezone.utc).year - LUR_MAX_YEARS:
            raise ValueError(f"IMF WEO LUR: last actual year {pts[-1][0]} is too old")
    elif cfg.unemployment == "une_rt_m":
        pts = eurostat("une_rt_m", MONTHLY_MAX_AGE, geo=cfg.iso2, sex="T", age="TOTAL", unit="PC_ACT", s_adj="SA")
    elif cfg.unemployment == "une_rt_q":
        pts = eurostat("une_rt_q", QUARTERLY_MAX_AGE, geo=cfg.iso2, sex="T", age="Y15-74", unit="PC_ACT", s_adj="SA")
    else:
        pts = [[p, round(v, 1)] for p, v in worldbank(cfg, "SL.UEM.TOTL.ZS")]
    return check_band(pts, 0, 60, "unemployment")


def weo(cfg: Config, ind: str) -> list:
    pts = imf_weo.fetch(cfg.iso3, ind)
    if not pts:
        raise ValueError(f"IMF WEO {ind}: no current edition")
    return pts


def weo_level(cfg: Config, ind: str) -> list:
    pts = [[p, round(v / 1e6, 1)] for p, v in weo(cfg, ind) if not cfg.lfloor or p >= cfg.lfloor]
    return check_level(pts, f"IMF WEO {ind}")


def wb_level(cfg: Config, code: str) -> list:
    floor = cfg.nominal_floor or cfg.lfloor
    pts = [[p, round(v / 1e6, 1)] for p, v in worldbank(cfg, code) if not floor or p >= floor]
    return check_level(pts, f"World Bank {code}")


# ---------------------------------------------------------------- labels
def series_for(cfg: Config) -> list:
    """(key, fetch, label or {key: label}, unit, freq), in page order."""
    u, w = cfg.unit, cfg.cur_word
    from_floor = f", from {cfg.lfloor}" if cfg.lfloor else ""
    s = []
    if cfg.cpi == "imf":
        s.append(("cpi", lambda: cpi_imf(cfg), {
            "cpi": "CPI, all items, change on same month a year earlier (IMF CPI)",
            "cpi_mom": "CPI, all items, change on previous month, not seasonally adjusted (IMF CPI)"}, "%", "months"))
    elif cfg.cpi == "eclac":
        s.append(("cpi", lambda: cpi_eclac(cfg), {
            "cpi": "CPI, all items, change on same month a year earlier (national index, republished by UN ECLAC CEPALSTAT)",
            "cpi_mom": "CPI, all items, change on previous month, not seasonally adjusted (national index, republished by UN ECLAC CEPALSTAT)"}, "%", "months"))
    elif cfg.cpi == "hicp":
        s.append(("cpi", lambda: cpi_hicp(cfg), {
            "cpi": "HICP, all items, change on same month a year earlier (Eurostat prc_hicp_minr)",
            "cpi_mom": "HICP, all items, change on previous month, not seasonally adjusted (Eurostat prc_hicp_minr)"}, "%", "months"))
    elif cfg.cpi == "weo":
        s.append(("cpi", lambda: cpi_weo(cfg),
                  "Consumer price inflation, annual average, change on previous year, actual years (IMF World Economic Outlook, PCPIPCH)", "%", "years"))
    else:
        s.append(("cpi", lambda: cpi_wb(cfg),
                  "Consumer price inflation, annual average, change on previous year (World Bank FP.CPI.TOTL.ZG)", "%", "years"))
    if cfg.policy:
        kind, start, label, _ = cfg.policy
        src = "BIS central bank policy rates" if kind == "bis" else "IMF monetary and financial statistics, MFS166"
        y, m = start.split("-")
        month = datetime(int(y), int(m), 1).strftime("%B %Y")
        s.append(("policy_rate", lambda: policy_rate(cfg), f"{label} ({src}, from {month})", "%", "months"))
    if cfg.gdp_yoy == "eurostat":
        s.append(("gdp_growth_quarterly", lambda: gdp_growth_eurostat(cfg), {
            "gdp_growth_yoy": "Real GDP growth, change on same quarter a year earlier, seasonally and calendar adjusted (Eurostat namq_10_gdp)"}, "%", "quarters"))
    if cfg.qnea:
        adj, start = cfg.qnea
        adj_txt = "seasonally adjusted" if adj == "SA" else "not seasonally adjusted"
        labels = {"gdp_real": f"Real GDP, {w}, {adj_txt}, from {start[:4]} (IMF quarterly national accounts)",
                  "gdp_growth_yoy": "Real GDP growth, change on same quarter a year earlier (IMF quarterly national accounts)"}
        s.append(("gdp_quarterly", lambda: gdp_quarterly(cfg), labels, {"gdp_real": u}, "quarters"))
    else:
        if cfg.gdp == "weo":
            s.append(("gdp_real", lambda: weo_level(cfg, "NGDP_R"),
                      f"Real GDP, constant prices, annual, actual years{from_floor} (IMF World Economic Outlook, NGDP_R)", u, "years"))
        else:
            s.append(("gdp_real", lambda: gdp_real_annual(cfg), f"Real GDP, constant prices, annual{from_floor} (World Bank)", u, "years"))
    if cfg.trade == "wto":
        s.append(("trade", lambda: trade_wto(cfg), {
            "exports": "Exports of goods, annual, US$ (World Trade Organization, via the World Bank)",
            "imports": "Imports of goods, annual, US$ (World Trade Organization, via the World Bank)",
            "trade_balance": "Trade balance, goods, annual, exports less imports, US$ (World Trade Organization, via the World Bank)",
        }, "$m", "years"))
    elif cfg.trade:
        xv, mv = cfg.trade
        s.append(("trade", lambda: trade(cfg), {
            "exports": f"Exports of goods, {xv}, US$ converted to {w} at the BIS monthly average rate (IMF international trade in goods)",
            "imports": f"Imports of goods, {mv}, US$ converted to {w} at the BIS monthly average rate (IMF international trade in goods)",
            "trade_balance": f"Trade balance, goods, exports ({xv}) less imports ({mv}), {w} (IMF, converted at the BIS monthly average rate)",
        }, u, "months"))
    if cfg.gdp == "weo":
        s.append(("gdp_level", lambda: weo_level(cfg, "NGDP"),
                  f"GDP, current prices, annual, actual years{from_floor} (IMF World Economic Outlook, NGDP)", u, "years"))
        s.append(("gdp_growth", lambda: [[p, round(v, 1)] for p, v in weo(cfg, "NGDP_RPCH")],
                  "Real GDP growth, change on previous year, actual years (IMF World Economic Outlook, NGDP_RPCH)", "%", "years"))
    else:
        nf = f", from {cfg.nominal_floor}" if cfg.nominal_floor else from_floor
        s.append(("gdp_level", lambda: wb_level(cfg, "NY.GDP.MKTP.CN"), f"GDP, current prices, annual{nf} (World Bank)", u, "years"))
        s.append(("gdp_growth", lambda: pct_change(worldbank(cfg, "NY.GDP.MKTP.KN"), 1),
                  "Real GDP growth, change on previous year (World Bank)", "%", "years"))
    if cfg.unemployment == "weo":
        s.append(("unemployment", lambda: unemployment(cfg),
                  "Unemployment rate, national definition, annual, actual years (IMF World Economic Outlook, LUR)", "%", "years"))
    elif cfg.unemployment == "wb":
        s.append(("unemployment", lambda: unemployment(cfg),
                  "Unemployment rate, ILO modelled estimate, annual (World Bank)", "%", "years"))
    else:
        s.append(("unemployment", lambda: unemployment(cfg), f"Unemployment rate, ILO definition, ages 15-74, seasonally adjusted (Eurostat {cfg.unemployment})",
                  "%", "months" if cfg.unemployment == "une_rt_m" else "quarters"))
    s.append(("debt_gdp", lambda: weo(cfg, imf_weo.DEBT), "General government gross debt, % of GDP (IMF WEO)", "%", "years"))
    s.append(("deficit", lambda: weo(cfg, imf_weo.DEFICIT), "General government net lending/borrowing, % of GDP (IMF WEO)", "%", "years"))
    s.append(("current_account", lambda: worldbank(cfg, "BN.CAB.XOKA.GD.ZS"), "Current account balance, % of GDP (World Bank)", "%", "years"))
    s.append(("fdi", lambda: worldbank(cfg, "BX.KLT.DINV.WD.GD.ZS"), "FDI net inflows, % of GDP (World Bank)", "%", "years"))
    return [x for x in s if x[0] not in cfg.omit]


# ---------------------------------------------------------------- run
def put(out, key, pts, label, unit, freq):
    out["series"][key] = {"label": label, "unit": unit, "freq": freq, "points": pts}
    print(f"  ok  {key:<20} {len(pts):>5} observations ({pts[0][0]} to {pts[-1][0]}, {freq})")


def fx_missing_years(cfg: Config, pts: list, out: dict) -> list:
    """Rates for years that have GDP but no official average yet (v2.0.37).

    PA.NUS.FCRF comes from the IMF, which can be a year behind (Ethiopia and Tanzania had no
    2025). Reusing the last rate put Ethiopia's 2025 GDP at $182.7bn; the World Bank's own
    figure is $126.4bn. PA.NUS.ATLS is the rate the World Bank itself converts that GDP at.
    The official average takes over as soon as it is published.
    """
    gdp = (out["series"].get("gdp_level") or {}).get("points") or []
    last = pts[-1][0]
    need = {p[0] for p in gdp if len(p[0]) == 4 and p[0] > last}
    if not need:
        return []
    try:
        extra = [p for p in worldbank(cfg, "PA.NUS.ATLS") if p[0] in need and p[1] > 0]
        if extra:
            check_level(pts[-1:] + extra, "World Bank PA.NUS.ATLS")
    except Exception as exc:
        print(f"NOTE  fx_to_usd            no rate for {sorted(need)}: {exc}")
        return []
    if extra:
        print(f"  ok  fx_to_usd            {', '.join(p[0] for p in extra)} from World Bank PA.NUS.ATLS (no official average yet)")
    return extra


def fx(cfg: Config, out: dict, prev_full: dict) -> None:
    try:
        pts = [p for p in worldbank(cfg, "PA.NUS.FCRF") if p[1] > 0 and (not cfg.fx_floor or p[0] >= cfg.fx_floor)]
        check_level(pts, "World Bank PA.NUS.FCRF")
        pts = pts + fx_missing_years(cfg, pts, out)
        rec = {"pair": f"{cfg.cur}/USD", "rate": pts[-1][1], "as_of": pts[-1][0], "direction": "divide", "history": pts}
        if cfg.fx_floor:
            rec["floor"] = cfg.fx_floor
        out["fx_to_usd"] = rec
        print(f"  ok  fx_to_usd            {pts[-1][1]} {cfg.cur_word} per US$ ({pts[-1][0]}, World Bank)")
    except Exception as exc:
        print(f"FAIL  fx_to_usd            {exc}")
    if not out.get("fx_to_usd") and prev_full.get("fx_to_usd"):
        out["fx_to_usd"] = prev_full["fx_to_usd"]
        print("CARRIED OVER fx_to_usd from previous run")


def run(cfg: Config) -> int:
    out = {"updated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "sample": False, "series": {}}
    failures = []
    for key, fn, label, unit, freq in series_for(cfg):
        try:
            res = fn()
        except Exception as exc:
            failures.append(key)
            print(f"FAIL  {key:<20} {exc}")
            continue
        if isinstance(res, dict):
            for k, pts in res.items():
                u = unit.get(k, "%") if isinstance(unit, dict) else unit
                put(out, k, pts, label[k], u, freq)
        elif res:
            put(out, key, res, label, unit, freq)
    try:
        with open(cfg.out) as f:
            prev_full = json.load(f)
    except Exception:
        prev_full = {}
    if cfg.fx:
        fx(cfg, out, prev_full)
    series_guard.apply_guard(out["series"], prev_full.get("series", {}), allow_shrink=cfg.allow_shrink)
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
    with open(cfg.out, "w") as f:
        json.dump(out, f)
    print(f"\nWrote {cfg.out} with {len(out['series'])} series.")
    if failures:
        print(f"Missing: {', '.join(failures)} (carried over where a previous run had them).")
    return 0
