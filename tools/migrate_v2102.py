#!/usr/bin/env python3
"""v2.1.2: chart axes say their own values. Idempotent; safe on whatever main holds.

    python3 tools/migrate_v2102.py

- Compare: the y-axis rounded money to whole trillions ("$4tn" twice for 4 and 4.5), on screen
  and in exports. It now goes through EA_axisTick (percapita.js), and trailing zeros are dropped.
- Compare in dark mode: gridlines and axis text use the theme's colours.
- My Dashboard: the y-axis goes through EA_axisTick, as on the country pages.
- Customise & export on every page: axis labels go through EA_axisTick, and a tick is no longer
  rounded to two decimals of its unit first (per-person amounts are small fractions of a million).
- percapita.js 6 -> 7; indicator-kit.js and indicator.css 18 -> 19 (generator and generated pages).
"""
import glob
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

CMP = [
    # bar chart
    ("""        y: Object.assign({grid: {color: "#E4E6E1"}, border: {display: false},
            ticks: {callback: function(v){
              if(isMoneyConcept(concept) && !isCumulative) return curFmt(v, firstReal.rawUnit || cardUnit(concept), 0);
              return axisTickLabel(v, concept, isCumulative);
            }}}, concept""",
     """        y: Object.assign({grid: {color: TOOLTIP_HAIR}, border: {display: false},
            ticks: {color: AXIS_INK, callback: axisTicks(function(v){
              if(isMoneyConcept(concept) && !isCumulative) return curFmt(v, firstReal.rawUnit || cardUnit(concept), 0);
              return axisTickLabel(v, concept, isCumulative);
            })}}, concept"""),
    ("""        x: {grid: {display: false}, border: {color: "#E4E6E1"}}
""", """        x: {grid: {display: false}, border: {color: TOOLTIP_HAIR}, ticks: {color: AXIS_INK}}
"""),
    # line chart
    ("""        legend: {position: "bottom", labels: {boxWidth: 10, font: {size: 11}}},
        tooltip: {
          backgroundColor: TOOLTIP_BG""", """        legend: {position: "bottom", labels: {color: AXIS_INK, boxWidth: 10, font: {size: 11}}},
        tooltip: {
          backgroundColor: TOOLTIP_BG"""),
    ("""        x: {type: "category", grid: {display: false}, border: {color: "#E4E6E1"},
            ticks: {maxTicksLimit""", """        x: {type: "category", grid: {display: false}, border: {color: TOOLTIP_HAIR},
            ticks: {color: AXIS_INK, maxTicksLimit"""),
    ("""        y: Object.assign({grid: {color: "#E4E6E1"}, border: {display: false}, ticks: {callback: function(v){
          if(isCurrencyMetric) return curFmt(v, cardUnit(concept), 0);
          return axisTickLabel(v, concept);
        }}}, concept""", """        y: Object.assign({grid: {color: TOOLTIP_HAIR}, border: {display: false}, ticks: {color: AXIS_INK, callback: axisTicks(function(v){
          if(isCurrencyMetric) return curFmt(v, cardUnit(concept), 0);
          return axisTickLabel(v, concept);
        })}}, concept"""),
    # export of the bar chart
    ("? function(v){ return curFmt(v, czRawUnit || cardUnit(concept), 0); }",
     "? function(v){ return curFmt(v, czRawUnit || cardUnit(concept), 2); }"),
    ("""function buildBarChart(canvas, concept){
""", """// v2.1.2: y-axis labels that differ and say their own value, without trailing zeros ("$500bn", "$1tn", "$1.5tn")
function axisTicks(fmt){
  return function(v, i, ticks){
    var s = window.EA_axisTick ? EA_axisTick(fmt, v, i, ticks) : fmt(v);
    return String(s).replace(/(\\.\\d*[1-9])0+(?!\\d)|\\.0+(?!\\d)/, function(m, keep){ return keep || ""; });
  };
}
function buildBarChart(canvas, concept){
"""),
]
HAIR = 'var TOOLTIP_HAIR = _cs.getPropertyValue("--hair").trim() || "#E4E6E1";\n'
INK = 'var AXIS_INK = _cs.getPropertyValue("--ink2").trim() || "#5A6167";\n'
DASH = ("maxTicksLimit: 6, callback: function(v){ return fmtY(v); }}}",
        "maxTicksLimit: 6, callback: function(v, i, t){ return window.EA_axisTick ? EA_axisTick(fmtY, v, i, t) : fmtY(v); }}}")

TICK = re.compile(r"^( *)function (czm?)AxisTickLabel\(v, allTicks, fmtY\)\{\n +var raw = Math\.round\(v \* 100\) / 100;\n", re.M)
REF = "fmtY(Math.round(refVal * 100) / 100);\n"


def exports(t):
    m = TICK.search(t)
    if not m:
        return t
    pad, cz = m.groups()
    new = f"""{pad}// v2.1.2: labels that differ and say their own value (EA_axisTick, percapita.js)
{pad}function {cz}AxisTickLabel(v, allTicks, fmtY){{
{pad}  if(!allTicks.eaBase && typeof window !== "undefined" && window.EA_axisTick && allTicks.indexOf(v) >= 0){{
{pad}    var base = allTicks.slice(); base.eaBase = true;   // the plain label, for EA_axisTick to refine
{pad}    var one = function(x){{ return {cz}AxisTickLabel(x, base, fmtY); }};
{pad}    return {cz}TrimAxisZeros(EA_axisTick(one, v, allTicks.indexOf(v), allTicks.map(function(x){{ return {{value: x}}; }})));
{pad}  }}
{pad}  var top = Math.max.apply(null, allTicks.map(Math.abs)), raw = Math.abs(v) < top * 1e-9 ? 0 : +v.toPrecision(12);
"""
    at = t.index(REF, m.end())
    assert at - m.end() < 500, "export axis label: unexpected code"
    return t[:m.start()] + new + t[m.end():at] + "fmtY(+refVal.toPrecision(12));\n" + t[at + len(REF):]


def main():
    n = {"compare": 0, "dashboard": 0, "exports": 0, "versions": 0}
    paths = [os.path.join(ROOT, "generate_indicator_pages.py")]
    for d in ("", "indicators", "embed", "rankings"):
        paths += sorted(glob.glob(os.path.join(ROOT, d, "*.html")))
    for p in paths:
        base = os.path.relpath(p, ROOT)
        with open(p, encoding="utf-8", newline="") as f:
            old = t = f.read()
        if base == "compare.html" and "function axisTicks(" not in t:
            for a, b in CMP + [(HAIR, HAIR + INK)]:
                assert t.count(a) == 1, f"compare.html: expected once, found {t.count(a)}: {a[:70]}"
                t = t.replace(a, b)
                n["compare"] += 1
        if base == "dashboard.html" and DASH[0] in t:
            t = t.replace(*DASH); n["dashboard"] += 1
        if os.sep not in base and base.endswith(".html"):
            u = exports(t)
            n["exports"] += u != t
            t = u
        u = t.replace("percapita.js?v=6", "percapita.js?v=7").replace("indicator-kit.js?v=18", "indicator-kit.js?v=19") \
             .replace("indicator.css?v=18", "indicator.css?v=19").replace('KIT_VERSION = "18"', 'KIT_VERSION = "19"')
        n["versions"] += u != t
        t = u
        if t != old:
            with open(p, "w", encoding="utf-8", newline="") as f:
                f.write(t)
    print("migrate_v2102: changes:", n)


if __name__ == "__main__":
    main()
