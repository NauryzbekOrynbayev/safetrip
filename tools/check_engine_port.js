// node tools/check_engine_port.js cases.json engine.json — see check_engine_port.py
const fs = require("fs");
const path = require("path");
const E = require(path.join(__dirname, "..", "web", "assess_local.js"));
const cases = JSON.parse(fs.readFileSync(process.argv[2], "utf8"));
const G = new E.Graph(JSON.parse(fs.readFileSync(process.argv[3], "utf8")));
const SKIP = new Set(["summary_ru", "summary_kk", "summary_en", "engine"]);
function diff(a, b, at, out) {
  if (out.length > 5) return;
  if (typeof a === "number" && typeof b === "number") { if (Math.abs(a - b) > 1e-9) out.push(`${at}: py=${a} js=${b}`); return; }
  if (a === null || b === null || typeof a !== "object" || typeof b !== "object") { if (a !== b) out.push(`${at}: py=${JSON.stringify(a)} js=${JSON.stringify(b)}`); return; }
  if (Array.isArray(a) !== Array.isArray(b)) { out.push(`${at}: type`); return; }
  const keys = new Set([...Object.keys(a), ...Object.keys(b)]);
  for (const k of keys) { if (SKIP.has(k)) continue; if (!(k in a) || !(k in b)) { out.push(`${at}.${k}: only in ${k in a ? "py" : "js"}`); continue; } diff(a[k], b[k], `${at}.${k}`, out); }
}
let bad = 0, levels = {};
for (const c of cases) {
  const js = E.assess(JSON.parse(JSON.stringify(c.trip)), G, null);
  // mitigation texts come from different catalogues in the two runs; compare everything else
  const strip = (r) => Object.assign({}, r, { mitigations: (r.mitigations || []).map((m) => ({ code: m.code, factor: m.factor, segment: m.segment, day: m.day, param: m.param })) });
  const out = []; diff(strip(c.py), strip(js), c.trip.trip_id, out);
  levels[c.py.risk] = (levels[c.py.risk] || 0) + 1;
  if (out.length) { bad++; if (bad <= 8) console.log(out.join("\n") + "\n"); }
}
console.log(`${cases.length} trips, ${bad} mismatches; levels ${JSON.stringify(levels)}`);
process.exit(bad ? 1 : 0);
