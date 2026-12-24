/* v2.1.2: every y-axis label differs from the next and says its own value.
   NODE_PATH=<dir with jsdom, d3, topojson, world-atlas> node tools/test_axis_labels.js */
const fs = require("fs"), path = require("path"), vm = require("vm");
const ROOT = path.resolve(__dirname, ".."), read = f => fs.readFileSync(path.join(ROOT, f), "utf8");
let n = 0, fails = 0;
const ok = (c, m) => { n++; if(!c){ fails++; console.log("FAIL " + m); } };
const eq = (a, b, m) => ok(JSON.stringify(a) === JSON.stringify(b), m + "\n  got  " + JSON.stringify(a) + "\n  want " + JSON.stringify(b));
const fnOf = f => /function EA_axisTick\(fmt, v, i, ticks\)\{[\s\S]*?\n\s*return out\[i\];\n\s*\}/.exec(read(f))[0].replace(/^\s+/gm, "");
ok(fnOf("percapita.js") === fnOf("indicator-kit.js"), "EA_axisTick is the same in percapita.js and indicator-kit.js");
const tick = vm.runInNewContext("(" + fnOf("percapita.js") + ")");
const run = (fmt, vals) => { const t = vals.map(value => ({value})); return vals.map((v, i) => tick(fmt, v, i, t)); };
const steps = (s, k) => Array.from({length: k}, (_, i) => +(i * s).toPrecision(12));

// money in $bn, whole units: the country pages' trade axis
const bn = v => (v < 0 ? "\u2212" : "") + (Math.abs(v) >= 1000 ? "$" + (Math.abs(v) / 1000).toFixed(0) + "tn" : "$" + Math.abs(v).toFixed(0) + "bn");
eq(run(bn, steps(1, 4)), ["$0bn", "$1bn", "$2bn", "$3bn"], "whole steps stay whole");
eq(run(bn, steps(2.5, 4)), ["$0bn", "$2.5bn", "$5.0bn", "$7.5bn"], "a step of 2.5 is not rounded to 3, 5, 8");
eq(run(bn, [-5, -2.5, 0]), ["\u2212$5.0bn", "\u2212$2.5bn", "$0bn"], "the same below zero");
eq(run(v => v.toFixed(1) + "%", steps(0.25, 4)), ["0.0%", "0.25%", "0.50%", "0.75%"], "a step of 0.25 with one decimal");
eq(run(v => (v / 7).toFixed(1), [7, 14, 21]), ["1.0", "2.0", "3.0"], "a formatter that converts the value is left alone");

// Customise & export on every page
const pages = fs.readdirSync(ROOT).filter(f => f.endsWith(".html"));
const seen = new Map();
for(const f of pages){
  const t = read(f), m = /function (czm?)TrimAxisZeros\(str\)\{[\s\S]*?\n\s*\}/.exec(t);
  if(!m) continue;
  const a = new RegExp("\\n( *)function " + m[1] + "AxisTickLabel\\([\\s\\S]*?\\n\\1\\}").exec(t);
  ok(a && /EA_axisTick\(one, /.test(a[0]), f + ": the export's axis labels go through EA_axisTick");
  if(a) seen.set((m[0] + "\n" + a[0]).replace(/^\s+/gm, "") + "|" + m[1], f);
}
for(const [src, f] of seen){
  const cut = src.lastIndexOf("|"), code = src.slice(0, cut), cz = src.slice(cut + 1);
  const lab = vm.runInNewContext(code + "\n;" + cz + "AxisTickLabel", {window: {EA_axisTick: tick}, EA_axisTick: tick});
  const all = (fmt, vals) => vals.map(v => lab(v, vals, fmt));
  const m1 = v => { const a = v * 1e6; return a >= 1e12 ? "$" + (a / 1e12).toFixed(1) + "tn" : a >= 1e9 ? "$" + (a / 1e9).toFixed(1) + "bn" : "$" + Math.round(a).toLocaleString("en-GB"); };
  eq(all(m1, steps(500000, 4)), ["$0tn", "$500bn", "$1tn", "$1.5tn"], f + ": export, trillions");
  eq(all(m1, steps(0.0125, 4)).slice(1), ["$12,500", "$25,000", "$37,500"], f + ": export, dollars per person");
}

// Compare, on screen: UK, Romania, Dominican Republic and Luxembourg, as reported on 24 Dec 2026
require("./compare_harness.js")({desktop: true, noMobile: true, transform: h => h.replace("var cardChartType = {};", "window.__xE = function(js){ return eval(js); };\nvar cardChartType = {};")}).then(({win}) => {
  const x = win.__xE;
  x('selected = ["UK", "Romania", "Dominican Republic", "Luxembourg"]');
  const axis = (build, vals) => { const cb = x(build + '(document.createElement("canvas"), "gdp_level").chart.options.scales.y.ticks.callback'); const t = vals.map(value => ({value})); return vals.map((v, i) => cb(v, i, t)); };
  const want = ["$0", "$500bn", "$1tn", "$1.5tn", "$2tn", "$2.5tn", "$3tn", "$3.5tn", "$4tn", "$4.5tn"];
  eq(axis("buildBarChart", steps(500000, 10)), want, "Compare, bars");
  eq(axis("buildLineChart", steps(500000, 10)), want, "Compare, lines");
  ok(/EA_axisTick\(fmtY, v, i, t\)/.test(read("dashboard.html")), "My Dashboard's y-axis goes through EA_axisTick");
  console.log(`test_axis_labels: ${n} checks, ${fails} failures`);
  process.exit(fails ? 1 : 0);
}).catch(e => { console.log("FAIL " + e.stack); process.exit(1); });
