/* indicator-kit.js
   Shared runtime for /indicators/ and /rankings/ pages.

   One formatter for every number these pages draw: headline figure, delta,
   chart axis, chart tooltip, ranking cells. It follows the rules the country
   pages already use (curFmt / scaleOf / currencySymbol / NATIVE_SYMBOL_OVERRIDE):
     - "%" units: 1dp, policy rates and bond yields 2dp; deltas in pp
     - "index" units: 1dp; deltas in points
     - currency units ("£m", "$bn", "ARSm", "₪m (2021 prices)"): value folded
       to its true magnitude, then shown as tn / bn / m / k with the right
       symbol. ISO-coded units (ARS, CLP, COP...) keep their code, and the
       five currencies that share the "$" glyph show A$, R$, C$, MX$ or R on
       GDP series unless the figure has been converted to US dollars.
   generate_indicator_pages.py carries a Python port (fmt_num) of this same
   function for the figures baked into the HTML; tools/test_indicator_fmt.js
   checks the two agree. */
(function(){
  "use strict";
  var MONTHS = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"];
  var MINUS = "\u2212";
  var RATE_KEYS = {boe_rate:1, fed_funds:1, ecb_rate:1, boj_rate:1, overnight_rate:1, policy_rate:1, bond_yield_10y:1};
  var NATIVE_DOLLAR = {Australia:"A$", Brazil:"R$", Canada:"C$", Mexico:"MX$", "South Africa":"R"};
  var NATIVE_KEYS = {gdp_level:1, gdp_real:1, trade_balance:1, exports:1, imports:1, gdp_per_capita:1};   // v1.9.124: as the Python NATIVE_KEYS
  var STALE_DAYS = {days:10, months:75, quarters:150, years:660};

  function cleanUnit(u){ return String(u || "").replace(/\s*\([^)]*\)\s*$/, "").trim(); }
  function unitKind(u){
    var c = cleanUnit(u);
    if(/ per person$/.test(c)) return "pp";   // v1.9.123: before the " per " FX test
    if(c.indexOf(" per ") > -1) return "fx";
    if(c.indexOf("%") > -1) return "pct";
    if(c === "index" || c === "") return "index";
    return "cur";
  }
  function scaleOf(u){
    var c = cleanUnit(u);
    if(/tn$/.test(c)) return 1e12;
    if(/bn$/.test(c)) return 1e9;
    if(/m$/.test(c)) return 1e6;
    if(/k$/.test(c)) return 1e3;
    return 1;
  }
  // ISO-coded units with a display glyph; must match generate_indicator_pages.ISO_GLYPH.
  var ISO_GLYPH = {AUD:"A$", BRL:"R$", CAD:"C$", MXN:"MX$", ZAR:"R", CNY: "CN\u00a5", THB: "\u0e3f", TRY: "\u20ba", IDR: "Rp", SGD: "S$",
                   ARS: "AR$", CLP: "CLP$", COP: "COL$", MYR:"RM", NZD:"NZ$", PHP:"\u20b1", TWD:"NT$", VND:"\u20ab", NGN:"\u20a6", EGP:"E\u00a3", PEN:"S/", HKD:"HK$", PKR:"Rs", RUB:"\u20bd", CRC:"\u20a1", UAH:"\u20b4", BDT:"\u09f3", KES:"KSh", AED:"AED", KZT:"\u20b8", DZD:"DA", QAR:"QR", KWD:"KD", ETB:"Br", DOP:"RD$", GHS:"GH\u20b5", GTQ:"Q", UZS:"so\u02bbm", OMR:"RO", AOA:"Kz", LKR:"Rs", RSD:"RSD", XOF:"CFA", TZS:"TSh", UYU:"$U", AZN:"\u20bc", UGX:"USh", JOD:"JD", TND:"DT", PYG:"\u20b2", BHD:"BD", NPR:"Rs", HNL:"L", GEL:"\u20be", BAM:"KM", ZMW:"ZK", ALL:"Lek", AMD:"\u058f", MNT:"\u20ae", JMD:"J$", MKD:"MKD"};
  function symbolOf(u, key, country, dollarised){
    var c = cleanUnit(u);
    if(/^Int\$/.test(c)) return "Int$";   // v2.0.19: international dollars (PPP)
    var m = c.match(/^[^a-zA-Z0-9]+/);
    var sym = m ? m[0] : "";
    if(!m){
      var code = c.match(/^([A-Z]{3})(tn|bn|m|k)?$/);
      sym = code ? (ISO_GLYPH[code[1]] || code[1]) : "";
    }
    if(sym === "$" && !dollarised && NATIVE_KEYS[key] && NATIVE_DOLLAR[country]) sym = NATIVE_DOLLAR[country];
    // v1.9.139: outside the US, a series still published in US dollars (Argentina, Indonesia trade) reads "US$"
    if(sym === "$" && !dollarised && country && country !== "US") sym = "US$";
    return sym;
  }
  function fxDp(a){ return a >= 1000 ? 0 : (a >= 100 ? 2 : 4); }
  function trim(s){ return s.replace(/(\.\d*[1-9])0+(?!\d)|\.0+(?!\d)/, function(m, keep){ return keep || ""; }); }

  /* mode: "value" (headline), "cell" (table column: fixed decimals, no trim), "tip" (tooltip), "axis" (tick), "delta" (signed change) */
  // v1.9.66: a value that rounds to zero is shown unsigned ("0.0%", not "−0.0%"), matching the generator
/* EA_axisTick (v1.9.128): y-axis labels that differ. Chart.js asks for one tick label at a time;
     when the page's formatter gives two ticks the same label (China's population, 1.40bn to 1.41bn,
     read "1.4bn" five times), this adds decimals to every label on that axis until they all differ.
     Works with any formatter of the form prefix + number + suffix ("$1.4bn", "−2.5%", "£43k").
     The same function sits in percapita.js and indicator-kit.js (test_v19128 checks they match). */
  function EA_axisTick(fmt, v, i, ticks){
    if(!ticks || ticks.length < 2 || typeof i !== "number") return fmt(v);
    if(ticks.__eaFmt === fmt && ticks.__eaLabels) return ticks.__eaLabels[i];
    var base = ticks.map(function(t){ return fmt(t.value); });
    function uniq(ls){ var seen = {}; for(var k = 0; k < ls.length; k++){ if(seen[ls[k]]) return false; seen[ls[k]] = 1; } return true; }
    function refine(label, val, extra, power){
      var m = /^(.*?)(\d[\d,]*(?:\.\d+)?)(.*)$/.exec(String(label));
      if(!m || !isFinite(val) || val === 0) return label;
      var num = Number(m[2].replace(/,/g, ""));
      var p = num ? Math.round(Math.log10(Math.abs(val) / num)) : power;
      var dp = ((m[2].split(".")[1] || "").length) + extra;
      var s = (Math.abs(val) / Math.pow(10, p)).toFixed(dp);
      s = s.replace(/^\d+/, function(n){ return n.replace(/\B(?=(\d{3})+(?!\d))/g, ","); });
      return m[1] + s + m[3];
    }
    // a label that rounds to "0" cannot show its own scale, so it borrows its neighbours' ("bn", "%")
    var power = 0;
    for(var q = 0; q < ticks.length; q++){
      var mm = /(\d[\d,]*(?:\.\d+)?)/.exec(String(base[q])), nn = mm && Number(mm[1].replace(/,/g, ""));
      if(nn && ticks[q].value){ power = Math.round(Math.log10(Math.abs(ticks[q].value) / nn)); break; }
    }
    // v2.1.2: each label must also say its own value: a step of 2.5 read "3", "5", "8"
    var step = Infinity;
    for(var s = 1; s < ticks.length; s++){ step = Math.min(step, Math.abs(ticks[s].value - ticks[s-1].value) || Infinity); }
    function rounded(ls){
      for(var k = 0; k < ls.length; k++){
        var m = /(\d[\d,]*(?:\.\d+)?)/.exec(String(ls[k])), val = Math.abs(ticks[k].value);
        if(!m || !val || !isFinite(val)) continue;
        var num = Number(m[1].replace(/,/g, "")), scale = Math.pow(10, num ? Math.round(Math.log10(val / num)) : power);
        var off = Math.abs(val / scale - num), half = 0.5 * Math.pow(10, -(m[1].split(".")[1] || "").length);
        if(off * scale > step * 0.02 && off <= half * 1.001) return true;
      }
      return false;
    }
    var out = base;
    for(var extra = 1; extra <= 6 && (!uniq(out) || rounded(out)); extra++){
      out = ticks.map(function(t, k){ return refine(base[k], t.value, extra, power); });
    }
    ticks.__eaFmt = fmt; ticks.__eaLabels = out;
    return out[i];
  }
  if(typeof window !== "undefined" && !window.EA_axisTick) window.EA_axisTick = EA_axisTick;
  function fmtNum(v, o){
    var out = fmtNumRaw(v, o);
    if((out.charAt(0) === MINUS || out.charAt(0) === "+") && !/[1-9]/.test(out)) out = out.slice(1);
    return out;
  }
  function fmtNumRaw(v, o){
    if(v == null || !isFinite(v)) return "n/a";
    o = o || {};
    var mode = o.mode || "value", kind = unitKind(o.unit);
    var neg = v < 0, sign = neg ? MINUS : (mode === "delta" && v > 0 ? "+" : "");
    var a = Math.abs(v), out;
    if(kind === "pct"){
      var dp = RATE_KEYS[o.key] ? 2 : 1;
      if(mode === "axis") return (neg ? MINUS : "") + trim(a.toFixed(2)) + "%";
      if(mode === "delta") return sign + a.toFixed(dp) + "pp";
      return (neg ? MINUS : "") + a.toFixed(dp) + "%";
    }
    if(kind === "index"){
      if(mode === "axis") return (neg ? MINUS : "") + trim(a.toFixed(1));
      if(mode === "delta") return sign + a.toFixed(1) + " pts";
      return (neg ? MINUS : "") + a.toFixed(1);
    }
    if(kind === "fx"){
      // Exchange rate as published: "C$1.4008 per US$1". Mirrors fmt_num().
      var parts = cleanUnit(o.unit).split(" per "), quote = parts[0], base = parts.slice(1).join(" per ");
      var fdp = mode === "delta" ? (a >= 1000 ? 0 : (a >= 1 ? 2 : 4)) : fxDp(a);
      if(a === 0) fdp = 0;   // "$0" on an axis, not "$0.0000"
      var num = a.toFixed(fdp).replace(/^\d+/, function(n){ return n.replace(/\B(?=(\d{3})+(?!\d))/g, ","); });
      if(mode === "axis") return quote + trim(num);
      if(mode === "delta") return sign + quote + num;
      if(mode === "cell") return quote + num;
      return quote + num + " per " + base;
    }
    if(kind === "pp"){   // v1.9.123 per person: whole units, "£43,815", never "£0m"
      var psym = symbolOf(cleanUnit(o.unit).replace(/ per person$/, "m"), o.key, o.country, o.dollarised);
      var pn = Math.round(a).toString().replace(/\B(?=(\d{3})+(?!\d))/g, ",");
      if(mode === "axis" && a >= 1e5) pn = trim((a/1e3).toFixed(0)) + "k";
      return sign + psym + pn;
    }
    var sym = symbolOf(o.unit, o.key, o.country, o.dollarised);
    var abs = a * scaleOf(o.unit);
    var d = mode === "cell" ? 2 : 1;   // v1.9.139: headline figures one decimal for tn/bn, as on every country-page tile
    if(abs >= 1e12) out = (abs/1e12).toFixed(d) + "tn";
    else if(abs >= 1e9) out = (abs/1e9).toFixed(d) + "bn";
    else if(abs >= 1e6) out = (abs/1e6).toFixed(abs >= 1e8 ? 0 : 1) + "m";
    else if(abs >= 1e3) out = (abs/1e3).toFixed(abs >= 1e5 ? 0 : 1) + "k";
    else out = abs.toFixed(0);
    out = (mode === "cell" || (mode === "value" && /(tn|bn)$/.test(out))) ? out : trim(out);   // tiles keep "2.0tn"
    // Economies measured in trillions of a small-unit currency (COP, IDR,
    // KRW, ARS) run past 1,000tn; group the digits so they stay readable.
    out = out.replace(/^\d+/, function(n){ return n.replace(/\B(?=(\d{3})+(?!\d))/g, ","); });
    // v1.9.139: a change of under a thousand people says so ("+496 people", not "+496" beside "2.9m")
    if(mode === "delta" && cleanUnit(o.unit) === "people" && abs < 1e3) return sign + sym + out + " people";
    return sign + sym + out;
  }
  function roundedDelta(d, unit, key){
    var k = unitKind(unit), dp = k === "pct" ? (RATE_KEYS[key] ? 2 : 1) : (k === "index" ? 1 : null);
    if(dp === null) return d;
    var f = Math.pow(10, dp);
    return Math.round(d * f) / f;
  }
  function fmtPeriod(p){
    p = String(p || "");
    var m = /^(\d{4})-Q([1-4])$/.exec(p);
    if(m) return "Q" + m[2] + " " + m[1];
    m = /^(\d{4})-(\d{2})$/.exec(p);
    if(m) return MONTHS[+m[2]-1] + " " + m[1];
    m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(p);   // v1.9.131: daily (bond yields)
    if(m) return (+m[3]) + " " + MONTHS[+m[2]-1] + " " + m[1];
    return p;
  }
  function periodEnd(p){
    var m = /^(\d{4})-Q([1-4])$/.exec(p);
    if(m) return new Date(Date.UTC(+m[1], (+m[2])*3, 0));
    m = /^(\d{4})-(\d{2})$/.exec(p);
    if(m) return new Date(Date.UTC(+m[1], +m[2], 0));
    m = /^(\d{4})$/.exec(p);
    if(m) return new Date(Date.UTC(+m[1], 12, 0));
    m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(p);
    if(m) return new Date(Date.UTC(+m[1], +m[2]-1, +m[3]));
    return null;
  }
  function isFresh(p, freq){
    var e = periodEnd(p);
    if(!e) return true;
    return (Date.now() - e.getTime()) / 86400000 <= (STALE_DAYS[freq] || 90);
  }
  /* Same trailing four-quarter sum the country pages use in annualGDP(). */
  function annualise(pts, freq, raw){
    if(raw || freq === "years") return pts;
    var out = [];
    for(var i = 3; i < pts.length; i++){
      var w = pts.slice(i-3, i+1);
      if(w.some(function(p){ return p[1] == null; })) continue;
      out.push([pts[i][0], w[0][1]+w[1][1]+w[2][1]+w[3][1]]);
    }
    return out;
  }
  function monthKey(p){
    var y = /^(\d{4})/.exec(p); if(!y) return null;
    var yr = +y[1], q = /^\d{4}-Q([1-4])$/.exec(p), m = /^\d{4}-(\d{2})$/.exec(p);
    if(q) return yr*12 + (+q[1]-1)*3;
    if(m) return yr*12 + (+m[1]-1);
    return yr*12;
  }
  /* Historical-rate matching, identical to the country pages' rateForPeriod(). */
  function rateForPeriod(p, hist){
    if(!hist || !hist.length) return null;
    var matches;
    if(/^\d{4}$/.test(p)) matches = hist.filter(function(h){ return h[0].indexOf(p + "-") === 0; });
    else if(/^\d{4}-Q[1-4]$/.test(p)){
      var y = p.slice(0,4), s = (+p.slice(6)-1)*3 + 1;
      var want = [s, s+1, s+2].map(function(n){ return y + "-" + String(n).padStart(2, "0"); });
      matches = hist.filter(function(h){ return want.indexOf(h[0]) > -1; });
    } else matches = hist.filter(function(h){ return h[0] === p; });
    if(matches.length) return matches.reduce(function(t, h){ return t + h[1]; }, 0) / matches.length;
    // v1.9.131 same-year: an annual history gives a quarter or month its own year's rate, not the nearest year by date
    var sy = hist.filter(function(h){ return h[0] === String(p).slice(0,4); }); if(sy.length) return sy[0][1];
    var k = monthKey(p), best = hist[0], bd = Infinity;
    hist.forEach(function(h){ var d = Math.abs(monthKey(h[0]) - k); if(d < bd){ bd = d; best = h; } });
    return best[1];
  }
  /* v1.9.131: a period has a market rate only from fx.floor and from the first month of fx.history.
     Earlier points get no dollar value (no more conversion at the earliest available rate). */
  function hasRate(p, fx){
    var k = monthKey(p); if(k === null) return true;
    if(fx.floor && k < monthKey(String(fx.floor))) return false;
    if(fx.history && fx.history.length && k + (/^\d{4}$/.test(p) ? 11 : /-Q/.test(p) ? 2 : 0) < monthKey(fx.history[0][0])) return false;
    return true;
  }
  function conv(v, r, fx){ return fx.direction === "multiply" ? v*r : v/r; }
  /* Nominal: each point at its own period's rate, points without a rate dropped. */
  function toUSD(pts, fx){
    return pts.filter(function(p){ return hasRate(p[0], fx); }).map(function(p){
      var r = fx.history ? rateForPeriod(p[0], fx.history) : fx.rate;
      return [p[0], conv(p[1], r, fx)];
    });
  }
  /* Real: ONE rate, so real growth stays as published (v1.7.55). v1.9.138: constant prices of the anchor year
     (the latest complete year) at that year's average rate, real x deflator, as the country pages. */
  function toUSDReal(pts, fx, anchor){
    if(!pts.length) return pts;
    var yr = anchor && anchor.year ? String(anchor.year) : String(pts[pts.length-1][0]).slice(0,4);
    var d = (anchor && anchor.deflator) || 1;
    var r = fx.history && fx.history.length ? rateForPeriod(yr, fx.history) : fx.rate;
    return pts.map(function(p){ return [p[0], conv(p[1] * d, r, fx)]; });
  }
  function usdUnit(u){
    var s = scaleOf(u);
    return s === 1e12 ? "$tn" : s === 1e9 ? "$bn" : s === 1e6 ? "$m" : s === 1e3 ? "$k" : "$";
  }
  function yearsBack(pts, yrs){
    if(yrs === "max") return pts;
    var end = periodEnd(pts[pts.length-1][0]);
    if(!end) return pts;
    var cut = new Date(end); cut.setUTCFullYear(cut.getUTCFullYear() - yrs);
    var f = pts.filter(function(p){ var e = periodEnd(p[0]); return e && e > cut; });
    return f.length >= 2 ? f : pts.slice(-2);
  }
  function cssVar(n, fb){
    var v = getComputedStyle(document.documentElement).getPropertyValue(n).trim();
    return v || fb;
  }

  window.EATLAS_FMT = {fmtNum: fmtNum, roundedDelta: roundedDelta, fmtPeriod: fmtPeriod, unitKind: unitKind, symbolOf: symbolOf, scaleOf: scaleOf,
    annualise: annualise, rateForPeriod: rateForPeriod, toUSD: toUSD, toUSDReal: toUSDReal, hasRate: hasRate, usdUnit: usdUnit, isFresh: isFresh};

  /* ------------------------------------------------------------------ */
  /* Indicator page                                                      */
  /* ------------------------------------------------------------------ */
  function initIndicator(cfg){
    var state = {rawNominal: cfg.rawPoints || null, nominal: cfg.points, real: cfg.realPoints || null, fx: cfg.fx || null,
                 real_on: false, dollar_on: false, pc_on: false, ppp_on: false, ppp: cfg.ppp || null, range: "max"};
    var chart = null;

    function current(){
      var pts = state.real_on && state.real ? state.real : state.nominal;
      var unit = state.real_on && state.real ? (cfg.realUnit || cfg.unit) : cfg.unit;
      var dollarised = false, pppNote = null;
      // v2.0.19 Convert to PPP (ppp.js, the same rule as every other surface): nominal GDP at each year's
      // factor; real GDP at its price base year's factor, so growth is unchanged. Never with Convert to USD$.
      if(state.ppp_on && state.ppp && window.EA_PPP){
        var isRealP = !!(state.real_on && state.real) || cfg.key === "gdp_real";
        var xy = pts.map(function(p){ return {x: p[0], y: p[1]}; });
        var pr = isRealP ? window.EA_PPP.convertReal(xy, unit, state.ppp, cfg.pppRealAnchor) : window.EA_PPP.convert(xy, unit, state.ppp);
        if(pr.ok && pr.pts.length){
          pts = pr.pts.map(function(p){ return [p.x, p.y]; });
          unit = cfg.key === "gdp_per_capita" ? "Int$" : pr.unit.replace(/\s*\(.*\)\s*$/, "");
          dollarised = true;
          pppNote = window.EA_PPP.note(pr, window.EA_PPP.latestYear(state.ppp)).replace(/ at current prices/g, "");
        } else {
          pppNote = "PPP is not available for " + (isRealP ? "real GDP here (no PPP conversion factor for its price base year)" : "this figure") + "; shown as published.";
        }
      }
      var pcUsdYear = !!(state.pc_on && cfg.population && window.EA_PC && cfg.annualise && cfg.key === "gdp_level" &&
                         !(state.real_on && state.real) && state.dollar_on && state.fx);
      if(state.dollar_on && state.fx && !pcUsdYear){
        var isReal = !!(state.real_on && state.real);
        if(isReal) pts = toUSDReal(pts, state.fx, cfg.realAnchor);
        // v1.9.131: GDP is a trailing four-quarter sum; convert each quarter at its own rate, then sum
        else if(cfg.annualise && state.rawNominal) pts = annualise(toUSD(state.rawNominal, state.fx), cfg.freq, cfg.gdpRaw);
        else pts = toUSD(pts, state.fx);
        unit = usdUnit(unit); dollarised = true;
      }
      var pcNote = null;
      if(pcUsdYear){
        // v1.9.124: GDP per person in US$ = the calendar-year local figure at that year's average rate,
        // the same number as the GDP per capita page, Compare, the Dashboard and the country page.
        var ry = window.EA_PC.divide(calendarYears(pts, cfg.gdpRaw).map(function(p){ return {x: p[0], y: p[1]}; }), unit, cfg.population);
        pts = toUSD(ry.pts.map(function(p){ return [p.x, Math.round(p.y)]; }), state.fx);   // whole local units first, as stored
        unit = "$ per person"; dollarised = true;
        pcNote = window.EA_PC.note(ry.droppedYears, window.EA_PC.latestYear(cfg.population), false);
        return {pts: pts, unit: unit, dollarised: dollarised, pcNote: pcNote};
      }
      if(state.pc_on && cfg.population && window.EA_PC){
        // GDP pages show annual figures: per capita uses complete calendar years only, the same
        // figure as the GDP per capita page and the country page tile (trailing four-quarter sum
        // at Q4, or the mean of four annual-rate quarters for US/Japan).
        if(cfg.annualise) pts = calendarYears(pts, cfg.gdpRaw);
        var r = window.EA_PC.divide(pts.map(function(p){ return {x: p[0], y: p[1]}; }), unit, cfg.population);
        pts = r.pts.map(function(p){ return [p.x, p.y]; });
        unit = r.unit;
        pcNote = window.EA_PC.note(r.droppedYears, window.EA_PC.latestYear(cfg.population), false);
      }
      return {pts: pts, unit: unit, dollarised: dollarised, pcNote: pcNote, pppNote: pppNote};
    }
    function calendarYears(pts, raw){
      var q = pts.filter(function(p){ return /^\d{4}-Q[1-4]$/.test(p[0]); });
      if(!q.length) return pts;   // already annual
      var by = {};
      q.forEach(function(p){ (by[p[0].slice(0,4)] = by[p[0].slice(0,4)] || {})[p[0].slice(6)] = p[1]; });
      return Object.keys(by).sort().filter(function(y){ return raw ? Object.keys(by[y]).length === 4 : by[y]["4"] != null; })
        .map(function(y){ var v = Object.keys(by[y]).map(function(k){ return by[y][k]; });
          return [y, raw ? v.reduce(function(a, b){ return a + b; }, 0) / v.length : by[y]["4"]]; });
    }
    function fo(unit, dollarised, mode){
      return {unit: unit, key: cfg.key, country: cfg.country, dollarised: dollarised, mode: mode};
    }
    function drawChart(pts, unit, dollarised){
      var canvas = document.getElementById("indChart");
      if(!canvas || typeof Chart === "undefined") return;
      var shown = yearsBack(pts, state.range);
      var INK = cssVar("--ink", "#171B1E"), INK2 = cssVar("--ink2", "#5A6167"), HAIR = cssVar("--hair", "#E4E6E1");
      var PANEL = cssVar("--panel", "#fff"), LINE = cssVar("--mako-3", "#37659E"), NAVY = cssVar("--navy", "#1E4566");
      var FONT = {family: "'Avenir Next','Avenir','Nunito Sans',system-ui,sans-serif", size: 11.5};
      var isBar = cfg.chart === "bar";
      if(chart){ chart.destroy(); chart = null; }
      var ctx = canvas.getContext("2d");
      var grad = ctx.createLinearGradient(0, 0, 0, canvas.clientHeight || 320);
      grad.addColorStop(0, "rgba(55,101,158,.20)");
      grad.addColorStop(1, "rgba(55,101,158,0)");
      var n = shown.length;
      var ds = isBar ? {
        data: shown.map(function(p){ return p[1]; }),
        backgroundColor: shown.map(function(p){ return p[1] < 0 ? "#8FB8D8" : LINE; }),
        borderRadius: 0, maxBarThickness: 14
      } : {
        data: shown.map(function(p){ return p[1]; }),
        borderColor: LINE, borderWidth: 2.2, tension: 0.2, fill: true, backgroundColor: grad,
        pointRadius: shown.map(function(_, i){ return i === n-1 ? 4 : 0; }),
        pointBackgroundColor: NAVY, pointBorderColor: PANEL, pointBorderWidth: 2, pointHitRadius: 8
      };
      chart = new Chart(canvas, {
        type: isBar ? "bar" : "line",
        data: {labels: shown.map(function(p){ return p[0]; }), datasets: [ds]},
        options: {
          responsive: true, maintainAspectRatio: false, animation: {duration: 350},
          interaction: {mode: "index", intersect: false},
          plugins: {
            legend: {display: false},
            tooltip: {backgroundColor: PANEL, titleColor: INK, bodyColor: INK, borderColor: HAIR, borderWidth: 1,
              padding: 10, displayColors: false,
              titleFont: {family: FONT.family, weight: "600"}, bodyFont: {family: FONT.family, size: 13, weight: "700"},
              callbacks: {
                title: function(items){ return fmtPeriod(items[0].label); },
                label: function(c){ return fmtNum(c.parsed.y, fo(unit, dollarised, "tip")); }
              }}
          },
          scales: {
            x: {grid: {display: false}, border: {color: HAIR},
                ticks: {color: INK2, font: FONT, maxTicksLimit: 7, maxRotation: 0, autoSkipPadding: 16,
                  callback: function(v){ var l = this.getLabelForValue(v); return shown.length > 30 ? String(l).slice(0,4) : fmtPeriod(l); }}},
            y: {grid: {color: function(c){ return c.tick && c.tick.value === 0 ? INK2 : HAIR; }}, border: {display: false},
                ticks: {color: INK2, font: FONT, maxTicksLimit: 6,
                  callback: function(v, i, t){ var f = function(x){ return fmtNum(x, fo(unit, dollarised, "axis")); };
                    return EA_axisTick(f, v, i, t); }}}
          }
        }
      });
    }
    function paint(){
      var c = current(), pts = c.pts;
      var pcn = document.getElementById("indPcNote");
      if(pcn){ pcn.hidden = !c.pcNote; pcn.textContent = c.pcNote || ""; }
      var pppn = document.getElementById("indPppNote");
      if(pppn){ pppn.hidden = !c.pppNote; pppn.textContent = c.pppNote || ""; }
      if(!pts || pts.length < 2) return;
      var last = pts[pts.length-1], prev = pts[pts.length-2];
      var fig = document.getElementById("indFigure");
      if(fig) fig.textContent = fmtNum(last[1], fo(c.unit, c.dollarised, "value"));
      var d = roundedDelta(last[1] - prev[1], c.unit, cfg.key);
      var dEl = document.getElementById("indDelta");
      if(dEl){
        var flat = Math.abs(d) < 1e-9;
        var dir = flat ? "flat" : ((d > 0) === cfg.upIsGood ? "good" : "bad");
        dEl.className = "ind-delta " + dir;
        dEl.innerHTML = '<span aria-hidden="true">' + (flat ? "\u25AC" : (d > 0 ? "\u25B2" : "\u25BC")) + '</span> '
          + (flat ? "No change" : (unitKind(c.unit) === "fx" && prev[1]
              ? (function(pc){ return (pc < 0 ? "\u2212" : "+") + Math.abs(pc).toFixed(2) + "%"; })((last[1] - prev[1]) / prev[1] * 100)
              : fmtNum(d, fo(c.unit, c.dollarised, "delta")))) + ' <span class="ind-delta-vs">vs ' + fmtPeriod(prev[0]) + '</span>';
      }
      var per = document.getElementById("indPeriod");
      if(per) per.textContent = fmtPeriod(last[0]);
      var rng = document.getElementById("indRange");
      var shown = yearsBack(pts, state.range);
      if(rng) rng.textContent = fmtPeriod(shown[0][0]) + " to " + fmtPeriod(shown[shown.length-1][0]);
      var led = document.getElementById("indLed");
      if(led){
        var fresh = isFresh(last[0], cfg.freq);
        led.className = "led " + (fresh ? "green" : "orange");
        var t = fresh ? "Latest release: " + fmtPeriod(last[0]) : "Awaiting next release. Last data: " + fmtPeriod(last[0]);
        led.title = t; led.setAttribute("aria-label", t);
      }
      drawChart(pts, c.unit, c.dollarised);
      wireActions(pts, c.unit, c.dollarised);
    }
    /* Download data + Customise & export: the country page's own buttons and
       gating (EATLAS_DOWNLOAD / EATLAS_CUSTOMIZE, reused verbatim). Rebuilt
       on every paint so a toggle (Dollarise, Make it real) hands the
       exporter the series actually on screen. */
    function wireActions(pts, unit, dollarised){
      var box = document.getElementById("indActions");
      if(!box) return;
      box.innerHTML = '<a class="lockedbtn dl-btn" href="../contact" data-tip="Create a free account to unlock this feature."><span class="lockicon">&#128274;</span> Download data</a>'
        + '<a class="lockedbtn cz-btn" href="../contact" data-tip="Create a free account to unlock this feature."><span class="lockicon">&#128274;</span> Customise &amp; export</a>';
      var title = cfg.title + (state.real_on && state.real ? " (real)" : "") + (state.ppp_on && state.ppp ? " (PPP)" : dollarised ? " (US$)" : "") + (state.pc_on && cfg.population ? " per person" : "");
      var fmtY = function(v){ return fmtNum(v, fo(unit, dollarised, "axis")); };
      var dl = box.querySelector(".dl-btn"), cz = box.querySelector(".cz-btn");
      if(window.EATLAS_DOWNLOAD) window.EATLAS_DOWNLOAD.wire(dl, pts, title);
      if(window.EATLAS_CUSTOMIZE) window.EATLAS_CUSTOMIZE.wire(cz, pts, title, cfg.srcNote || "", fmtY, "", title, cfg.chart, fmtPeriod, cfg.key);
    }

    document.querySelectorAll("[data-range]").forEach(function(b){
      b.addEventListener("click", function(){
        document.querySelectorAll("[data-range]").forEach(function(o){ o.classList.remove("active"); o.setAttribute("aria-pressed", "false"); });
        b.classList.add("active"); b.setAttribute("aria-pressed", "true");
        state.range = b.dataset.range === "max" ? "max" : +b.dataset.range;
        paint();
      });
    });
    // v1.9.66: on phones a long history opens on 10 years, so the bars are readable; Max is one tap away
    var b10 = document.querySelector('[data-range="10"]');
    if(b10 && window.matchMedia && window.matchMedia("(max-width: 700px)").matches) b10.click();
    [["indToggleReal", "real_on"], ["indToggleDollar", "dollar_on"], ["indTogglePpp", "ppp_on"], ["indTogglePc", "pc_on"]].forEach(function(t){
      var b = document.getElementById(t[0]);
      if(!b) return;
      b.addEventListener("click", function(){
        state[t[1]] = !state[t[1]];
        // v2.0.19: Convert to USD$ and Convert to PPP are never on together
        var other = t[1] === "dollar_on" ? ["ppp_on", "indTogglePpp"] : t[1] === "ppp_on" ? ["dollar_on", "indToggleDollar"] : null;
        if(other && state[t[1]] && state[other[0]]){
          state[other[0]] = false;
          var ob = document.getElementById(other[1]);
          if(ob){ ob.classList.remove("on"); ob.setAttribute("aria-pressed", "false"); }
        }
        b.classList.toggle("on", state[t[1]]);
        b.setAttribute("aria-pressed", state[t[1]] ? "true" : "false");
        paint();
      });
    });
    paint();

    /* Live refresh: the baked figures are a fallback; the data file is the truth. */
    fetch(cfg.dataUrl, {cache: "no-cache"}).then(function(r){ if(!r.ok) throw 0; return r.json(); }).then(function(d){
      // v1.9.131: a daily bond file carries its points at the top level
      var s = d && ((d.series && d.series[cfg.key]) || (d.key === cfg.key && d.points ? d : null));
      if(!s || !s.points) return;
      var pts = s.points.filter(function(p){ return p && p[1] != null; });
      state.rawNominal = pts.slice();
      if(d.series && d.series.ppp && d.series.ppp.points && state.ppp) state.ppp = d.series.ppp.points;   // v2.0.19
      if(cfg.annualise) pts = annualise(pts, s.freq, cfg.gdpRaw);
      if(pts.length < 2) return;
      state.nominal = pts;
      if(s.freq) cfg.freq = s.freq;
      if(cfg.realKey && d.series[cfg.realKey]){
        var rs = d.series[cfg.realKey];
        var rp = rs.points.filter(function(p){ return p && p[1] != null; });
        if(cfg.annualise) rp = annualise(rp, rs.freq, cfg.gdpRaw);
        if(rp.length >= 2) state.real = rp;
      }
      if(cfg.fx && d.fx_to_usd) state.fx = d.fx_to_usd;
      paint();
    }).catch(function(){
      var led = document.getElementById("indLed");
      if(led){ led.className = "led"; led.title = "Showing the last stored figure"; led.setAttribute("aria-label", led.title); }
    });
  }

  /* ------------------------------------------------------------------ */
  /* Ranking page: sortable table                                        */
  /* ------------------------------------------------------------------ */
  function initRanking(){
    var table = document.getElementById("rkTable");
    if(!table) return;
    var tbody = table.tBodies[0];
    var heads = table.querySelectorAll("th[data-sort]");
    function sortBy(th, dir){
      var col = th.dataset.sort, type = th.dataset.type || "num";
      var rows = Array.prototype.slice.call(tbody.rows);
      rows.sort(function(a, b){
        var av = a.dataset[col], bv = b.dataset[col];
        if(type === "text") return av.localeCompare(bv) * dir;
        var an = av === "" ? null : +av, bn = bv === "" ? null : +bv;
        if(an == null && bn == null) return 0;
        if(an == null) return 1;
        if(bn == null) return -1;
        return (an - bn) * dir;
      });
      rows.forEach(function(r){ tbody.appendChild(r); });
      heads.forEach(function(h){ h.classList.remove("sorted", "asc"); h.setAttribute("aria-sort", "none"); });
      th.classList.add("sorted"); if(dir > 0) th.classList.add("asc");
      th.setAttribute("aria-sort", dir > 0 ? "ascending" : "descending");
    }
    heads.forEach(function(th){
      th.tabIndex = 0;
      var go = function(){
        var dir = th.classList.contains("sorted") ? (th.classList.contains("asc") ? -1 : 1) : (th.dataset.type === "text" ? 1 : -1);
        sortBy(th, dir);
      };
      th.addEventListener("click", go);
      th.addEventListener("keydown", function(e){ if(e.key === "Enter" || e.key === " "){ e.preventDefault(); go(); } });
    });
  }

  window.EATLAS_IND = {initIndicator: initIndicator, initRanking: initRanking};
})();
