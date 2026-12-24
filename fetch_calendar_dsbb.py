"""National release dates from the IMF's Dissemination Standards Bulletin Board -> data-calendar-dsbb.json.

v2.1.3, new. Countries that subscribe to the IMF's SDDS or SDDS Plus give the Fund an advance
release calendar about a quarter ahead: consumer prices, GDP, unemployment, producer prices and
trade in goods. One page per country, all in one layout, drawn by JavaScript, so it is opened in
the Chrome that GitHub's runner already has (playwright, channel "chrome"; no browser download).

What is left out, because it is a deadline and not a release date:
- "NLT 25" (no later than) and ranges such as "28-29";
- a row whose dates all fall at the very end of their months (31 Dec, 29 Jan, 26 Feb, 31 Mar), or are
  all the 28th, 29th or 30th moved back to a working day (30 Dec, 29 Jan, 26 Feb, 30 Mar);
- a row with a date on the country's weekend;
- a date that does not fit its reference period (an old page).

A national reader always wins: a release type for which another data-calendar-*.json already holds
an upcoming date for that country is skipped here. So this must run after the other readers.
A country whose page fails keeps its dates from the last run.
"""
from __future__ import annotations

import asyncio
import calendar
import glob
import json
import re
import shutil
import sys
from datetime import date, datetime, timedelta, timezone

OUT = "data-calendar-dsbb.json"
URL = "https://dsbb.imf.org/{std}/country/{iso}/advance-release-calendar-base"
S, P = "sdds", "sdds-plus"
COUNTRIES = {
    "Argentina": (S, "ARG"), "Armenia": (S, "ARM"), "Australia": (S, "AUS"), "China": (S, "CHN"), "Colombia": (S, "COL"),
    "Costa Rica": (S, "CRI"), "Croatia": (S, "HRV"), "Cyprus": (S, "CYP"), "Egypt": (S, "EGY"), "Georgia": (S, "GEO"),
    "Greece": (S, "GRC"), "Hong Kong": (S, "HKG"), "Iceland": (S, "ISL"), "Indonesia": (S, "IDN"), "Ireland": (S, "IRL"),
    "Jordan": (S, "JOR"), "Kazakhstan": (S, "KAZ"), "Malaysia": (S, "MYS"), "Mexico": (S, "MEX"), "Mongolia": (S, "MNG"),
    "Morocco": (S, "MAR"), "Norway": (S, "NOR"), "Paraguay": (S, "PRY"), "Peru": (S, "PER"), "Philippines": (S, "PHL"),
    "Poland": (S, "POL"), "Saudi Arabia": (S, "SAU"), "Singapore": (S, "SGP"), "South Africa": (S, "ZAF"),
    "South Korea": (S, "KOR"), "Sri Lanka": (S, "LKA"), "Thailand": (S, "THA"), "Turkey": (S, "TUR"), "Ukraine": (S, "UKR"),
    "Uruguay": (S, "URY"),
    "Austria": (P, "AUT"), "Belgium": (P, "BEL"), "Brazil": (P, "BRA"), "Bulgaria": (P, "BGR"), "Canada": (P, "CAN"),
    "Chile": (P, "CHL"), "Czechia": (P, "CZE"), "Denmark": (P, "DNK"), "Estonia": (P, "EST"), "Finland": (P, "FIN"),
    "France": (P, "FRA"), "Germany": (P, "DEU"), "Hungary": (P, "HUN"), "Israel": (P, "ISR"), "Italy": (P, "ITA"),
    "Japan": (P, "JPN"), "Latvia": (P, "LVA"), "Lithuania": (P, "LTU"), "Luxembourg": (P, "LUX"), "Malta": (P, "MLT"),
    "Netherlands": (P, "NLD"), "North Macedonia": (P, "MKD"), "Portugal": (P, "PRT"), "Romania": (P, "ROU"),
    "Slovakia": (P, "SVK"), "Slovenia": (P, "SVN"), "Spain": (P, "ESP"), "Sweden": (P, "SWE"), "Switzerland": (P, "CHE"),
    "UK": (P, "GBR"), "US": (P, "USA"),
}
CONCEPT = {"CPI00": ("cpi", "Consumer price index"), "PPI00": ("ppi", "Producer price index"), "NAG00": ("gdp", "GDP"),
           "UEM00": ("jobs", "Unemployment"), "MET00": ("trade", "Trade in goods")}
ALIAS = {"gdp_monthly": "gdp", "labour_market": "jobs"}      # the UK reader's names for the same releases
LATEST_ONLY = {("Jordan", "NAG00")}                          # the page's own notes call these the latest dates
FRI_SAT = {"Egypt", "Israel", "Jordan", "Saudi Arabia"}
MON = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
PARALLEL, WAIT_MS = 4, 45000

# One table row per release type: the category code from its link, then the text of the month cells.
EXTRACT = r"""() => {
  const isMon = t => /^(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*$/i.test(t);
  for (const table of document.querySelectorAll("table")) {
    const months = [...table.querySelectorAll("th, td")].map(x => x.textContent.trim()).filter(isMon);
    if (!months.length || !table.querySelector('a[href*="/category/CPI00"]')) continue;
    const rows = [...table.querySelectorAll("tr")].map(tr => {
      const a = tr.querySelector('a[href*="/category/"]');
      const tds = [...tr.children].filter(c => c.tagName === "TD");
      if (!a || tds.length <= months.length) return null;
      return {code: a.getAttribute("href").split("/category/")[1].slice(0, 5),
              cells: tds.slice(-months.length).map(c => c.textContent.replace(/\s+/g, " ").trim())};
    }).filter(Boolean);
    return {months, rows};
  }
  return null;
}"""


def last_working_day(y: int, m: int, day: int, weekend: tuple) -> date:
    d = date(y, m, min(day, calendar.monthrange(y, m)[1]))
    while d.weekday() in weekend:
        d -= timedelta(days=1)
    return d


def is_deadline(days: list[date], weekend: tuple) -> bool:
    """True for a row that only says "by the end of the month"."""
    def month_end(d):
        n = calendar.monthrange(d.year, d.month)[1]
        return d >= last_working_day(d.year, d.month, 31, weekend) or d.day >= n - 1
    if all(month_end(d) for d in days):
        return True
    return len(days) > 1 and any(all(d == last_working_day(d.year, d.month, k, weekend) for d in days) for k in (28, 29, 30))


def period(text: str) -> tuple[int, str] | None:
    """"Nov/26", "Q4/26", "2026", "Dec/15/26" -> (last month as year*12+month, words)."""
    t = text.strip().lower()
    if m := re.fullmatch(r"([a-z]{3})[a-z]*/(?:(\d{1,2})/)?(\d{2})", t):
        if m.group(1) not in MON:
            return None
        k, y = MON.index(m.group(1)), 2000 + int(m.group(3))
        name = calendar.month_name[k + 1]
        return y * 12 + k, f"to {int(m.group(2))} {name} {y}" if m.group(2) else f"{name} {y}"
    if m := re.fullmatch(r"q([1-4])/(\d{2})", t):
        y = 2000 + int(m.group(2))
        return y * 12 + int(m.group(1)) * 3 - 1, f"Q{m.group(1)} {y}"
    if m := re.fullmatch(r"(20\d\d)", t):
        return int(t) * 12 + 11, t
    return None


def parse(country: str, table: dict, today: date) -> tuple[list[dict], list[str]]:
    """Events from one country's table, and what was left out."""
    weekend = (4, 5) if country in FRI_SAT else (5, 6)
    # the header has no years: the first month is the one nearest to today, the rest follow on
    first = MON.index(table["months"][0][:3].lower())
    start = min((y * 12 + first for y in (today.year - 1, today.year, today.year + 1)),
                key=lambda k: abs(k - (today.year * 12 + today.month - 1)))
    want = [MON[(start + i) % 12] for i in range(len(table["months"]))]
    if [m[:3].lower() for m in table["months"]] != want:
        raise ValueError(f"month headings are not consecutive: {table['months']}")
    events, left = {}, []
    for row in table["rows"]:
        if row["code"] not in CONCEPT:
            continue
        concept, name = CONCEPT[row["code"]]
        if (country, row["code"]) in LATEST_ONLY:
            left.append(f"{concept}: latest dates only")
            continue
        found, bad = [], None
        for i, cell in enumerate(row["cells"]):
            if not cell:
                continue
            y, m = divmod(start + i, 12)
            c = re.fullmatch(r"(\d{1,2}(?:\s*,\s*\d{1,2})*)\s*\(([^)]*)\)", cell)
            if not c:
                bad = bad or f"not a date: {cell!r}"        # NLT, a range, or new wording: this cell only
                continue
            days = [int(x) for x in c.group(1).split(",")]
            per = [period(x) for x in c.group(2).split(",")]
            if len(per) != len(days) or None in per:
                bad = bad or f"period not read: {cell!r}"
                continue
            for d, (end, words) in zip(days, per):
                try:
                    found.append((date(y, m + 1, d), end, words))
                except ValueError:
                    bad = f"impossible date: {cell!r}"
        if bad:
            left.append(f"{concept}: {bad}")
        if not found:
            continue
        dates = [f[0] for f in found]
        if any(d.weekday() in weekend for d in dates):
            left.append(f"{concept}: a date falls on a weekend")
            continue
        if is_deadline(dates, weekend):
            left.append(f"{concept}: month-end deadlines")
            continue
        if any(not 0 <= d.year * 12 + d.month - 1 - end <= 8 for d, end, _ in found):
            left.append(f"{concept}: dates do not fit their periods")
            continue
        for d, _, words in found:
            if d >= today:
                events.setdefault((d, concept), {
                    "date": d.isoformat(), "country": country, "concept": concept, "name": f"{name} ({words})",
                    "source": f"dsbb.imf.org, release calendar supplied to the IMF by {'the ' if country in ('Netherlands', 'Philippines', 'UK', 'US') else ''}{country}",
                    "time": None})
    return [events[k] for k in sorted(events)], left


def covered(today: str) -> set[tuple]:
    """(country, release type) that a national reader already has upcoming dates for."""
    have = set()
    for path in glob.glob("data-calendar-*.json"):
        if path == OUT:
            continue
        try:
            with open(path) as f:
                evs = json.load(f).get("events", [])
        except (OSError, ValueError):
            continue
        have |= {(e["country"], ALIAS.get(e["concept"], e["concept"])) for e in evs if e.get("date", "") >= today}
    return have


async def read_pages(countries: dict, url: str = URL) -> dict:
    """{country: table or the error text}"""
    from playwright.async_api import async_playwright
    out, queue = {}, list(countries.items())
    async with async_playwright() as p:
        exe = shutil.which("google-chrome") or shutil.which("google-chrome-stable")
        browser = await p.chromium.launch(executable_path=exe) if exe else await p.chromium.launch(channel="chrome")

        async def worker():
            page = await browser.new_page()
            await page.route("**/*", lambda r: r.abort() if r.request.resource_type in ("image", "font", "media") else r.continue_())
            while queue:
                name, (std, iso) = queue.pop(0)
                for attempt in (1, 2):
                    try:
                        await page.goto(url.format(std=std, iso=iso), wait_until="domcontentloaded", timeout=WAIT_MS)
                        await page.wait_for_selector('table a[href*="/category/CPI00"]', state="attached", timeout=WAIT_MS)
                        out[name] = await page.evaluate(EXTRACT) or "no calendar table"
                        break
                    except Exception as e:
                        out[name] = f"{type(e).__name__}: {str(e).splitlines()[0][:120]}"
            await page.close()
        await asyncio.gather(*(worker() for _ in range(PARALLEL)))
        await browser.close()
    return out


def main(read=None, now: date | None = None) -> int:
    today = now or datetime.now(timezone.utc).date()
    try:
        tables = (read or (lambda c: asyncio.run(read_pages(c))))(COUNTRIES)
    except Exception as e:
        print(f"ERROR DSBB: {type(e).__name__}: {str(e)[:300]}; existing file kept.", file=sys.stderr)
        return 1
    try:
        with open(OUT) as f:
            old = [e for e in json.load(f)["events"] if e["date"] >= today.isoformat()]
    except (OSError, ValueError, KeyError):
        old = []
    have, events, failed = covered(today.isoformat()), [], []
    for c in COUNTRIES:
        t = tables.get(c, "not opened")
        try:
            if isinstance(t, str):
                raise ValueError(t)
            evs, left = parse(c, t, today)
        except (ValueError, KeyError, IndexError) as e:
            failed.append(c)
            evs, left = [e for e in old if e["country"] == c], [f"page not read ({e}); last run's dates kept"]
        mine = [e for e in evs if (c, e["concept"]) not in have]
        events += mine
        print(f"  {c}: {len(mine)} dates" + (f", {len(evs) - len(mine)} already covered by a national reader" if len(mine) < len(evs) else "")
              + (f"; left out: {'; '.join(left)}" if left else ""))
    if len(failed) == len(COUNTRIES) or not events:
        print("ERROR DSBB: no page could be read; existing file kept.", file=sys.stderr)
        return 1
    events.sort(key=lambda e: (e["date"], e["country"], e["concept"]))
    with open(OUT, "w") as f:
        json.dump({"generated": datetime.now(timezone.utc).isoformat(), "country": "several", "events": events}, f, indent=2, ensure_ascii=False)
    print(f"DSBB: wrote {len(events)} dates for {len({e['country'] for e in events})} economies"
          + (f"; {len(failed)} pages failed: {', '.join(failed)}" if failed else "") + ".")
    return 0


if __name__ == "__main__":
    sys.exit(main())
