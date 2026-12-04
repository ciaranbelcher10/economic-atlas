"""v2.0.27: release an economy from preview to the public site.

    python3 tools/promote_country.py tools/country_specs/<code>.json [--check]

1. runs tools/add_country.py on the spec in full (nav, maps, Compare, Chartmaker,
   Dashboard, Markets, pickers and groups, counts, homepage catalogue, About,
   methodology, alert links): the public wiring that --preview left out;
2. removes the economy from preview_countries.json;
3. removes noindex and the preview bar from its country page.
Then run generate_indicator_pages.py (its indicator pages lose noindex and join the
sitemap, rankings, feeds and llms.txt) and the gates, country_surfaces_gate.py first.
"""
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import preview  # noqa: E402


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 1:
        print("usage: promote_country.py tools/country_specs/<code>.json [--check]")
        return 2
    spec = json.load(open(args[0], encoding="utf-8"))
    name, slug = spec["name"], spec["slug"]
    if name not in preview.load():
        print(f"promote_country: {name} is not in preview_countries.json; nothing to release")
        return 1
    check = "--check" in sys.argv
    r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "add_country.py"), args[0]] + (["--check"] if check else []))
    if r.returncode:
        return r.returncode
    if check:
        print(f"promote_country --check: would release {name} (preview list, {slug}.html noindex and bar)")
        return 0
    preview.save([n for n in preview.load() if n != name])
    page = os.path.join(ROOT, f"{slug}.html")
    if os.path.exists(page):
        s = open(page, encoding="utf-8").read()
        t = preview.unmark(s)
        if t != s:
            open(page, "w", encoding="utf-8").write(t)
    print(f"promote_country: {name} released. Next: python3 generate_indicator_pages.py, then the gates "
          f"(country_surfaces_gate.py, preview_leak_gate.py, sitemap_gate.py, invariants_gate.js, sampledata_gate.js)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
