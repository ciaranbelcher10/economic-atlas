"""Shared run loop for the v2.0.34 calendar readers (Guatemala, Ukraine, Ghana).

Each reader supplies parse functions; this writes data-calendar-<cc>.json with only
upcoming decisions. On any failure the existing file is kept and a WARNING line is
printed; the run never fails the workflow.
"""
from __future__ import annotations

import json
import sys
from datetime import date, datetime, timezone


def check(events: list[dict], max_per_year: int) -> list[str]:
    problems = []
    dates = [e["date"] for e in events]
    if not dates:
        problems.append("no meeting dates read")
    if dates != sorted(dates) or len(set(dates)) != len(dates):
        problems.append("meeting dates are out of order or repeated")
    years = {}
    for d in dates:
        years[d[:4]] = years.get(d[:4], 0) + 1
    for y, n in years.items():
        if n > max_per_year:
            problems.append(f"{n} meetings in {y}; expected at most {max_per_year}")
    return problems


def write(out: str, country: str, label: str, fetch) -> int:
    today = datetime.now(timezone.utc).date().isoformat()
    try:
        events, problems = fetch()
        if problems:
            raise ValueError("; ".join(problems[:3]))
        events = [e for e in events if e["date"] >= today]
        if not events:
            raise ValueError("no upcoming meeting date published yet")
    except Exception as e:
        print(f"WARNING {label}: {type(e).__name__}: {str(e)[:300]}; existing {out} kept", file=sys.stderr)
        return 0
    with open(out, "w") as f:
        json.dump({"generated": datetime.now(timezone.utc).isoformat(), "country": country, "events": events}, f, indent=2)
    print(f"{label}: wrote {len(events)} upcoming decisions (next {events[0]['date']}).")
    return 0


def event(day: date, country: str, name: str, src: str) -> dict:
    return {"date": day.isoformat(), "country": country, "concept": "rate_decision",
            "name": name, "source": src, "time": None}
