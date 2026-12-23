#!/usr/bin/env python3
"""v2.0.38: the page edits of this release. Idempotent; safe on whatever main holds.

    python3 tools/migrate_v2038.py

- Exchange-rate citations (pages, data-metric-sources.json, country specs): this year's months
  use the BIS's monthly average rate (fx_recent.py). The aside that no monthly source exists goes.
- "Adjust for inflation" note: says that GDP per capita stays in current prices.
- Compare: the yearly currency change reads the annual rates only.
- Methodology: the exchange-rate paragraph says the same.
- Homepage on phones: the map card takes its final shape before the first paint (layout shift).
- style.css 67 -> 68 (contrast of the homepage's "Popular" links).
"""
import glob
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SENT = " Months after the last published year use the Bank for International Settlements' average rate for the month, or the nearest month it has."
SKIP = {"Ethiopia", "Tanzania"}   # the BIS has no current rate for either
ASIDE = re.compile(r", annual resolution, coarser than [^)\"]*\)")
RATE = [re.compile(r"onvert(?:s|ed)\b[^\"\n]*?PA\.NUS\.FCRF(?:[^\"\n.]|\.(?=\S))*?\.(?=[ \"\\])"),
        re.compile(r"at that year(?:'|\\u2019|’)s (?:World Bank rate|annual rate \([^)\"]*\))\.(?=[ \"\\])")]

NOTE_OLD = 'notes.push("GDP shown in real terms (chained volume / constant prices)");'
NOTE_NEW = ('notes.push("GDP shown in real terms (chained volume / constant prices)" + (s.gdp_per_capita ? '
            '"; GDP per capita stays in current prices" + (TOGGLE_STATE.capita ? "" : " (turn on Per capita for real GDP per person)") : ""));')

CMP_OLD = "  var annual = /^\\d{4}$/.test(String(fx.history[fx.history.length - 1][0]));"
CMP_NEW = ("  // v2.0.38: annual rates can be followed by this year's months; the annual figures are the series\n"
           "  var annual = fx.history.some(function(p){ return /^\\d{4}$/.test(String(p[0])); });")

METH_OLD = ("For Argentina, Chile, Colombia, Indonesia, Israel, Morocco, Poland and Turkey only an annual rate history is "
            "available, so each figure is converted at its year's rate; the \u24d8 on those pages says so.")
METH_NEW = ("For some economies, such as Argentina, Colombia, Indonesia, Israel, Poland and Turkey, the rates are the World Bank's "
            "annual averages, so each figure is converted at its year's rate; months after the World Bank's latest year use the "
            "Bank for International Settlements' monthly averages. The \u24d8 on those pages says so.")

MAP_ANCHOR = '</div>\n<section class="home-go"'
MAP_SCRIPT = """<script>/* v2.0.38: on phones, the card's final shape before the first paint (mobile.js initMapCollapse does the rest) */
(function(){ if(!window.matchMedia || !matchMedia("(max-width:760px)").matches) return;
  var w = document.querySelector(".mapwrap"), c = w && w.querySelector(".home-mapcap"); if(!w) return;
  w.classList.add("mm-collapsible"); if(c){ c.classList.add("ea-maphint"); w.parentNode.insertBefore(c, w); } })();
</script>
"""


def strings(t, pos):
    """Bounds of the double-quoted string holding pos."""
    a = pos
    while a > 0 and not (t[a] == '"' and t[a - 1] != "\\"):
        a -= 1
    b = pos
    while b < len(t) and not (t[b] == '"' and t[b - 1] != "\\"):
        b += 1
    return a, b


def cite(t):
    n = 0
    t, k = ASIDE.subn(", annual average)", t)
    ends = {}
    for rx in RATE:
        for m in rx.finditer(t):
            a, b = strings(t, m.end() - 1)
            if SENT not in t[a:b]:
                ends[a] = max(ends.get(a, 0), m.end())
    for e in sorted(ends.values(), reverse=True):
        t = t[:e] + SENT + t[e:]
        n += 1
    return t, n


def main():
    n = {"citations": 0, "note": 0, "map": 0, "compare": 0, "methodology": 0, "css": 0}
    pages = sorted(glob.glob(os.path.join(ROOT, "*.html")))
    specs = sorted(glob.glob(os.path.join(ROOT, "tools", "country_specs", "*.json")))
    extra = [os.path.join(ROOT, f) for f in ("data-metric-sources.json", "generate_indicator_pages.py")]
    for p in pages + specs + extra:
        base = os.path.basename(p)
        old = t = open(p, encoding="utf-8").read()
        if base == "data-metric-sources.json":
            # leave the skipped economies' blocks alone
            spans, at, k, out = [], 0, 0, ""
            for name in SKIP:
                m = re.search(r'\n? *"%s":\s*\{' % name, t)
                if m:
                    depth, i = 0, m.end() - 1
                    while True:
                        depth += (t[i] == "{") - (t[i] == "}")
                        i += 1
                        if depth == 0:
                            break
                    spans.append((m.start(), i))
            for x, y in sorted(spans) + [(len(t), len(t))]:
                part, c = cite(t[at:x])
                out, k, at = out + part + t[x:y], k + c, y
            t = out
            n["citations"] += k
        elif base != "generate_indicator_pages.py" and base.rsplit(".", 1)[0].capitalize() not in SKIP:
            t, k = cite(t)
            n["citations"] += k
        if NOTE_OLD in t and p in pages:
            t = t.replace(NOTE_OLD, NOTE_NEW); n["note"] += 1
        if base == "index.html" and "v2.0.38: on phones" not in t:
            assert t.count(MAP_ANCHOR) == 1, "homepage map card not found"
            t = t.replace(MAP_ANCHOR, "</div>\n" + MAP_SCRIPT + MAP_ANCHOR[len("</div>\n"):]); n["map"] += 1
        if base == "methodology.html" and METH_OLD in t:
            t = t.replace(METH_OLD, METH_NEW); n["methodology"] += 1
        if base == "compare.html" and CMP_OLD in t:
            t = t.replace(CMP_OLD, CMP_NEW); n["compare"] += 1
        if "style.css?v=67" in t:
            t = t.replace("style.css?v=67", "style.css?v=68"); n["css"] += 1
        if t != old:
            open(p, "w", encoding="utf-8").write(t)
    print("migrate_v2038: changes:", n)


if __name__ == "__main__":
    main()
