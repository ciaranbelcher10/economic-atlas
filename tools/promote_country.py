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


def bump_public_count() -> None:
    """v2.0.31: every "N countries / economies" claim moves from the old public total to the
    new one (same pattern as add_country.step_counts and invariants_gate.js)."""
    import glob
    import re
    sys.path.insert(0, ROOT)
    src = open(os.path.join(ROOT, "generate_indicator_pages.py"), encoding="utf-8").read()
    roster = re.findall(r'^    "([^"]+)":\s*\("[a-z]{2}", "', src.split("COUNTRIES", 1)[1].split("\n}", 1)[0], re.M)
    n = len([r for r in roster if r not in preview.load()])
    old = n - 1
    claim = re.compile(r"(?<![\d.,])" + str(old) + r"(\+?\s+(?:[a-z-]+\s+){0,2}(?:countries|economies|country pages|individual pages)\b|-country\b)", re.I)
    for path in sorted(set(glob.glob(os.path.join(ROOT, "*.html")) + [os.path.join(ROOT, f) for f in ("mobile.js", "chooser.js", "llms.txt")])):
        if not os.path.exists(path):
            continue
        t = open(path, encoding="utf-8").read()
        u = claim.sub(lambda m: str(n) + m.group(1), t)
        if u != t:
            open(path, "w", encoding="utf-8").write(u)
    print(f"promote_country: public count {old} -> {n}")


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
    bump_public_count()   # v2.0.31: add_country skips counts for a country already in the roster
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
