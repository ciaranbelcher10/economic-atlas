#!/usr/bin/env python3
"""v2.1.3: calendar.html (tools/migrate_v2103.py), then four economies move to better sources:

  Serbia                  inflation monthly (Eurostat HICP), unemployment quarterly (Eurostat)
  North Macedonia         unemployment monthly, GDP growth quarterly as well as annual (Eurostat)
  Bosnia and Herzegovina  unemployment monthly, from 2021 (Eurostat)
  Bahrain                 unemployment from the IMF WEO (national rate) instead of the World Bank's ILO model

    python3 tools/release_v213.py

Only the changed series are written into the current data files (tools/v2103_series.json), so newer
bot data for every other series is kept; a series already moved is left alone. Idempotent.
"""
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
os.chdir(ROOT)

LUR = "IMF World Economic Outlook (LUR) · unemployment rate, national definition, % of the labour force, annual · actual years only."
JOB = "The share of the labour force that wants a job and is actively looking, but can't find one."
JOB_EU = "The share of people aged 15 to 74 in the labour force who want a job and are actively looking, but can't find one."
UNE_M = "Eurostat une_rt_m · unemployment rate, ILO definition, ages 15 to 74, seasonally adjusted, monthly{}."
UNE_Q = "Eurostat une_rt_q · unemployment rate, ILO definition, ages 15 to 74, seasonally adjusted, quarterly, from 2010."
CITE = {
    "Serbia": {
        "cpi": {"source": "Eurostat prc_hicp_minr · harmonised index of consumer prices (HICP), all items, change on the same month a year earlier, monthly, from December 2006.",
                "description": "How much consumer prices are rising compared with a year ago, on the EU's harmonised index (HICP). Serbia's national CPI can differ slightly."},
        "cpi_mom": {"source": "Eurostat prc_hicp_minr · harmonised index of consumer prices (HICP), all items, change on the previous month, not seasonally adjusted.",
                    "description": "How much consumer prices changed in the month, on the EU's harmonised index (HICP). Not seasonally adjusted."},
        "unemployment": {"source": UNE_Q, "description": JOB_EU},
    },
    "North Macedonia": {
        "unemployment": {"source": UNE_M.format(", from 2006"), "description": JOB_EU},
        "gdp_growth_yoy": {"source": "Eurostat namq_10_gdp · real GDP, change on the same quarter a year earlier, seasonally and calendar adjusted, quarterly, from 2001.",
                           "description": "How much bigger or smaller the economy is than a year earlier, adjusted for inflation.",
                           "dollar": "A growth rate (%) is currency-agnostic, converting the underlying denars to dollars doesn't change the percentage change. “Dollarise” has no effect on this figure."},
    },
    "Bosnia and Herzegovina": {"unemployment": {"source": UNE_M.format(", from 2021"), "description": JOB_EU}},
    "Bahrain": {"unemployment": {"source": LUR, "description": JOB}},
}
ILO_NOTE = "Unemployment is the International Labour Organization's modelled annual estimate, published by the World Bank, not a national survey figure."
WEO_NOTE = "Unemployment is the national definition as reported to the IMF World Economic Outlook, annual, actual years only."
EU_NOTE = "Unemployment is Eurostat's {} rate from the Labour Force Survey, on the International Labour Organization's definition, ages 15 to 74 and seasonally adjusted{}."
TEXT = {   # the same sentences stand in the page notes, methodology_limit and methodology.html
    "Serbia": [("Inflation is the IMF World Economic Outlook's annual figure, the change in the year's average consumer prices, actual years only: the IMF's monthly series for Serbia is not current.",
                "Inflation is Eurostat's harmonised index of consumer prices (HICP) for Serbia: the change in the all-items index on twelve months, shown from December 2006, and on the previous month."),
               (WEO_NOTE, EU_NOTE.format("quarterly", "; it is shown from 2010"))],
    "North Macedonia": [(WEO_NOTE, EU_NOTE.format("monthly", "; it is shown from 2006")),
                        ("GDP and growth are annual, from the World Bank: the IMF's quarterly national accounts for North Macedonia are missing or not current.",
                         "GDP, real GDP and annual growth are annual, from the World Bank. Quarterly growth, the change on the same quarter a year earlier, is Eurostat's published rate, seasonally and calendar adjusted; it is shown from 2001.")],
    "Bosnia and Herzegovina": [(ILO_NOTE, EU_NOTE.format("monthly", "; it is shown from 2021, when the series starts"))],
    "Bahrain": [(ILO_NOTE, WEO_NOTE)],
}
SPEC = {"Serbia": "rs", "North Macedonia": "mk", "Bosnia and Herzegovina": "ba", "Bahrain": "bh"}
ANNUAL_LABELS = {"Serbia": ["cpi", "unemployment"], "North Macedonia": ["unemployment"], "Bosnia and Herzegovina": ["unemployment"], "Bahrain": []}
MARK = {"Bahrain": "IMF World Economic Outlook"}   # else Eurostat: how a series already moved is known


def die(msg):
    sys.exit(f"release_v213: {msg}")


def read(p):
    with open(p, encoding="utf-8", newline="") as f:
        return f.read()


def write(p, old, new):
    if new != old:
        with open(p, "w", encoding="utf-8", newline="") as f:
            f.write(new)
    return new != old


def swap(text, pairs, where):
    for a, b in pairs:
        if b in text:
            continue
        if text.count(a) != 1:
            die(f"{where}: expected once, found {text.count(a)}: {a[:70]}")
        text = text.replace(a, b)
    return text


def run(*cmd, must=True):
    r = subprocess.run([sys.executable, *cmd], capture_output=True, text=True)
    if must and r.returncode:
        die(f"{' '.join(cmd)} failed\n{(r.stdout + r.stderr)[-1500:]}")
    return r


def data():
    new, moved = json.load(open("tools/v2103_series.json", encoding="utf-8")), []
    for name, c in SPEC.items():
        p = f"data-{c}.json"
        old = read(p)
        d = json.loads(old)
        for k, s in new[c].items():
            have = d["series"].get(k)
            if have and MARK.get(name, "Eurostat") in have.get("label", ""):
                continue
            d["series"][k] = s
            for meta in ("new_points", "new_points_meta"):   # "new" markers of the series it replaces
                if isinstance(d.get(meta), dict):
                    d[meta].pop(k, None)
            moved.append(f"{c}.{k}")
        write(p, old, json.dumps(d, ensure_ascii=False, separators=(",", ":")) if any(m.startswith(c + ".") for m in moved) else old)
    print("data: " + (", ".join(moved) or "already moved"))


def texts():
    p = "data-metric-sources.json"
    old = read(p)
    S = json.loads(old)
    for name, ks in CITE.items():
        for k, v in ks.items():
            S[name][k] = {**S[name].get(k, {}), **v}
        cp = f"tools/country_specs/{SPEC[name]}.citations.json"
        c_old = read(cp)
        c = json.loads(c_old)
        c[name] = S[name]
        indent = len(re.match(r"\{\n( +)", c_old).group(1)) if c_old.startswith("{\n") else None
        write(cp, c_old, json.dumps(c, ensure_ascii=False, indent=indent) + ("\n" if c_old.endswith("\n") else ""))
        sp = f"tools/country_specs/{SPEC[name]}.json"
        s_old = read(sp)
        s = json.loads(s_old)
        limit = s["methodology_limit"]
        s["methodology_limit"] = swap(limit, TEXT[name], sp)
        for sec, note in s["notes"].items():
            s["notes"][sec] = swap(note, [t for t in TEXT[name] if t[0] in note], sp)
        for k in ANNUAL_LABELS[name]:
            s["chart_titles"].pop(k, None)
            s["tile_labels"].pop(k, None)
        write(sp, s_old, json.dumps(s, ensure_ascii=not re.search(r"[^\x00-\x7f]", s_old), indent=2) + ("\n" if s_old.endswith("\n") else ""))
    write(p, old, json.dumps(S, ensure_ascii=False, indent=2) + ("\n" if old.endswith("\n") else ""))

    p = "methodology.html"
    t = old = read(p)
    for name in SPEC:
        i = t.index(f'id="limit-{name.lower().replace(" ", "-")}"')
        j = t.index("</details>", i)
        t = t[:i] + swap(t[i:j], TEXT[name], p + " " + name) + t[j:]
    write(p, old, t)

    p = "compare.html"
    t = old = read(p)
    for name, ks in CITE.items():
        i = t.index(f'  "{name}": {{\n    ')
        j = t.index("\n  }", i)
        head, rows = t[i:j].split("\n", 1)
        rows = dict(re.match(r"    (\w+): (.*?),?$", r).groups() for r in rows.split("\n"))
        rows.update({k: json.dumps(v["source"], ensure_ascii=False) for k, v in ks.items()})
        tail = "," if t[i:j].endswith(",") else ""
        t = t[:i] + head + "\n" + ",\n".join(f"    {k}: {rows[k]}" for k in sorted(rows)) + tail + t[j:]
    write(p, old, t)
    print("citations, notes, methodology and Compare sources written")


def main():
    print(run("tools/migrate_v2103.py").stdout.strip())
    data()
    print(run("merge_population.py").stdout.strip().splitlines()[-1])   # real GDP and PPP anchors
    texts()
    for c in SPEC.values():
        run("tools/build_country_page.py", f"tools/country_specs/{c}.json", "--force")
    print(f"rebuilt {len(SPEC)} country pages")
    print(run("generate_indicator_pages.py").stdout.strip().splitlines()[-1])
    r = run("generate_og_images.py", must=False)
    print("social cards drawn" if r.returncode == 0 else "social cards not drawn here; the next Refresh data run draws them")


if __name__ == "__main__":
    main()
