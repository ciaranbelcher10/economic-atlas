#!/usr/bin/env python3
"""v2.0.40: page edits. Idempotent; run on whatever main holds.

    python3 tools/migrate_v2040.py

- Homepage: "Straight to the numbers" is a plain list of links (no emoji, no cards).
- Markets: every economy has a region, so the region buttons add up (Costa Rica was missing).
- Citations: Czechia and Hungary bond yields and Lithuania's employment rate name the stand-in
  series their fetchers use when the first source does not answer.
- Calendar: Sweden's past entries dated on the day the rate took effect are removed.
"""
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
done = {}


def edit(name, fn):
    p = os.path.join(ROOT, name)
    old = open(p, encoding="utf-8").read()
    new = fn(old)
    done[name] = int(new != old)
    if new != old:
        open(p, "w", encoding="utf-8").write(new)


def home(t):
    t = re.sub(r'<span class="hc-ic" aria-hidden="true">[^<]*</span>', "", t)
    if ".hc-ic" not in t:
        return t
    a = t.index(".home-go-grid{display:grid;")
    b = t.index("\n", t.index(".home-card .hc-d{font-size:12.5px;"))
    t = t[:a] + """.home-go-grid{display:grid; grid-template-columns:repeat(2,minmax(0,1fr)); column-gap:32px; border-top:1px solid var(--hair);}
.home-card{display:grid; grid-template-columns:110px 1fr; column-gap:12px; align-items:baseline; padding:11px 2px;
  border-bottom:1px solid var(--hair); color:inherit; text-decoration:none;}
.home-card .hc-t{font-weight:600; font-size:15px; color:#37659E; text-decoration:underline; text-underline-offset:3px;}
html[data-theme="dark"] .home-card .hc-t{color:#9CC3E8;}
.home-card:hover .hc-t{color:var(--ink);}
.home-card:focus-visible{outline:2px solid var(--blue); outline-offset:2px;}
.home-card .hc-d{font-size:13px; color:var(--ink2);}""" + t[b:]
    a = t.index("  .home-go-grid{grid-template-columns:repeat(2,minmax(0,1fr)); gap:8px;}")
    b = t.index("\n", t.index("  .home-card .hc-d{font-size:12px;}")) + 1
    return t[:a] + "  .home-go-grid{grid-template-columns:1fr;}\n  .home-card{padding:12px 2px;}\n" + t[b:]


REGIONS = {
    "Europe": "ez de fr it es nl dk ie no ch se at pl be pt fi gr cz hu ro sk hr bg lt ee lv si lu cy mt is uk ru ua rs ba al mk",
    "Americas": "us ca mx br cl co ar pe cr do gt uy py hn jm",
    "Asia-Pacific": "jp in au kr id sg th cn my nz ph tw hk vn pk bd kz uz lk az ge am mn np",
    "Middle East and Africa": "il za ma tr sa ng eg ke ae dz qa kw et gh om ao ci tz ug jo tn bh zm",
}


def markets(t):
    for name, codes in REGIONS.items():
        t, n = re.subn(r'(\["' + re.escape(name) + r'",")[a-z ]+("\])', lambda m: m.group(1) + codes + m.group(2), t)
        assert n == 1, f"markets.html: {name} found {n} times"
    return t


NOTES = [("ECB long-term interest rate for convergence purposes (IRS, M.CZ.L.L40.CI.0000.CZK.N.Z", "; OECD series IRLTLT01CZM156N when the ECB's is unavailable"),
         ("ECB long-term interest rate for convergence purposes (IRS, M.HU.L.L40.CI.0000.HUF.N.Z", "; OECD series IRLTLT01HUM156N when the ECB's is unavailable")]


def cite(t):
    for a, b in NOTES:
        t = t.replace(a + ")", a + b + ")")
    return t


def sources(t):
    t = cite(t)
    d = json.loads(t)
    s = d["Lithuania"]["employment_rate"]["source"]
    if "lfsq_ergan" not in s:
        new = s.rstrip(".") + "; table lfsq_ergan, not seasonally adjusted, when that one is unavailable."
        a = json.dumps(s, ensure_ascii=False)
        i = t.index('"Lithuania"')
        j = t.index(a, i)
        t = t[:j] + json.dumps(new, ensure_ascii=False) + t[j + len(a):]
        json.loads(t)
    return t


def sweden(t):
    d = json.loads(t)
    keep = [e for e in d["events"] if not (e["date"] in ("2026-09-30", "2026-11-11", "2026-12-23") and e["concept"] == "rate_decision")]
    if len(keep) == len(d["events"]):
        return t
    d["events"] = keep
    return json.dumps(d, indent=2)


edit("index.html", home)
edit("markets.html", markets)
edit("czechia.html", cite)
edit("hungary.html", cite)
edit("data-metric-sources.json", sources)
edit("data-calendar-se.json", sweden)
print("migrate_v2040: files changed:", done)
