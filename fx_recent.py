"""Give the World Bank annual exchange rates the months after their last year (v2.0.38).

Why
---
Forty-odd economies convert to US dollars at World Bank annual averages (fx_config.ANNUAL).
That series ends with the last complete year, so every 2026 quarter or month was converted at
the 2025 average: Turkey's and Argentina's 2026 dollar figures came out about 18% too high,
Colombia's 15% and Israel's 11% too low.

What
----
For each such economy, the Bank for International Settlements' monthly average rates (WS_XRU,
M.<area>.<currency>.A) are appended to fx_to_usd.history for the months after the World Bank's
last year: ["2024", x], ["2025", y], ["2026-01", z], ... Every surface's rateForPeriod() already
matches a quarter or month to its own months first and to its own year second, so earlier
periods are unchanged. When the World Bank publishes the year, its average takes over.

Guards
------
- The BIS mean must agree with the World Bank within 2% in the latest year for which the BIS has
  at least ten months; otherwise nothing is added.
- No month may differ from the one before by more than a factor of 2.
- If the BIS does not answer, the months in the last committed copy of the file are kept.

annual_history() is what anything drawing the annual series itself must use.
Called by stamp_fx.stamp(), after every fetch script.
"""
import csv
import io
import json
import os
import re
import subprocess
import time

import requests

import fx_config as C

URL = "https://stats.bis.org/api/v2/data/dataflow/BIS/WS_XRU/1.0/M.{areas}.*.A?startPeriod={start}&format=csv"
TOLERANCE = 0.02
YEAR, MONTH = re.compile(r"\d{4}"), re.compile(r"\d{4}-\d{2}")


def annual_history(hist):
    """The published annual rates alone; a history with no annual points is returned as it is."""
    years = [p for p in hist or [] if YEAR.fullmatch(str(p[0]))]
    return years or list(hist or [])


def fetch(areas, start):
    """{(area, currency): {month: rate}} in one request."""
    last = None
    for attempt in range(3):
        try:
            r = requests.get(URL.format(areas="+".join(sorted(areas)), start=start), timeout=120)
            r.raise_for_status()
            out = {}
            for row in csv.DictReader(io.StringIO(r.text)):
                try:
                    v = float(row["OBS_VALUE"])
                except (KeyError, TypeError, ValueError):
                    continue
                if v > 0 and MONTH.fullmatch(row.get("TIME_PERIOD", "")):
                    out.setdefault((row["REF_AREA"], row["CURRENCY"]), {})[row["TIME_PERIOD"]] = v
            if out:
                return out
            last = "no observations"
        except Exception as exc:
            last = exc
        time.sleep(5 * (attempt + 1))
    print(f"fx_recent: BIS WS_XRU not available ({last}); months already on file are kept")
    return {}


def recent_months(annual, months):
    """The months to append after the annual history, or (None, why not)."""
    last_year = str(annual[-1][0])
    new = [[m, months[m]] for m in sorted(months) if m[:4] > last_year]
    if not new:
        return None, "no later months"
    by_year = dict((str(p), v) for p, v in annual)
    checked = None
    for y in sorted(by_year, reverse=True):
        vals = [v for m, v in months.items() if m[:4] == y]
        if len(vals) >= 10:
            checked = (y, sum(vals) / len(vals) / by_year[y] - 1)
            break
    if not checked:
        return None, "no year in common to check against"
    if abs(checked[1]) > TOLERANCE:
        return None, f"BIS {checked[0]} average differs from the World Bank's by {checked[1]:+.1%}"
    prev = [months[m] for m in sorted(months) if m[:4] <= last_year][-1:] + [v for _, v in new]
    if any(not 0.5 < b / a < 2 for a, b in zip(prev, prev[1:])):
        return None, "a month differs from the one before by more than a factor of 2"
    return new, ""


def committed_months(base_dir, filename, last_year):
    try:
        raw = subprocess.run(["git", "show", f"HEAD:{filename}"], cwd=base_dir, capture_output=True, timeout=30, check=True).stdout
        hist = json.loads(raw)["fx_to_usd"]["history"]
        return [p for p in hist if MONTH.fullmatch(str(p[0])) and str(p[0])[:4] > last_year]
    except Exception:
        return []


def extend(base_dir="."):
    blocks = {}
    for country, (home, suffix, _q) in C.COUNTRY_FX.items():
        if home not in C.ANNUAL:
            continue
        filename = C.data_file(suffix)
        path = os.path.join(base_dir, filename)
        try:
            with open(path, encoding="utf-8") as f:
                raw = f.read()
            payload = json.loads(raw)
        except (OSError, ValueError):
            continue
        fx = payload.get("fx_to_usd") or {}
        annual = annual_history(fx.get("history"))
        if not annual or fx.get("direction") != "divide" or not YEAR.fullmatch(str(annual[-1][0])):
            continue
        area = re.fullmatch(r"data-([a-z]{2})\.json", filename)
        if area:
            blocks[country] = (home, area.group(1).upper(), filename, path, raw, payload, annual)
    if not blocks:
        return []
    start = min(int(b[6][-1][0]) for b in blocks.values()) - 1
    rates = fetch({b[1] for b in blocks.values()}, f"{start}-01")
    done = []
    for country, (home, area, filename, path, raw, payload, annual) in sorted(blocks.items()):
        fx = payload["fx_to_usd"]
        if rates:
            new, why = recent_months(annual, rates.get((area, home), {}))
            if new is None:
                if why != "no later months":
                    print(f"fx_recent: {country} left on annual rates: {why}")
                new = []
        else:
            new = committed_months(base_dir, filename, str(annual[-1][0]))
        hist = [list(p) for p in annual] + new
        if hist == fx.get("history"):
            continue
        fx["history"] = hist
        fx["rate"], fx["as_of"] = hist[-1][1], str(hist[-1][0])
        with open(path, "w", encoding="utf-8") as f:
            if "\n" in raw[:40]:
                json.dump(payload, f, indent=2, ensure_ascii="\\u" in raw)
            else:
                json.dump(payload, f, ensure_ascii="\\u" in raw, separators=(",", ":") if '":' in raw[:60] and '": ' not in raw[:60] else None)
        if new:
            done.append(f"{country} to {new[-1][0]}")
    print(f"fx_recent: BIS monthly rates added after the World Bank's last year for {len(done)} economies: " + ", ".join(done))
    return done


if __name__ == "__main__":
    extend()
