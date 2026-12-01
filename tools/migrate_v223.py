"""v2.0.23 migration: SEO quality fixes after the late-November Google drop.

1. Login modal out of the page text. Every page that carries the login /
   sign-up modal (1,199 today) had its ~80 words ("Log in Welcome back.
   Already have an account? ...") straight after the nav, ahead of the page's
   own content. The modal now ships inside a <template id="authModalTpl">,
   whose contents are inert (not page text for browsers or search engines),
   and the auth script adds it to the end of <body> as its first step, before
   it looks up any modal element. Behaviour is unchanged.

2. Dataset descriptions. The 62 Datasets in index.html's DataCatalog
   (v2.0.15) had no description, which Google requires (50 to 5,000
   characters): Search Console listed them as invalid items. Each gets the
   text from tools/catalog_text.py, built from the series its data file
   serves. tools/add_country.py writes the same text for new countries.

3. Authorship. Every page with a footer (not 404.html or the embeds) ends
   its footer with "Built by Ciaran Belcher, economist." and an "About the
   author" button to about#author; generate_indicator_pages.FOOTER_HTML gets
   the same line so regenerated pages keep it. about.html gains a "Who
   builds it" section (#author) and a Person JSON-LD node; index.html's
   Organization node gains that Person as founder.

Run on deploy (idempotent; a second run prints "nothing to do"):
    python3 tools/migrate_v223.py
It also patches generate_indicator_pages.py, so the hourly regeneration of
the indicator pages keeps the template form.
"""
from __future__ import annotations

import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODAL = re.compile(r'<div class="auth-modal" id="authModal" hidden>\n.*?\n</div>\n', re.S)
ANCHOR = 'var authBtn = document.getElementById("authBtn");'
TPL_OPEN = '<template id="authModalTpl">\n'
TPL_CLOSE = '</template>\n'
MOUNT = ('// v2.0.23: the login modal ships inert in <template id="authModalTpl"> so its text is not page content; '
         'add it at the end of <body> before any modal element is looked up.\n'
         '  (function(){ var t = document.getElementById("authModalTpl"); '
         'if (t && !document.getElementById("authModal")) { document.body.appendChild(t.content.cloneNode(true)); '
         't.parentNode.removeChild(t); } })();\n  ')


def migrate_text(s: str) -> tuple[str, bool]:
    """Wrap the modal in a template and mount it at the start of the auth script."""
    if 'id="authModalTpl"' in s:
        return s, False
    m = MODAL.search(s)
    if not m or s.count(ANCHOR) != 1 or s.find(ANCHOR) < m.end():
        return s, False
    block = m.group(0)
    if len(re.findall(r"<div\b", block)) != block.count("</div>"):
        raise ValueError("modal block is not balanced")
    s = s[:m.start()] + TPL_OPEN + block + TPL_CLOSE + s[m.end():]
    return s.replace(ANCHOR, MOUNT + ANCHOR, 1), True


def migrate_catalog(s: str) -> tuple[str, int]:
    """Add a description after each catalog Dataset's name, where missing."""
    sys.path.insert(0, ROOT)
    sys.path.insert(0, os.path.join(ROOT, "tools"))
    import json
    import catalog_text
    import generate_indicator_pages as g
    code_of = {v[1]: v[0] for v in g.COUNTRIES.values()}
    n = 0

    def add(m):
        nonlocal n
        name, slug, body = m.group(2), m.group(3), m.group(0)
        if '"description"' in body:
            return body
        try:
            keys = json.load(open(os.path.join(ROOT, f"data-{code_of[slug]}.json"), encoding="utf-8"))["series"]
        except (KeyError, OSError, ValueError):
            raise SystemExit(f"migrate_v223: no data file for catalog entry {slug!r}")
        n += 1
        desc = catalog_text.dataset_description(name, keys)
        return body.replace(m.group(1), m.group(1) + f'   "description": {json.dumps(desc)},\n', 1)

    out = re.sub(r'\{\n   "@type": "Dataset",\n(   "name": "(.+?) economic data",\n)   "url": "https://theeconomicatlas\.com/([a-z-]+)",.*?\n  \}',
                 add, s, flags=re.S)
    return out, n


AUTHOR_NAME = "Ciaran Belcher"
AUTHOR_LINE = ('<p class="foot-author" style="margin:14px 0 0;font-size:13px;color:var(--ink2)">'
               'Built by Ciaran Belcher, economist.{btn}</p>\n')
PERSON = {"@type": "Person", "@id": "https://theeconomicatlas.com/about#author", "name": AUTHOR_NAME,
          "jobTitle": "Economist", "url": "https://theeconomicatlas.com/about#author",
          "alumniOf": {"@type": "CollegeOrUniversity", "name": "University of Southampton"}}
ABOUT_SECTION = (
    '<section class="panel ind-panel doc-sec" id="author">\n<h2>Who builds it</h2>\n'
    '<p>The Economic Atlas is built and maintained by Ciaran Belcher, an economist. '
    'He holds a first-class BSc in Economics and Finance from the University of Southampton.</p>\n</section>\n')


def author_footer(s: str, rel: str) -> tuple[str, bool]:
    """Add the author line at the end of the page's last footer."""
    if 'class="foot-author"' in s or rel in ("404.html",) or rel.startswith("embed"):
        return s, False
    i = s.rfind("<footer")
    j = s.find("</footer>", i)
    if i < 0 or j < 0:
        return s, False
    foot = s[i:j]
    cls = "rk-btn" if 'class="rk-btn' in foot else "ea-btn"
    pre = "../" if "/" in rel else ""
    btn = "" if rel == "about.html" else f' <a class="{cls} sm" href="{pre}about#author">About the author</a>'
    line = AUTHOR_LINE.format(btn=btn)
    k = j
    while k > i and s[k - 1] == " ":
        k -= 1
    return s[:k] + (" " if s[k - 1] == "\n" else "\n ") + line + s[k:], True


def author_schema(rel: str, s: str) -> tuple[str, bool]:
    import json
    if rel == "about.html" and 'id="author"' not in s:
        a = s.index('<section class="panel ind-panel doc-sec" id="where-the-data-comes-from">')
        s = s[:a] + ABOUT_SECTION + s[a:]
        b = s.index('<script type="application/ld+json">')
        s = s[:b] + '<script type="application/ld+json">\n' + json.dumps(dict({"@context": "https://schema.org"}, **PERSON), indent=1) + "\n</script>\n" + s[b:]
        return s, True
    if rel == "index.html" and '"founder"' not in s:
        old = '"logo": "https://theeconomicatlas.com/og-image.png"\n    },'
        if s.count(old) != 1:
            raise SystemExit("migrate_v223: index.html Organization node not found")
        founder = ',\n      "founder": {"@id": "https://theeconomicatlas.com/about#author", "@type": "Person", "name": "Ciaran Belcher"}'
        return s.replace(old, old[:-len("\n    },")] + founder + "\n    },", 1), True
    return s, False


def files() -> list:
    out = []
    for pat in ("*.html", "*/*.html", "*/*/*.html"):
        out += [f for f in glob.glob(os.path.join(ROOT, pat)) if "node_modules" not in f]
    return sorted(set(out))


def main() -> int:
    changed = 0
    authored = 0
    for f in files() + [os.path.join(ROOT, "generate_indicator_pages.py")]:
        rel = os.path.relpath(f, ROOT).replace(os.sep, "/")
        s = open(f, encoding="utf-8").read()
        new, did = migrate_text(s)
        changed += did
        if rel == "generate_indicator_pages.py":
            if 'class="foot-author"' not in new:
                a = new.index('FOOTER_HTML = """<footer>')
                b = new.index('</footer>', a)
                new = new[:b] + " " + AUTHOR_LINE.format(btn=' <a class="rk-btn sm" href="../about#author">About the author</a>') + new[b:]
                authored += 1
        else:
            new, a1 = author_footer(new, rel)
            new, a2 = author_schema(rel, new)
            authored += a1 or a2
        if new != s:
            open(f, "w", encoding="utf-8").write(new)
    idx = os.path.join(ROOT, "index.html")
    s = open(idx, encoding="utf-8").read()
    new, n = migrate_catalog(s)
    if n:
        open(idx, "w", encoding="utf-8").write(new)
    if changed or n or authored:
        print(f"migrate_v223: modal moved to a template in {changed} file(s); {n} catalog description(s) added; "
              f"author line or schema added in {authored} file(s)")
    else:
        print("migrate_v223: nothing to do")
    return 0


if __name__ == "__main__":
    sys.exit(main())
