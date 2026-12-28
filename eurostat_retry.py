"""Retry Eurostat requests that fail for a passing reason (v2.1.4).

In the 24 Dec 2026 16:42 run nine series left Eurostat for a backup source
after a single unanswered request. A request to ec.europa.eu that times out,
loses its connection, or gets 429 or 5xx is now repeated after 5 s, then 15 s.
Other replies (such as 400 for a query with no data) are returned at once.

Waiting and repeated requests together may use at most EUROSTAT_RETRY_BUDGET
seconds per process (default 90; 0 disables). Once that is used, or a request
still fails after both repeats, later failures are final at once, so an
outage cannot stretch the hourly job. Every other host is untouched.

Importing this module wraps requests.get, as oecd_turn.py does for the OECD.
"""
import os
import time

import requests

WAITS = (5.0, 15.0)
BUDGET = float(os.environ.get("EUROSTAT_RETRY_BUDGET", "90"))
_state = {"spent": 0.0, "dead": False}
_PASSING = (requests.exceptions.ConnectionError, requests.exceptions.Timeout,
            requests.exceptions.ChunkedEncodingError)


def _failed(resp):
    code = getattr(resp, "status_code", None)
    return isinstance(code, int) and (code == 429 or 500 <= code < 600)


def wrap(get, sleep=time.sleep, clock=time.monotonic):
    if getattr(get, "_eurostat_retry", False):
        return get

    def get_with_retry(url, *args, **kwargs):
        if not str(url).startswith("https://ec.europa.eu/eurostat/"):
            return get(url, *args, **kwargs)
        for attempt in range(len(WAITS) + 1):
            resp = exc = None
            began = clock()
            try:
                resp = get(url, *args, **kwargs)
            except _PASSING as e:
                exc = e
            if attempt:
                _state["spent"] += clock() - began
            if exc is None and not _failed(resp):
                return resp
            why = type(exc).__name__ if exc else f"HTTP {resp.status_code}"
            last = attempt == len(WAITS)
            if last or _state["dead"] or _state["spent"] + WAITS[attempt] > BUDGET:
                if not _state["dead"] and BUDGET > 0:
                    print(f"  [eurostat-retry] {why}; giving up, later failures are final at once")
                _state["dead"] = True
                if exc:
                    raise exc
                return resp
            print(f"  [eurostat-retry] {why}; waiting {WAITS[attempt]:.0f}s, "
                  f"retry {attempt + 1}/{len(WAITS)}")
            sleep(WAITS[attempt])
            _state["spent"] += WAITS[attempt]

    get_with_retry._eurostat_retry = True
    return get_with_retry


requests.get = wrap(requests.get)
