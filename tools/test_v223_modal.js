// v2.0.23: the login modal is inert page text until the auth script mounts it.
// For every page with the modal: (1) the parsed page text has no modal text,
// (2) running the mount line puts #authModal at the end of <body> with all its
// elements reachable by id, exactly once, and (3) the mount is idempotent.
const fs = require("fs"), path = require("path"), { JSDOM } = require("jsdom");
const root = path.join(__dirname, "..");
const files = [];
for (const d of ["", "indicators", "rankings", "embed"]) {
  const dir = path.join(root, d);
  if (!fs.existsSync(dir)) continue;
  for (const f of fs.readdirSync(dir)) if (f.endsWith(".html")) files.push(path.join(d, f));
}
const IDS = ["authModal","authModalBackdrop","authModalClose","authForm","authEmail","authPassword","authSubmitBtn","authMsg",
  "authToggleRow","authLoginCta","authLoginShine","authModalTitle","authModalSub","authFormView","authSignedInView","authUserEmail",
  "authSignOutBtn","authSignOutMsg","authForgotBtn","authForgotView","authForgotForm","authForgotEmail","authForgotSubmitBtn",
  "authForgotMsg","authBackToLoginBtn","authResetView","authResetForm","authNewPassword","authResetSubmitBtn","authResetMsg",
  "authChangePasswordBtn","authToggleBtn","authTermsRow","authForgotRow","acctPlanBox"];
files.sort();
// Large pages: run in slices to keep memory flat. With no argument, re-run itself one slice at a time.
const SLICE = 120;
if (process.argv[2] === undefined) {
  const { execFileSync } = require("child_process");
  let P = 0, C = 0, F = 0;
  for (let i = 0; i < files.length; i += SLICE) {
    let out;
    try { out = execFileSync(process.execPath, [__filename, String(i)], { encoding: "utf8" }); }
    catch (e) { out = e.stdout || ""; }
    const m = out.match(/(\d+) pages, (\d+) checks, (\d+) failures/);
    out.split("\n").filter(l => l.startsWith("FAIL")).forEach(l => console.log(l));
    if (!m) { console.log("FAIL slice " + i + " did not finish"); F++; continue; }
    P += +m[1]; C += +m[2]; F += +m[3];
  }
  console.log(`test_v223_modal: ${P} pages, ${C} checks, ${F} failures`);
  process.exit(F ? 1 : 0);
}
files.splice(0, +process.argv[2]); files.splice(SLICE);
let pages = 0, checks = 0, fails = 0;
const fail = (f, m) => { fails++; if (fails < 20) console.log("FAIL", f, m); };
for (const f of files) {
  const html = fs.readFileSync(path.join(root, f), "utf8");
  if (!html.includes('id="authModalTpl"')) { if (html.includes('id="authModal"')) fail(f, "modal not in a template"); continue; }
  pages++;
  const m = html.match(/\(function\(\)\{ var t = document\.getElementById\("authModalTpl"\);.*?\}\)\(\);/);
  checks++; if (!m) { fail(f, "mount line missing"); continue; }
  const dom = new JSDOM(html, { runScripts: "outside-only" });   // page scripts not run: what a parser sees
  const doc = dom.window.document;
  const body = doc.body.cloneNode(true);
  body.querySelectorAll("script,style,noscript").forEach(n => n.remove());
  checks++; if (body.textContent.includes("Welcome back")) fail(f, "modal text is page text");
  checks++; if (doc.getElementById("authModal")) fail(f, "modal in DOM before mount");
  dom.window.eval(m[0]); dom.window.eval(m[0]);
  const modal = doc.getElementById("authModal");
  checks++; if (!modal || doc.body.lastElementChild !== modal) fail(f, "modal not mounted at end of body");
  checks++; if (doc.querySelectorAll("#authModal").length !== 1) fail(f, "mounted more than once");
  checks++; if (doc.getElementById("authModalTpl")) fail(f, "template left behind");
  checks++; if (!modal || !modal.hidden) fail(f, "modal not hidden after mount");
  for (const id of IDS) { checks++; if (!doc.getElementById(id)) fail(f, "missing #" + id); }
  dom.window.close();
}
console.log(`test_v223_modal: ${pages} pages, ${checks} checks, ${fails} failures`);
process.exit(fails ? 1 : 0);
