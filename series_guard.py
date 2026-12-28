"""
Shared guard against a series silently getting worse between runs.

Background
----------
Every fetch script writes its country's series to data-XX.json each hour.
Before this module existed, the only protection was a carry-over that fired
when a series key was ABSENT from the new run:

    if k not in out["series"]:
        out["series"][k] = previous[k]

That protects against a fetch failing outright. It does nothing when a fetch
SUCCEEDS but returns less than it did last time, because the key is present.
A 7-point CPI would then overwrite a 139-point CPI and nothing noticed.

That is not hypothetical. Poland's CPI oscillated between 7, 127, 132 and 139
points across 28 recorded states; Chile's flipped between 140 monthly points
and 55 annual ones; Brazil's dropped 139 to 127 on 2026-09-13. The underlying
cause is OECD rate-limiting: which dataflow variants answer in a given run
varies, so the winning candidate varies with it.

What counts as "worse"
----------------------
Three axes, checked against the previously committed series:

1. Frequency downgrade      months -> years, quarters -> years, etc.
2. Same frequency, less coverage    start date moved forward, or fewer points
3. Frequency upgrade that loses recency    finer detail but older last period

A frequency UPGRADE that moves the start date forward is an improvement, not
a loss, so it is allowed. That is what lets Mexico's annual 1960-2025 series
(66 points) be replaced by monthly 2015-2026 (140 points).

Exemptions
----------
* The previous series was already stale. A dead series can be replaced by
  anything. This is what distinguishes a genuine source swap (Eurozone trade
  was 400 points ending 2023-04, replaced by 12 points ending 2026-05) from
  silent truncation (Poland's CPI was current in both states).

* An explicit per-series entry in the caller's allow_shrink mapping. Use this
  when deliberately swapping a live series for a shorter better one, as with
  US PPI moving from PPIACO (all commodities, 668 points from 1971) to PPIFID
  (final demand, 190 points from 2010, the BLS headline measure). Put the
  reason in the value so the next reader knows why.

Preferred sources (v2.1.4)
--------------------------
A backup can have the right shape and different values. On 24 Dec 2026
Eurostat went unanswered for part of one run, and Greece's real GDP came from
a FRED copy on another price reference year, about 4.4% higher, while three
labour series changed from adjusted to unadjusted. So a series held from a
dataset in PREFERRED is not replaced by that dataset's known backup until the
preferred source has gone HOLD_DAYS without being confirmed. allow_shrink does
not override this: it exists to let the preferred source in.

Grafting
--------
When the incoming series is shorter but carries periods the previous one
lacks, the new periods are appended to the previous series rather than the
whole thing being discarded. That surfaces this month's figure immediately
without throwing away history.

Grafting only happens when frequency AND label both match, because splicing a
point from a different measure onto a series leaves a seam that is invisible
on screen and wrong.

This module deliberately checks SHAPE only. A series with the right shape and
wrong values passes every check here.
"""

import re
from datetime import date, datetime, timezone

__all__ = ["merge_series", "apply_guard", "describe_verdict"]

# Higher is finer grained.
_FREQ_RANK = {
    "years": 1, "year": 1, "annual": 1, "a": 1,
    "quarters": 2, "quarter": 2, "quarterly": 2, "q": 2,
    "months": 3, "month": 3, "monthly": 3, "m": 3,
}

# How old the previous series' last period must be before we treat it as dead
# and let anything replace it. Deliberately generous: the job of these numbers
# is to catch genuinely abandoned series (years stale), not to second-guess a
# provider running a few weeks late.
_STALE_DAYS = {1: 1000, 2: 550, 3: 400}
_STALE_DEFAULT = 550

# A more up-to-date series from a different source replaces a longer one
# only if it covers at least this many years. See merge_series.
MIN_SPAN_YEARS_FOR_CURRENCY = 10


# Preferred Eurostat dataset -> labels of its backups in the fetch scripts.
PREFERRED = {
    "une_rt_m": re.compile(r"\bLRHUTTTT"),
    "namq_10_gdp": re.compile(r"\b(?:CP|CLV)MNAC(?:SCA|NSA|SA)B"),
    "lfsi_emp_q": re.compile(r"\blfsq_[ae]rgan\b|\bLR(?:AC|EM)64"),
}
HOLD_DAYS = 14


def _hold_for_preferred(label_new, label_prev, prev):
    """Reason to keep prev when new is only its backup, else None."""
    for dataset, backup in PREFERRED.items():
        if dataset in str(label_prev) and dataset not in str(label_new) \
           and backup.search(str(label_new)):
            try:
                seen = datetime.strptime(prev["confirmed_at"], "%Y-%m-%dT%H:%MZ")
            except (KeyError, TypeError, ValueError):
                return None     # no record of when it was last confirmed
            days = (datetime.now(timezone.utc).replace(tzinfo=None) - seen).days
            if days < HOLD_DAYS:
                return (f"{dataset} did not answer; backup not used, last "
                        f"confirmed {prev['confirmed_at']}")
    return None


def _span_years(first, last):
    """Years between the start of a series and the end of its last period."""
    a, b = _period_end(first), _period_end(last)
    if not (a and b):
        return 0.0
    return (b - a).days / 365.25


def _rank(freq):
    if not freq:
        return 0
    return _FREQ_RANK.get(str(freq).strip().lower(), 0)


def _period_end(period):
    """End date of a period label, so periods of different frequencies compare.

    "2026"    -> 2026-12-31
    "2026-Q2" -> 2026-06-30
    "2026-08" -> 2026-08-31
    Returns None if unparseable.
    """
    if period is None:
        return None
    s = str(period).strip()
    try:
        if len(s) == 4 and s.isdigit():
            return date(int(s), 12, 31)
        if "-Q" in s.upper():
            y, q = s.upper().split("-Q")
            m = min(4, max(1, int(q))) * 3
            return _month_end(int(y), m)
        if "-" in s:
            parts = s.split("-")
            y, m = int(parts[0]), int(parts[1])
            if 1 <= m <= 12:
                return _month_end(y, m)
    except Exception:
        return None
    return None


def _month_end(y, m):
    if m == 12:
        return date(y, 12, 31)
    nxt = date(y, m + 1, 1)
    return date.fromordinal(nxt.toordinal() - 1)


def _age_days(period):
    end = _period_end(period)
    if end is None:
        return None
    return (datetime.now(timezone.utc).date() - end).days


def _shape(series):
    """(n, first, last, freq, label) from a series dict, or None."""
    if not isinstance(series, dict):
        return None
    pts = series.get("points")
    if not isinstance(pts, list) or not pts:
        return None
    try:
        first = pts[0][0]
        last = pts[-1][0]
    except Exception:
        return None
    return (len(pts), first, last, series.get("freq"), series.get("label"))


def _is_stale(shape):
    n, first, last, freq, label = shape
    age = _age_days(last)
    if age is None:
        return False
    return age > _STALE_DAYS.get(_rank(freq), _STALE_DEFAULT)


def merge_series(key, new, prev, allow_shrink=None):
    """Decide what to store for one series.

    Returns (chosen_series, verdict, detail) where verdict is one of:
      "new"        incoming accepted as is
      "grafted"    previous kept, newer points from incoming appended
      "kept"       previous kept, incoming rejected as a downgrade
      "new-stale"  incoming accepted because previous was dead
      "new-allowed" incoming accepted via allow_shrink
      "new-current" a different source, more up to date, with >= 10 years:
                    accepted despite shorter history
      "held"       previous kept: incoming is only the backup of a preferred
                    source confirmed within HOLD_DAYS
    """
    allow_shrink = allow_shrink or {}
    ns, ps = _shape(new), _shape(prev)

    if ns is None:
        return (prev, "kept", "incoming empty or unparseable") if ps else (new, "new", "no usable previous")
    if ps is None:
        return new, "new", "no usable previous"

    n_new, first_new, last_new, freq_new, label_new = ns
    n_prev, first_prev, last_prev, freq_prev, label_prev = ps

    r_new, r_prev = _rank(freq_new), _rank(freq_prev)
    end_new, end_prev = _period_end(last_new), _period_end(last_prev)

    hold = _hold_for_preferred(label_new, label_prev, prev)
    if hold:
        return prev, "held", hold

    worse = []
    if bool(r_new) != bool(r_prev):
        # Exactly one side carries a frequency this module recognises. Every
        # comparison below keys off the rank pair, so without this branch none
        # of them run and an unlimited shrink is accepted as "no downgrade".
        # Treat the unknown side conservatively: apply the same-frequency
        # coverage checks, and say plainly which label was not understood.
        unknown = freq_new if not r_new else freq_prev
        if _period_end(first_new) and _period_end(first_prev) \
           and _period_end(first_new) > _period_end(first_prev):
            worse.append(f"start {first_prev} -> {first_new}")
        if n_new < n_prev:
            worse.append(f"points {n_prev} -> {n_new}")
        if end_new and end_prev and end_new < end_prev:
            worse.append(f"last period {last_prev} -> {last_new}")
        if worse:
            worse.append(f"unrecognised frequency {unknown!r}")
    elif r_new and r_prev and r_new < r_prev:
        worse.append(f"frequency {freq_prev} -> {freq_new}")
    elif r_new == r_prev:
        ends_earlier = bool(end_new and end_prev and end_new < end_prev)
        ends_later = bool(end_new and end_prev and end_new > end_prev)
        if ends_earlier:
            # The check that was missing. Only history was compared, so a
            # backup series reaching back further but ending seven months
            # earlier passed as "no downgrade": Austria's trade balance fell
            # from Eurostat (to July 2026) to an OECD backup ending December
            # 2025. A series that is less up to date is worse, however long.
            worse.append(f"last period {last_prev} -> {last_new}")
        history_loss = []
        if _period_end(first_new) and _period_end(first_prev) \
           and _period_end(first_new) > _period_end(first_prev):
            history_loss.append(f"start {first_prev} -> {first_new}")
        if n_new < n_prev:
            history_loss.append(f"points {n_prev} -> {n_new}")
        if history_loss and not ends_earlier and ends_later and label_new != label_prev \
           and _span_years(first_new, last_new) >= MIN_SPAN_YEARS_FOR_CURRENCY:
            # A different source that is more up to date, with at least ten
            # years of history: being current wins over having longer history.
            # A stale latest figure misleads silently; a chart that starts
            # later is visible. The ten-year floor stops a source returning
            # only its last few months from wiping decades of history for a
            # one-month gain. Same-source cases never reach here -- they
            # graft instead, keeping the long history and adding the new
            # months -- and two sources are never stitched into one series.
            return new, "new-current", (
                f"more current ({last_prev} -> {last_new}), shorter history accepted: "
                + "; ".join(history_loss))
        worse.extend(history_loss)
    elif r_new and r_prev and r_new > r_prev:
        if end_new and end_prev and end_new < end_prev:
            worse.append(f"finer frequency but last period {last_prev} -> {last_new}")

    if not worse:
        return new, "new", f"{n_prev} -> {n_new} points, no downgrade"

    if key in allow_shrink:
        return new, "new-allowed", f"{'; '.join(worse)} (allowed: {allow_shrink[key]})"

    if _is_stale(ps):
        return new, "new-stale", (
            f"{'; '.join(worse)} but previous ended {last_prev}, "
            f"{_age_days(last_prev)} days old")

    # Downgrade against a live previous series. Keep the old one, but take any
    # genuinely newer points if they are the same measure at the same cadence.
    if end_new and end_prev and end_new > end_prev \
       and freq_new == freq_prev and label_new == label_prev:
        graft = [p for p in new["points"] if (_period_end(p[0]) or date.min) > end_prev]
        if graft:
            merged = dict(prev)
            merged["points"] = list(prev["points"]) + list(graft)
            return merged, "grafted", (
                f"{'; '.join(worse)}; kept {n_prev} points and appended "
                f"{len(graft)} newer ({graft[0][0]} to {graft[-1][0]})")

    return prev, "kept", f"{'; '.join(worse)}; previous last period {last_prev}"


def apply_guard(out_series, prev_series, allow_shrink=None, log=print):
    """Run merge_series across every series, in place on out_series.

    Also performs the absence carry-over the scripts used to do inline, so a
    caller replaces both behaviours with one call.

    Returns a dict of key -> (verdict, detail).
    """
    verdicts = {}
    now = _confirm_stamp()
    for k, prev in (prev_series or {}).items():
        if k not in out_series:
            # Not fetched this run: the previous series, including when it was
            # last confirmed against its source, is kept exactly as it was.
            out_series[k] = prev
            verdicts[k] = ("carried-over", "absent this run, kept prior data")
            continue
        incoming = out_series[k]
        chosen, verdict, detail = merge_series(k, incoming, prev, allow_shrink)
        if _source_confirmed(verdict, incoming, prev):
            chosen = dict(chosen)
            chosen["confirmed_at"] = now
        out_series[k] = chosen
        verdicts[k] = (verdict, detail)
    # A series new this run has no previous version, so the loop above never
    # sees it; it came straight from the source, so it is confirmed now.
    for k, series in list(out_series.items()):
        if k not in (prev_series or {}) and isinstance(series, dict) and series.get("points"):
            out_series[k] = dict(series, confirmed_at=now)

    if log:
        for k, (verdict, detail) in sorted(verdicts.items()):
            if verdict in ("kept", "grafted", "new-stale", "new-allowed", "new-current", "held"):
                log(f"  [guard] {k}: {verdict.upper()} ({detail})")
        carried = [k for k, (v, _) in verdicts.items() if v == "carried-over"]
        if carried:
            log("CARRIED OVER from previous run (failed this run, kept prior "
                "data rather than deleting it): " + ", ".join(sorted(carried)))
    return verdicts


def _confirm_stamp():
    """UTC timestamp for "confirmed against its source", to the minute."""
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%MZ")


def _source_confirmed(verdict, incoming, prev):
    """Did this run's fetch confirm the series we are about to store is current?

    The freshness lights used to judge a series by the age of its latest data
    point alone, which cannot tell "old" from "overdue": an annual debt figure
    for 2023 showed amber even when 2023 was the latest the source had
    published. What the site can honestly claim is narrower and more useful --
    that on a given run the source was asked, and what we hold is the latest it
    had. That is what this stamp records.

      new, new-allowed, new-stale   the source's own series was stored
      grafted                        the source supplied the newest points
      held                           nothing: the source did not answer, so the
                                     earlier stamp stays and HOLD_DAYS runs
      kept                           the incoming series was rejected; only a
                                     confirmation if it reached at least as far
                                     as what we hold, at the same cadence (a
                                     shorter history of the same current
                                     series). A fallback to a coarser source,
                                     such as annual data standing in for
                                     monthly, confirms nothing.
    """
    if verdict in ("new", "new-allowed", "new-stale", "new-current", "grafted"):
        return True
    if verdict != "kept":
        return False
    ni, pi = _shape(incoming), _shape(prev)
    if ni is None or pi is None:
        return False
    _, _, last_new, freq_new, _ = ni
    _, _, last_prev, freq_prev, _ = pi
    if freq_new != freq_prev:
        return False
    end_new, end_prev = _period_end(last_new), _period_end(last_prev)
    return bool(end_new and end_prev and end_new >= end_prev)


def describe_verdict(verdicts):
    """One-line summary for the pipeline log."""
    counts = {}
    for v, _ in verdicts.values():
        counts[v] = counts.get(v, 0) + 1
    return ", ".join(f"{k}={v}" for k, v in sorted(counts.items()))
