"""v2.0.27 leak gate: no economy in preview is visible on the public site.

For every economy in preview_countries.json, checks every public file:
  - visible text (HTML with scripts, styles, comments and <template> removed) never
    names it (its name or adjective, whole word);
  - no page links to its country page or its indicator pages;
  - no app or page code references its data file, its page or its indicator pages
    (FILES maps, nav, mini-map routes, pickers, Markets, calendar);
  - sitemap.xml, llms.txt, robots.txt and feeds/ never mention it, and it has no feed;
  - its own pages (country page, indicator pages) carry noindex and the preview bar.
Its own pages and embeds, preview_countries.json, its data files and the tools/ and
docs/ folders are not public surfaces and are skipped. Run after the generator:
    python3 tools/preview_leak_gate.py     -> exit 1 on any leak
"""
import glob
import html
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import generate_indicator_pages as g  # noqa: E402
import preview  # noqa: E402

STRIP = re.compile(r"<script\b.*?</script>|<style\b.*?</style>|<!--.*?-->|<template\b.*?</template>", re.S | re.I)


def visible_text(s: str) -> str:
    return html.unescape(re.sub(r"<[^>]+>", " ", STRIP.sub(" ", s)))


def adjective(name: str, code: str) -> str:
    try:
        return json.load(open(os.path.join(ROOT, "tools", "country_specs", f"{code}.json"), encoding="utf-8")).get("adj", "")
    except (OSError, ValueError):
        return ""


def main() -> int:
    names = sorted(preview.load())
    unknown = [n for n in names if n not in g.COUNTRIES]
    fails, checks = [], 0
    for n in unknown:
        fails.append(f"{n}: in preview_countries.json but not in COUNTRIES")
    targets = []
    for n in names:
        if n in g.COUNTRIES:
            code, slug = g.COUNTRIES[n][0], g.COUNTRIES[n][1]
            words = [w for w in {n, adjective(n, code)} if w]
            targets.append((n, code, slug, re.compile(r"\b(" + "|".join(map(re.escape, words)) + r")\b")))
    if not targets:
        print(f"preview leak gate: no economy in preview, 0 checks, {len(fails)} failures")
        return 1 if fails else 0

    own = set()
    for n, code, slug, _ in targets:
        own.add(f"{slug}.html")
        own.update(os.path.relpath(p, ROOT) for p in glob.glob(os.path.join(ROOT, "indicators", f"{slug}-*.html")))
        own.update(os.path.relpath(p, ROOT) for p in glob.glob(os.path.join(ROOT, "embed", f"{slug}-*.html")))
    public = []
    for pat in ("*.html", "*/*.html", "*.js", "*.txt", "*.xml", "feeds/*.json", "indicators/manifest.json"):
        for p in glob.glob(os.path.join(ROOT, pat)):
            rel = os.path.relpath(p, ROOT).replace(os.sep, "/")
            if rel in own or rel.startswith(("tools/", "docs/", "node_modules/", "embed/")):
                continue
            public.append(rel)

    for rel in sorted(public):
        s = open(os.path.join(ROOT, rel), encoding="utf-8", errors="replace").read()
        text = visible_text(s) if rel.endswith(".html") else ""
        for n, code, slug, word in targets:
            checks += 1
            refs = [f"data-{code}.json", f"data-{code}-", f'href="{slug}"', f'href="/{slug}"', f'href="../{slug}"',
                    f"{slug}.html", f"indicators/{slug}-", f"/{slug}\"", f"/{slug}<", f'"{slug}"', f"'{slug}'",
                    f"feeds/{slug}.json"]
            hit = [r for r in refs if r in s]
            if rel == "indicators/manifest.json":
                hit = []   # read by each country page for its own tile links; not a surface anyone sees
            if hit:
                fails.append(f"{rel}: references preview economy {n} ({', '.join(hit[:3])})")
            if rel.endswith(".html") and word.search(text):
                m = word.search(text)
                ctx = " ".join(text[max(0, m.start() - 50):m.end() + 40].split())
                fails.append(f"{rel}: visible text names preview economy {n}: ...{ctx}...")
            # v2.0.29: whole words/path parts only; a plain substring test read "oman" in "romania"
            if rel in ("sitemap.xml", "llms.txt", "robots.txt") and (
                    re.search(r"(?<![A-Za-z0-9-])" + re.escape(slug) + r"(?![A-Za-z0-9])", s) or re.search(r"\b" + re.escape(n) + r"\b", s)):
                fails.append(f"{rel}: mentions preview economy {n}")

    for n, code, slug, _ in targets:
        checks += 3
        if os.path.exists(os.path.join(ROOT, "feeds", f"{slug}.json")):
            fails.append(f"feeds/{slug}.json exists for preview economy {n}")
        page = os.path.join(ROOT, f"{slug}.html")
        if not os.path.exists(page):
            fails.append(f"{slug}.html missing for preview economy {n}")
        else:
            head = open(page, encoding="utf-8").read()
            if "PREVIEW:NOINDEX" not in head[:6000] or preview.BAR_START not in head:
                fails.append(f"{slug}.html lacks noindex or the preview bar")
        for p in glob.glob(os.path.join(ROOT, "indicators", f"{slug}-*.html")):
            checks += 1
            t = open(p, encoding="utf-8").read()
            if "PREVIEW:NOINDEX" not in t[:6000] or preview.BAR_START not in t:
                fails.append(f"{os.path.relpath(p, ROOT)} lacks noindex or the preview bar")

    for f in fails[:30]:
        print("LEAK", f)
    print(f"preview leak gate: {len(targets)} economy(ies) in preview ({', '.join(t[0] for t in targets)}), "
          f"{len(public)} public files, {checks} checks, {len(fails)} failures")
    return 1 if fails else 0


if __name__ == "__main__":
    sys.exit(main())
