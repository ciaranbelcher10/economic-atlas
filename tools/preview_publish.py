#!/usr/bin/env python3
"""v2.0.29: keep preview economies off the public site entirely.

A preview economy's page and data files are never committed to the (public)
repo and never served by GitHub Pages, so /<slug> returns the site's 404 page
with HTTP status 404. They live in the private Supabase Storage bucket
"preview", which only admins can read (storage RLS: profiles.is_admin). The
404 page asks the bucket for /<slug> when someone is signed in; for an admin
it gets the page and shows it, for everyone else nothing changes.

    python3 tools/preview_publish.py restore          # before the fetchers: last run's data files
    python3 tools/preview_publish.py publish          # after the fetchers: build pages, upload pages + data
    python3 tools/preview_publish.py partners         # after the partner fetchers: upload partner files
    python3 tools/preview_publish.py pull <code>      # before promote_country.py: page + data files

Needs SUPABASE_SERVICE_ROLE_KEY (the repo secret). Files in the bucket:
<slug>.html, data-<code>.json, data-<code>-trade-partners.json.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import preview  # noqa: E402

URL = os.environ.get("SUPABASE_URL", "https://skluvrxnuibkordzgtmu.supabase.co")
BUCKET = "preview"
TYPES = {".html": "text/html; charset=utf-8", ".json": "application/json"}


def economies() -> list:
    """(name, code, slug) for every economy in preview."""
    import generate_indicator_pages as g
    out = []
    for name in sorted(preview.load()):
        iso2, slug = g.COUNTRIES[name][0], g.COUNTRIES[name][1]
        out.append((name, iso2, slug))
    return out


def headers() -> dict:
    key = os.environ.get("SUPABASE_SERVICE_ROLE_KEY")
    if not key:
        sys.exit("preview_publish: SUPABASE_SERVICE_ROLE_KEY is not set")
    return {"Authorization": f"Bearer {key}", "apikey": key}


def upload(fname: str) -> bool:
    path = os.path.join(ROOT, fname)
    if not os.path.exists(path):
        return False
    with open(path, "rb") as f:
        body = f.read()
    r = requests.post(f"{URL}/storage/v1/object/{BUCKET}/{fname}", data=body, timeout=120,
                      headers=dict(headers(), **{"x-upsert": "true", "Content-Type": TYPES[os.path.splitext(fname)[1]],
                                                 "Cache-Control": "no-cache"}))
    print(f"  upload {fname}: {r.status_code}" + ("" if r.ok else f" {r.text[:200]}"))
    r.raise_for_status()
    return True


def download(fname: str) -> bool:
    r = requests.get(f"{URL}/storage/v1/object/{BUCKET}/{fname}", headers=headers(), timeout=120)
    if r.status_code in (400, 404):
        print(f"  download {fname}: not in the bucket")
        return False
    r.raise_for_status()
    with open(os.path.join(ROOT, fname), "wb") as f:
        f.write(r.content)
    print(f"  download {fname}: ok ({len(r.content)} bytes)")
    return True


def main() -> int:
    args = sys.argv[1:]
    if not args or args[0] not in ("restore", "publish", "partners", "pull"):
        print(__doc__)
        return 2
    cmd, fails = args[0], 0
    if cmd == "pull":
        code = args[1]
        hit = [e for e in economies() if e[1] == code]
        if not hit:
            sys.exit(f"preview_publish: {code} is not in preview")
        _, code, slug = hit[0]
        for f in (f"{slug}.html", f"data-{code}.json", f"data-{code}-trade-partners.json"):
            download(f)
        return 0
    for name, code, slug in economies():
        print(f"{name}:")
        try:
            if cmd == "restore":
                download(f"data-{code}.json")
            elif cmd == "partners":
                if not upload(f"data-{code}-trade-partners.json"):
                    print("  no partner file this run")
            else:
                if not os.path.exists(os.path.join(ROOT, f"data-{code}.json")):
                    print("  no data file: nothing to publish")
                    fails += 1
                    continue
                spec = os.path.join(ROOT, "tools", "country_specs", f"{code}.json")
                r = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "build_country_page.py"), spec,
                                    "--preview", "--force"], capture_output=True, text=True)
                print("  " + (r.stdout.strip().splitlines() or [""])[-1] + r.stderr.strip()[-300:])
                if r.returncode:
                    fails += 1
                    continue
                upload(f"data-{code}.json")
                upload(f"{slug}.html")
        except Exception as exc:   # one economy failing never stops the others
            print(f"  FAIL {exc}")
            fails += 1
    print(f"\n{cmd}: done, {fails} failure(s)")
    return 0   # the workflow carries on; failures are in the log


if __name__ == "__main__":
    sys.exit(main())
