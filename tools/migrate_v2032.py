#!/usr/bin/env python3
"""v2.0.32: remove "AI design" tells, each replaced with a plainer, conventional choice
(plan: claude/v2.0.31-design-plan.md, approved 20 Dec 2026). Idempotent.

    python3 tools/migrate_v2032.py [--check]

- "Latest" strip on country pages: no pulsing dot, no green box, no chips; a plain line,
  "New figures: CPI inflation (20 Dec), GDP (20 Dec)", with plain text links.
- Homepage: the scrolling green ticker becomes a "Latest releases" table under the map
  (mobile.js); "JUMP TO" pills become a plain "Popular:" line of text links.
- Sign Up: a solid blue button, no animated ring or glow (also the log-in button).
- Cookie banner: "Cookies. We use cookies to understand how the site is used.",
  no emoji, same two buttons.
- Source lines: "World Bank PA.NUS.FCRF", not "World Bank · PA.NUS.FCRF"; toggle notes
  joined with semicolons.
- Callouts (Biggest partner, Compare's gap line, Calendar's next-up, Dashboard's glance,
  "Goods trade only"): plain text, no box or coloured left border.
- Text pages (About, Methodology, Data status, Methodology by economy): headings and
  paragraphs with thin rules, not white cards. Data tiles keep their cards.
- No entrance animations: cookie slide-up, map-legend fade, tile nudge.
Asset versions: style.css 64 -> 65, mobile.css 55 -> 56, mobile.js 53 -> 54.
"""
import glob
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CHECK = "--check" in sys.argv
changed = {}


def rd(p):
    return open(os.path.join(ROOT, p), encoding="utf-8").read()


def wr(p, old, new, why):
    if old != new:
        changed.setdefault(p, []).append(why)
        if not CHECK:
            open(os.path.join(ROOT, p), "w", encoding="utf-8").write(new)
    return new


def sub_once(text, a, b, path, why, required=True):
    if b in text and a not in text:
        return text                        # already migrated
    n = text.count(a)
    if n == 0:
        if required:
            sys.exit(f"migrate_v2032: {path}: expected text not found for '{why}': {a[:80]!r}")
        return text
    return text.replace(a, b)


COOKIE_OLD = re.compile(r'<p class="cookie-icon" aria-hidden="true">&#127850;</p>\s*<p class="cookie-text"><strong>A quick cookie question\.</strong><br>[^<]*</p>')
COOKIE_NEW_ROOT = '<p class="cookie-text"><strong>Cookies</strong><br>We use cookies to understand how the site is used.</p>'
COOKIE_NEW_SUB = '<p class="cookie-text"><strong>Cookies</strong><br>We use cookies to understand how the site is used.</p>'

PLAIN_CSS = """
/* ==========================================================================
   v2.0.32 plain design (tools/migrate_v2032.py). Each rule below replaces a
   decorative pattern with a conventional one; "html body" keeps these ahead
   of the pages' own inline styles.
   ========================================================================== */
/* Sign Up and log-in: solid buttons, no animated ring or glow */
html body .authbtn:not(.signed-in){background:var(--blue,#37659E); color:#fff; border-radius:8px;}
html body .authbtn:not(.signed-in)::before, html body .authbtn:not(.signed-in)::after{content:none; display:none; animation:none;}
html body .authbtn:not(.signed-in):hover{background:#2C5384; color:#fff;}
html body .auth-login-shine{background:var(--blue,#37659E); border-radius:8px;}
html body .auth-login-shine::before, html body .auth-login-shine::after{content:none; display:none; animation:none;}
html body .auth-login-shine:hover{background:#2C5384;}
/* New figures line on country pages: plain text and links */
html body .newdata{background:none; border:0; box-shadow:none; padding:0; margin:10px 0 14px; border-radius:0;
  backdrop-filter:none; -webkit-backdrop-filter:none; color:var(--ink2); font-size:14px;}
html body .newdata .pulse{display:none;}
html body .newdata #newdataText{gap:4px 6px;}
html body .newdata #newdataText > span:first-child{font-weight:700; color:var(--ink);}
html body .newdata-link{background:none; border:0; padding:0; border-radius:0; color:var(--blue,#37659E);
  font-weight:600; text-decoration:underline; text-underline-offset:2px; cursor:pointer;}
html body .newdata-link:hover, html body .newdata-link:focus-visible{background:none; color:var(--ink);}
html body .newdata-sep{color:var(--ink2); margin-left:-4px;}
html[data-theme="dark"] body .newdata{background:none; border:0;}
html[data-theme="dark"] body .newdata-link{color:#9CC3E8;}
/* Homepage: "Popular:" text links */
html body .home-pop{gap:4px 14px; margin:14px 0 4px;}
html body .home-pop-lab{text-transform:none; letter-spacing:0; font-size:14px; font-weight:600; color:var(--ink);}
html body .home-pop .ea-btn{background:none; border:0; box-shadow:none; padding:0; min-height:0; color:var(--blue,#37659E);
  font-weight:600; text-decoration:underline; text-underline-offset:2px;}
html body .home-pop .ea-btn:hover{color:var(--ink); background:none;}
/* Homepage: Latest releases table (mobile.js) */
#latestReleases{margin:28px 0 8px;}
#latestReleases h2{font-size:20px; margin:0 0 10px;}
#latestReleases table{width:100%; border-collapse:collapse; font-size:14px;}
#latestReleases th{text-align:left; font-weight:600; color:var(--ink2); border-bottom:1px solid var(--hair); padding:6px 10px 6px 0;}
#latestReleases td{border-bottom:1px solid var(--hair); padding:7px 10px 7px 0; vertical-align:top;}
#latestReleases td.num{font-variant-numeric:tabular-nums; white-space:nowrap;}
#latestReleases a{color:var(--blue,#37659E);}
html[data-theme="dark"] #latestReleases a{color:#9CC3E8;}
@media (max-width:760px){ #latestReleases .lr-period{display:none;} #latestReleases table{font-size:13px;} }
/* Callouts: plain text, no box or coloured border */
html body .tpm-partner-banner, html body #cmpGapBanner, html body #calNextUp, html body #dashGlance{
  background:none; border:0; border-radius:0; padding:0; margin:6px 0 12px;}
html body .tpm-partner-banner b, html body #cmpGapBanner b, html body #calNextUp b, html body #dashGlance b{color:var(--ink);}
html body .tpm-scopenote{background:none; border:0; padding:0; border-radius:0; color:var(--ink2);}
html[data-theme="dark"] body .tpm-scopenote{background:none;}
html body .tpm-scopenote strong{color:var(--ink);}
/* Text pages: document layout, not cards */
html body section.doc-sec{background:none; border:0; box-shadow:none; border-radius:0; padding:0 0 24px;
  margin:0 0 24px; border-bottom:1px solid var(--hair);}
html body section.doc-sec:last-of-type{border-bottom:0;}
html[data-theme="dark"] body section.doc-sec{background:none;}
/* No entrance animations */
html body #cookieBanner.show{animation:none;}
html body .cap-warn.flag{animation:none;}
"""

MOBILE_CSS_PLAIN = """
/* v2.0.32 plain design: no map-legend fade (tools/migrate_v2032.py) */
html body .mini-mapwrap.mm-expanded .zoomhint, html body .mini-mapwrap.mm-expanded .mini-legend,
html body .mapwrap.mm-collapsible.mm-expanded .zoomhint, html body .mapwrap.mm-collapsible.mm-expanded .legend{animation:none;}
"""

TICKER_OLD_START = "      var itemsHtml = combined.map(tickerFactHtml).join(\"\");"
TICKER_OLD_END = "      wrap.addEventListener(\"touchend\", function(){ track.style.animationPlayState = \"running\"; }, {passive:true});"
TICKER_NEW = """      // v2.0.32: a plain "Latest releases" table under the map, in place of the scrolling
      // green ticker with its pulsing dot (tools/migrate_v2032.py).
      var esc = function(s){ return String(s == null ? "" : s).replace(/[&<>"]/g, function(c){ return {"&":"&amp;","<":"&lt;",">":"&gt;","\\"":"&quot;"}[c]; }); };
      var rows = combined.slice(0, 10).map(function(f){
        return '<tr><td class="num">' + esc(tickerSeen(f.firstSeen)) + '</td>'
          + '<td><a href="' + esc(f.slug) + '">' + esc(f.country) + '</a></td>'
          + '<td>' + esc(f.metricShort) + '</td>'
          + '<td class="num">' + esc(f.valueStr) + '</td>'
          + '<td class="lr-period">' + esc(f.dateStr) + '</td></tr>';
      }).join("");
      var wrap = document.createElement("section");
      wrap.id = "latestReleases";
      wrap.setAttribute("aria-label", "Latest releases");
      wrap.innerHTML = '<h2>Latest releases</h2><table><thead><tr><th>Added</th><th>Economy</th><th>Indicator</th>'
        + '<th>Value</th><th class="lr-period">Period</th></tr></thead><tbody>' + rows + '</tbody></table>';
      var mapwrap = document.querySelector(".mapwrap");
      (mapwrap || marker).insertAdjacentElement("afterend", wrap);"""


def main():
    # ---- country pages (the 80 that carry the new-figures script)
    for p in sorted(glob.glob(os.path.join(ROOT, "*.html"))):
        rel = os.path.basename(p)
        t = rd(rel)
        if "function eaShortSrc" not in t:
            continue
        u = t
        u = sub_once(u, '<span class="pulse" aria-hidden="true"></span><span id="newdataText"></span>',
                     '<span id="newdataText"></span>', rel, "newdata pulse")
        u = sub_once(u, 'prefix.textContent="Latest:";', 'prefix.textContent="New figures:";', rel, "newdata prefix")
        u = sub_once(u, 'sep.className="newdata-sep"; sep.textContent="·";', 'sep.className="newdata-sep"; sep.textContent=",";', rel, "newdata sep")
        u = sub_once(u, "btn.textContent=`${COUNTRY_LABEL} ${NAMES[k]||_nameOf(k)} updated ${dt.getUTCDate()} ${MONTHS[dt.getUTCMonth()]}`;",
                     "btn.textContent=`${NAMES[k]||_nameOf(k)} (${dt.getUTCDate()} ${MONTHS[dt.getUTCMonth()]})`;", rel, "newdata label")
        u = sub_once(u, 'out += " · " + parts[1];', 'out += " " + parts[1];', rel, "short source join")
        u = sub_once(u, '"World Bank \\u00b7 Population, total (SP.POP.TOTL), mid-year estimates, annual"',
                     '"World Bank, Population, total (SP.POP.TOTL), mid-year estimates, annual"', rel, "population chart source", required=False)
        u = sub_once(u, 'source:"World Bank \\u00b7 SP.POP.TOTL"', 'source:"World Bank SP.POP.TOTL"', rel, "population tile source", required=False)
        u = sub_once(u, 'note.textContent = (note.textContent ? note.textContent + " · " : "") + parts.join(" · ");',
                     'note.textContent = (note.textContent ? note.textContent + "; " : "") + parts.join("; ");', rel, "note join 1", required=False)
        u = sub_once(u, 'note.textContent = notes.join(" · ");', 'note.textContent = notes.join("; ");', rel, "note join 2", required=False)
        wr(rel, t, u, "country page")
    # ---- cookie banner and asset versions on every root page
    for p in sorted(glob.glob(os.path.join(ROOT, "*.html"))):
        rel = os.path.basename(p)
        t = rd(rel)
        u = COOKIE_OLD.sub(COOKIE_NEW_ROOT, t)
        u = u.replace('href="style.css?v=64"', 'href="style.css?v=65"').replace('href="mobile.css?v=55"', 'href="mobile.css?v=56"') \
             .replace('src="mobile.js?v=53"', 'src="mobile.js?v=54"')
        wr(rel, t, u, "cookie/versions")
    # ---- homepage: "Popular:" label
    t = rd("index.html")
    wr("index.html", t, sub_once(t, '<span class="home-pop-lab">Jump to</span>', '<span class="home-pop-lab">Popular:</span>', "index.html", "popular label"), "popular label")
    # ---- generator (indicator pages, embeds): cookie banner and style version
    t = rd("generate_indicator_pages.py")
    u = COOKIE_OLD.sub(COOKIE_NEW_SUB, t).replace('href="../style.css?v=64"', 'href="../style.css?v=65"') \
         .replace('href="../mobile.css?v=55"', 'href="../mobile.css?v=56"').replace('src="../mobile.js?v=53"', 'src="../mobile.js?v=54"')
    wr("generate_indicator_pages.py", t, u, "generator cookie/versions")
    # ---- style.css: reserved-row placeholder text and the plain block
    t = rd("style.css")
    u = t.replace('#newdataText:empty::before{content:"Latest:";', '#newdataText:empty::before{content:"New figures:";')
    if "v2.0.32 plain design" not in u:
        u = u.rstrip("\n") + "\n" + PLAIN_CSS
    wr("style.css", t, u, "style.css")
    t = rd("mobile.css")
    u = t if "v2.0.32 plain design" in t else t.rstrip("\n") + "\n" + MOBILE_CSS_PLAIN
    wr("mobile.css", t, u, "mobile.css")
    # ---- mobile.js: ticker -> Latest releases table; partner line
    t = rd("mobile.js")
    u = t
    if "latestReleases" not in u:
        a, b = u.find(TICKER_OLD_START), u.find(TICKER_OLD_END)
        if a < 0 or b < 0:
            sys.exit("migrate_v2032: mobile.js ticker block not found")
        u = u[:a] + TICKER_NEW + u[b + len(TICKER_OLD_END):]
    u = sub_once(u, "banner.innerHTML = '<b>Biggest partner:</b> ' + name.textContent.trim() + ' ' + value.textContent.trim();",
                 "banner.innerHTML = '<b>Biggest partner:</b> ' + name.textContent.trim() + ', ' + value.textContent.trim();", "mobile.js", "partner line")
    wr("mobile.js", t, u, "mobile.js")
    for p, why in sorted(changed.items()):
        pass
    print(f"migrate_v2032{' --check' if CHECK else ''}: {len(changed)} file(s) {'would change' if CHECK else 'changed'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
