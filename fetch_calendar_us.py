"""Fetch upcoming US release dates and write data-calendar-us.json.

Run:  FRED_API_KEY=yourkey python3 fetch_calendar_us.py

Source: FRED's own Releases API (fred/releases + fred/release/dates), the
same api.stlouisfed.org host and FRED_API_KEY secret already used by
fetch_us.py -- no new credential needed. This is a real, documented,
stable API (https://fred.stlouisfed.org/docs/api/fred/releases_dates.html),
not a scrape of the release-calendar webpage.

Approach: FRED release IDs (rid=) are internal integers that are NOT
guessable and can change their meaning between releases, so this script
looks each one up BY NAME via fred/releases (matching against
TRACKED_RELEASE_NAMES below) rather than hardcoding rid numbers that
could silently point at the wrong release after a FRED-side change.
Once the right release IDs are found, fred/release/dates?include_release_
dates_with_no_data=true is what actually returns FUTURE scheduled dates
-- without that flag the endpoint only returns dates data was already
published for.

NOT YET RUN LIVE -- this sandbox's network allowlist doesn't include
api.stlouisfed.org, so this has been written and reasoned through against
FRED's real, documented API shape (confirmed via web search/fetch of
FRED's own docs and release-calendar page), but not executed end-to-end.
Treat the first real GitHub Actions run log as the genuine test, per the
site's existing convention for every other fetch script.
"""

from __future__ import annotations

import redact_stream  # noqa: F401  (v1.7.42: masks api_key= in all output)
import json
import os
import re
import sys
from datetime import date, datetime, timedelta, timezone

import requests

from calendar_common import UA, page_lines

FRED_BASE = "https://api.stlouisfed.org/fred"

# Human names as they appear in FRED's own release list (confirmed by
# fetching https://fred.stlouisfed.org/releases/calendar directly) --
# looked up by substring match against fred/releases, not by a
# hardcoded rid, so a FRED-side renumbering can't silently break this.
# Human names as they appear in FRED's own release list (confirmed by
# fetching https://fred.stlouisfed.org/releases/calendar directly) --
# looked up by substring match against fred/releases, not by a
# hardcoded rid, so a FRED-side renumbering can't silently break this.
#
# "fomc" deliberately removed from here after the first live run: FRED's
# "FOMC Press Release" release_id returned 27-31 dates per month (should
# be about 1) -- it's matching something that publishes far more often
# than actual FOMC decisions, not yet understood why. Rather than keep
# guessing at FRED's release catalog, FOMC dates are read from the Fed's own calendar page
# (parse_fomc below, v2.0.40).
FOMC_URL = "https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm"
FOMC_MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
FOMC_HEAD_RE = re.compile(r"(20\d\d) FOMC Meetings")
# "January 26-27", "March 16-17*", "Apr/May 30-1", "January/February 31-1"
# v2.1.1: not a date with its own year, such as a note about "January 25-26, 2028" in the 2027 list
FOMC_ROW_RE = re.compile(r"\b([A-Z][a-z]{2,8})(?:/([A-Z][a-z]{2,8}))?\s+(\d{1,2})-(\d{1,2})\b(?!\s*,\s*20\d\d)\*?")


def parse_fomc(page: str) -> list[str]:
    """v2.0.40: decision days (the second day of each meeting) from the Fed's own calendar page,
    every year it lists. Replaces a list typed in for 2026 only. Raises if the page has changed."""
    text = re.sub(r"\s+", " ", " ".join(page_lines(page)).replace("\u2013", "-"))
    heads, out = list(FOMC_HEAD_RE.finditer(text)), set()
    for i, h in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(text)
        year, n = int(h.group(1)), 0
        for m in FOMC_ROW_RE.finditer(text, h.end(), end):
            m1, m2 = m.group(1)[:3].lower(), (m.group(2) or m.group(1))[:3].lower()
            if m1 not in FOMC_MONTHS or m2 not in FOMC_MONTHS:
                continue
            try:
                a = date(year, FOMC_MONTHS.index(m1) + 1, int(m.group(3)))
                d = date(year, FOMC_MONTHS.index(m2) + 1, int(m.group(4)))
            except ValueError:
                continue
            if (d - a).days == 1:
                out.add(d.isoformat())
                n += 1
        if n > 12:
            raise ValueError(f"{n} meetings read for {year}; expected 8")
    if not out:
        raise ValueError("no FOMC meetings read (changed page?)")
    return sorted(out)


def fomc_events(today: str) -> list[dict]:
    try:
        r = requests.get(FOMC_URL, timeout=40, headers=UA)
        r.raise_for_status()
        days = parse_fomc(r.text)
    except (requests.RequestException, ValueError) as e:
        print(f"WARNING FOMC: {type(e).__name__}: {e}; dates already on file kept", file=sys.stderr)
        try:
            with open("data-calendar-us.json") as f:
                return [x for x in json.load(f)["events"] if x.get("concept") == "fomc" and x["date"] >= today]
        except (OSError, ValueError, KeyError):
            return []
    return [{"date": d, "country": "US", "concept": "fomc", "name": "FOMC rate decision",
             "source": "federalreserve.gov, published FOMC meeting calendar", "time": "2:00pm ET"}
            for d in days if d >= today]


TRACKED_RELEASE_NAMES = {
    "cpi": "Consumer Price Index",
    "jobs": "Employment Situation",
    "gdp": "Gross Domestic Product",
    "ppi": "Producer Price Index",
    "pce": "Personal Income and Outlays",
    "trade": "U.S. International Trade in Goods and Services",
}


def find_release_ids(key: str) -> dict[str, int]:
    """Map our short keys -> FRED's own numeric release id, by name match."""
    r = requests.get(f"{FRED_BASE}/releases", params={
        "api_key": key, "file_type": "json", "limit": 1000,
    }, timeout=60, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"})
    r.raise_for_status()
    releases = r.json().get("releases", [])
    found = {}
    for short_key, wanted_name in TRACKED_RELEASE_NAMES.items():
        for rel in releases:
            if rel.get("name", "").strip().lower() == wanted_name.lower():
                found[short_key] = rel["id"]
                break
    missing = set(TRACKED_RELEASE_NAMES) - set(found)
    if missing:
        print(f"WARNING: could not find FRED release id for: {sorted(missing)} "
              f"-- name may have changed on FRED's side, check manually.",
              file=sys.stderr)
    return found


def fetch_upcoming_dates(release_id: int, key: str, horizon_days: int = 120) -> list[str]:
    """Real future dates for one release, via fred/release/dates.
    include_release_dates_with_no_data=true is required to get dates that
    haven't happened yet -- without it FRED only returns already-published
    dates, which is useless for a forward-looking calendar."""
    today = date.today()
    r = requests.get(f"{FRED_BASE}/release/dates", params={
        "release_id": release_id,
        "api_key": key,
        "file_type": "json",
        "include_release_dates_with_no_data": "true",
        "realtime_start": today.isoformat(),
        "realtime_end": (today + timedelta(days=horizon_days)).isoformat(),
        "sort_order": "asc",
    }, timeout=60, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"})
    r.raise_for_status()
    return [d["date"] for d in r.json().get("release_dates", [])
            if d.get("date", "") >= today.isoformat()]


def main():
    key = os.environ.get("FRED_API_KEY")
    if not key:
        print("FRED_API_KEY not set", file=sys.stderr)
        sys.exit(1)

    release_ids = find_release_ids(key)
    events = []
    for short_key, rid in release_ids.items():
        try:
            dates = fetch_upcoming_dates(rid, key)
        except requests.RequestException as e:
            print(f"WARNING: fetch failed for {short_key} (rid={rid}): {e}", file=sys.stderr)
            continue
        for d in dates:
            events.append({
                "date": d,
                "country": "US",
                "concept": short_key,
                "name": TRACKED_RELEASE_NAMES[short_key],
                "source": "fred.stlouisfed.org (FRED Releases API)",
                # FRED's release/dates endpoint does not return a
                # time-of-day -- that lives on each publisher's own site
                # (e.g. BLS always publishes CPI/jobs at 8:30am ET, the
                # Fed always publishes FOMC decisions at 2:00pm ET) and
                # would need a small per-release lookup table alongside
                # this, not a FRED API field. Left blank rather than
                # guessed.
                "time": None,
            })

    events += fomc_events(datetime.now(timezone.utc).date().isoformat())

    events.sort(key=lambda e: e["date"])
    out = {
        "generated": datetime.now(timezone.utc).isoformat(),
        "country": "US",
        "events": events,
    }
    with open("data-calendar-us.json", "w") as f:
        json.dump(out, f, indent=2)
    print(f"Wrote {len(events)} US calendar events.")


if __name__ == "__main__":
    main()
