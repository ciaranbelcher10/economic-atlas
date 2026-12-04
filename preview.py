"""v2.0.27 preview mode: the economies built on the live pipeline but not yet released.

preview_countries.json lists them by their generate_indicator_pages.COUNTRIES name.
A preview economy is fetched, generated and checked like any other, but no public
surface mentions or links to it: its pages carry noindex and a "Preview" bar, it is
left out of the sitemap, rankings, feeds, llms.txt, data-status, methodology-by-economy
and every menu, map, picker and count (tools/add_country.py --preview wires only the
pipeline). tools/preview_leak_gate.py enforces that; tools/promote_country.py releases it.
"""
import json
import os

ROOT = os.path.dirname(os.path.abspath(__file__))
FILE = os.path.join(ROOT, "preview_countries.json")
BAR_START, BAR_END = "<!-- PREVIEW:START -->", "<!-- PREVIEW:END -->"
NOINDEX = '<meta name="robots" content="noindex, nofollow"><!-- PREVIEW:NOINDEX -->'
BAR = (BAR_START + '<div class="preview-bar" role="note" style="background:#7A4B00;color:#fff;text-align:center;'
       'padding:8px 12px;font:600 14px/1.3 system-ui,sans-serif">Preview: not yet released. '
       'This page is not listed anywhere on the site.</div>' + BAR_END)


def load() -> list:
    try:
        return list(json.load(open(FILE, encoding="utf-8")).get("countries", []))
    except (OSError, ValueError):
        return []


def save(names) -> None:
    with open(FILE, "w", encoding="utf-8") as f:
        json.dump({"_note": "Economies in preview (v2.0.27): built and fetched, not released. See preview.py.",
                   "countries": sorted(set(names))}, f, indent=1)
        f.write("\n")


PREVIEW = set(load())


def mark(html: str) -> str:
    """Add noindex and the preview bar to a page (idempotent)."""
    if "PREVIEW:NOINDEX" not in html:
        html = html.replace("<head>", "<head>\n" + NOINDEX, 1) if "<head>" in html else html.replace("<meta charset", NOINDEX + "\n<meta charset", 1)
    if BAR_START not in html:
        i = html.find("<body")
        j = html.find(">", i) + 1
        html = html[:j] + "\n" + BAR + html[j:]
    return html


def unmark(html: str) -> str:
    """Remove noindex and the preview bar (on release)."""
    html = html.replace("\n" + NOINDEX, "").replace(NOINDEX, "")
    a, b = html.find(BAR_START), html.find(BAR_END)
    if a >= 0 and b > a:
        html = html[:a].rstrip("\n") + html[b + len(BAR_END):]
    return html
