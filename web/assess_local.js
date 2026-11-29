/* In-browser port of safetrip/assess.py (+ graph.py, sun.py) for the static preview.
 * Same thresholds, same routing tie-break, same factor and mitigation records. Only a short level sentence is
 * produced for summaries. tools/check_engine_port.js compares it with the Python engine on many trips.
 * Data: engine.json from tools/export_engine.py; mitigation texts from the bootstrap. */
(function (root) {
  "use strict";
  const SPEED = { asphalt: 60, gravel: 40, dirt: 30, offroad: 15 };
  const SURF = { asphalt: "asphalt", paved: "asphalt", "асфальт": "asphalt", "асфальтовое": "asphalt", gravel: "gravel", grader: "gravel", graded: "gravel",
    "грейдер": "gravel", compacted: "gravel", dirt: "dirt", ground: "dirt", unpaved: "dirt", "грунт": "dirt", "грунтовка": "dirt", track: "dirt",
    offroad: "offroad", "off-road": "offroad", off_road: "offroad", "бездорожье": "offroad", none: "offroad" };
  const FUEL_GAP_SHARE = 0.8, NO_COVERAGE_KM = 100, NO_COVERAGE_MIN = 120, SOR_RAIN_MM = 5, HEAT_TEMP_C = 38, WATER_L = 5,
    LONG_DRIVE_MIN = 480, WIND_GUST_MS = 15, CLIFF_M = 30;
  const RED = new Set(["fuel_gap", "sor_wet", "vehicle_mismatch"]);
  const FOUR_WD = new Set(["4wd", "awd", "4x4", "4×4", "full", "полный", "полный привод"]);
  const CHECK_TYPES = new Set(["overnight", "night", "camp", "village", "settlement", "town", "city", "посёлок", "поселок", "ночёвка", "ночевка", "ауыл",
    "stay", "lodging", "guesthouse", "hotel"]);
  const TZ_MS = 5 * 3600e3;
  const LEVEL = {
    red: { ru: "Высокий риск (красный).", kk: "Қауіп жоғары (қызыл).", en: "High risk (red)." },
    yellow: { ru: "Средний риск (жёлтый).", kk: "Орташа қауіп (сары).", en: "Moderate risk (yellow)." },
    green: { ru: "Низкий риск (зелёный).", kk: "Қауіп төмен (жасыл).", en: "Low risk (green)." },
    insufficient_data: { ru: "Недостаточно данных для оценки.", kk: "Бағалау үшін деректер жеткіліксіз.", en: "Not enough data for an assessment." },
  };

  // ---------------------------------------------------------------- helpers (same rounding as Python)
  const r1 = (x) => +((x + 1e-12).toFixed(1));
  const rmin = (x) => Math.floor(x + 0.5 + 1e-9);
  const round9 = (x) => Math.round(x * 1e9) / 1e9;
  // Python round(x, 2): ties to even
  function pyRound(x, d) { const k = 10 ** d, m = x * k, f = Math.floor(m); const r = m - f === 0.5 ? (f % 2 === 0 ? f : f + 1) : Math.round(m); return r / k; }
  // Python 3.12+ sum() of floats: Neumaier compensated summation
  function pySum(xs) { let s = 0, c = 0; for (const x of xs) { const t = s + x; if (Math.abs(s) >= Math.abs(x)) c += (s - t) + x; else c += (x - t) + s; s = t; } return s + c; }
  function num(v) { if (v == null || v === "") return null; const x = typeof v === "number" ? v : Number(String(v).trim()); return Number.isFinite(x) ? x : null; }
  function first(d, ...keys) { if (d && typeof d === "object") for (const k of keys) if (k in d && d[k] != null) return d[k]; return undefined; }
  function parseDt(s) {
    s = String(s).trim().replace(" ", "T"); if (s.endsWith("Z")) s = s.slice(0, -1) + "+00:00";
    if (!/[+-]\d\d:?\d\d$/.test(s)) s += "+05:00";
    const ms = Date.parse(s); if (Number.isNaN(ms)) throw new Error("bad date " + s); return ms;
  }
  function fmtDt(ms) { const s = Math.floor(ms / 1000) * 1000; return new Date(s + TZ_MS).toISOString().slice(0, 19) + "+05:00"; }
  const asTrue = (v) => v === true || v === 1 || (typeof v === "string" && ["true", "yes", "1"].includes(v.toLowerCase()));
  const cmpStr = (a, b) => (a < b ? -1 : a > b ? 1 : 0);
  function cmpPath(a, b) { const n = Math.min(a.length, b.length); for (let i = 0; i < n; i++) { if (a[i] < b[i]) return -1; if (a[i] > b[i]) return 1; } return a.length - b.length; }

  // ---------------------------------------------------------------- graph
  function Graph(data) {
    this.nodes = {}; this.edges = {}; this.out = {};
    const F = data.flags;
    for (const [id, n] of Object.entries(data.nodes)) this.nodes[id] = { coordinates: n[0] == null ? null : [n[0], n[1]], type: n[2], place_id: n[3], sacred: !!n[4] };
    for (const [id, src, dst, len, surf, bits, zone, rzone, sorId, segment] of data.edges) {
      const flags = {}; F.forEach((k, i) => { flags[k] = bits[i] === "1"; });
      const surface = SURF[surf] || surf; if (surface === "offroad") flags.offroad = true;
      const e = { id, src, dst, length_km: len, surface, flags, props: { zone, restricted_zone: rzone, sor_id: sorId, segment },
        drive_min: (60 * len) / SPEED[surface], offroad: flags.offroad || surface === "offroad" };
      this.edges[id] = e; (this.out[src] = this.out[src] || []).push(e);
    }
    this.sacred = data.sacred || {};
  }
  // binary heap of [d, path, node] ordered like Python tuples
  function less(a, b) { if (a[0] !== b[0]) return a[0] < b[0]; const c = cmpPath(a[1], b[1]); if (c) return c < 0; return a[2] < b[2]; }
  function push(h, x) { h.push(x); let i = h.length - 1; while (i > 0) { const p = (i - 1) >> 1; if (!less(h[i], h[p])) break; [h[i], h[p]] = [h[p], h[i]]; i = p; } }
  function pop(h) { const top = h[0], last = h.pop(); if (h.length) { h[0] = last; let i = 0; for (;;) { const l = 2 * i + 1, r = l + 1; let m = i; if (l < h.length && less(h[l], h[m])) m = l; if (r < h.length && less(h[r], h[m])) m = r; if (m === i) break; [h[i], h[m]] = [h[m], h[i]]; i = m; } } return top; }
  Graph.prototype.shortestPath = function (src, dst, avoid) {
    if (!(src in this.nodes) && !(src in this.out)) throw new Error(`unknown node ${src}`);
    if (!(dst in this.nodes)) throw new Error(`unknown node ${dst}`);
    if (src === dst) return [];
    const best = new Map([[src, [0, []]]]); const heap = [[0, [], src]];
    while (heap.length) {
      const [d, path, u] = pop(heap); const cur = best.get(u);
      if (!cur || round9(d) !== round9(cur[0]) || cmpPath(path, cur[1]) !== 0) continue;
      if (u === dst) break;
      for (const e of this.out[u] || []) {
        if (avoid && avoid.has(e.id)) continue;
        const nd = d + e.length_km, np = path.concat(e.id), old = best.get(e.dst);
        if (!old || round9(nd) < round9(old[0]) || (round9(nd) === round9(old[0]) && cmpPath(np, old[1]) < 0)) { best.set(e.dst, [nd, np]); push(heap, [round9(nd), np, e.dst]); }
      }
    }
    if (!best.has(dst)) throw new Error(`no path ${src} -> ${dst}`);
    return best.get(dst)[1].map((i) => this.edges[i]);
  };

  // ---------------------------------------------------------------- sun (NOAA, zenith 90.833)
  function solarMin(y, mo, d, lat, lon, rising) {
    const jd0 = Date.UTC(y, mo - 1, d) / 86400000 + 2440587.5; let tMin = 720 - 4 * lon; const rad = Math.PI / 180;
    for (let k = 0; k < 3; k++) {
      const jd = jd0 + tMin / 1440, t = (jd - 2451545) / 36525;
      const l0 = (((280.46646 + t * (36000.76983 + t * 0.0003032)) % 360) + 360) % 360;
      const m = 357.52911 + t * (35999.05029 - 0.0001537 * t), e = 0.016708634 - t * (0.000042037 + 0.0000001267 * t), mr = m * rad;
      const c = Math.sin(mr) * (1.914602 - t * (0.004817 + 0.000014 * t)) + Math.sin(2 * mr) * (0.019993 - 0.000101 * t) + Math.sin(3 * mr) * 0.000289;
      const omega = 125.04 - 1934.136 * t, app = l0 + c - 0.00569 - 0.00478 * Math.sin(omega * rad);
      const eps0 = 23 + (26 + (21.448 - t * (46.815 + t * (0.00059 - t * 0.001813))) / 60) / 60, eps = eps0 + 0.00256 * Math.cos(omega * rad);
      const decl = Math.asin(Math.sin(eps * rad) * Math.sin(app * rad)) / rad, yy = Math.tan((eps / 2) * rad) ** 2, l0r = l0 * rad;
      const eqt = 4 * (yy * Math.sin(2 * l0r) - 2 * e * Math.sin(mr) + 4 * e * yy * Math.sin(mr) * Math.cos(2 * l0r) - 0.5 * yy * yy * Math.sin(4 * l0r) - 1.25 * e * e * Math.sin(2 * mr)) / rad;
      const latr = lat * rad, dr = decl * rad;
      const cosHa = Math.cos(90.833 * rad) / (Math.cos(latr) * Math.cos(dr)) - Math.tan(latr) * Math.tan(dr);
      if (cosHa < -1 || cosHa > 1) return null;
      const ha = Math.acos(cosHa) / rad, noon = 720 - 4 * lon - eqt; tMin = rising ? noon - 4 * ha : noon + 4 * ha;
    }
    return tMin;
  }
  function sunEvent(y, mo, d, lon, lat, rising) {
    const ms = Date.UTC(y, mo - 1, d) + solarMin(y, mo, d, lat, lon, rising) * 60e3;
    return Math.floor(ms / 1000) * 1000; // microseconds dropped like the Python version (whole seconds)
  }
  function localYmd(ms) { const x = new Date(ms + TZ_MS); return [x.getUTCFullYear(), x.getUTCMonth() + 1, x.getUTCDate()]; }
  function shiftYmd([y, m, d], k) { const x = new Date(Date.UTC(y, m - 1, d + k)); return [x.getUTCFullYear(), x.getUTCMonth() + 1, x.getUTCDate()]; }
  function nightWindow(at, lon, lat) {
    const d = localYmd(at); const srToday = sunEvent(...d, lon, lat, true);
    if (at < srToday) return [sunEvent(...shiftYmd(d, -1), lon, lat, false), srToday];
    return [sunEvent(...d, lon, lat, false), sunEvent(...shiftYmd(d, 1), lon, lat, true)];
  }

  // ---------------------------------------------------------------- weather
  const WALIAS = { temp_c: ["temp_c", "temperature_c", "t_max_c", "temp_max_c", "temp"], gust_m_s: ["gust_m_s", "gust_ms", "wind_gust_m_s", "gusts_m_s", "gust"],
    rain_72h_mm: ["rain_72h_mm", "precip_72h_mm", "rain_mm_72h", "precipitation_72h_mm", "rain_72h"] };
  function Weather(trip) {
    let w = trip.weather; this.base = {}; this.days = {}; let dayList;
    if (Array.isArray(w)) dayList = w;
    else { w = w || {}; for (const [k, v] of Object.entries(w)) if (v === null || typeof v !== "object") this.base[k] = v; dayList = first(w, "days", "by_day") || [];
      if (!Array.isArray(dayList)) dayList = Object.entries(dayList).map(([k, v]) => Object.assign({}, v, { day: +k })); }
    for (const dw of dayList) this.days[+(dw.day || 0)] = dw;
    for (const d of trip.days || []) if (d.weather && typeof d.weather === "object" && !Array.isArray(d.weather)) this.days[+(d.day || 0)] = Object.assign({}, this.days[+(d.day || 0)] || {}, d.weather);
  }
  Weather.prototype.get = function (v, day, edge, leg) {
    const keys = WALIAS[v]; const dw = this.days[day] || {}; let segs = first(dw, "segments", "edges") || {};
    if (Array.isArray(segs)) { const o = {}; for (const s of segs) o[String(s.id ?? s.edge ?? s.segment)] = s; segs = o; }
    const cands = []; if (edge) cands.push(edge.id, edge.props.sor_id || null, edge.props.zone || null, edge.props.segment || null); cands.push(leg);
    for (const c of cands) if (c != null && String(c) in segs) { const x = num(first(segs[String(c)], ...keys)); if (x != null) return x; }
    const x = num(first(dw, ...keys)); if (x != null) return x;
    return num(first(this.base, ...keys));
  };

  // ---------------------------------------------------------------- result
  function Result(tid) { this.trip_id = tid; this.factors = []; this.missing = []; this.segments = []; this.calc = {}; this.seen = new Set(); }
  Result.prototype.add = function (code, loc, day, evidence, extra) {
    const key = `${code}\u0000${loc}\u0000${day | 0}`; if (this.seen.has(key)) return; this.seen.add(key);
    this.factors.push(Object.assign({ code, segment: String(loc), day: day | 0, evidence }, extra || {}));
  };
  Result.prototype.need = function (f) { if (!this.missing.includes(f)) this.missing.push(f); };
  function ids(items, key) {
    const out = [];
    for (const it of items || []) {
      if (it && typeof it === "object") { if ([false, "false", "no"].includes(it.available ?? true)) continue; const v = first(it, key || "node", "id", "node", "place_id"); if (v != null) out.push(String(v)); }
      else out.push(String(it));
    }
    return out;
  }

  // ---------------------------------------------------------------- assess
  // safe alternative (optional function of brief 4.1): same points, around road pieces that raised a factor
  const EDGE_CODES = new Set(["sor_wet", "vehicle_mismatch", "single_vehicle_offroad", "wind_dust"]);
  const RISK_RANK = { green: 0, yellow: 1, red: 2 }, ALT_ROUNDS = 4, ALT_MAX_EXTRA = 1.5;
  function assess(trip, G, mitCatalog) {
    const out = assessCore(JSON.parse(JSON.stringify(trip)), G, mitCatalog);
    const alt = safeAlternative(trip, G, mitCatalog, out);
    if (alt) out.safe_alternative = alt;
    return out;
  }
  function safeAlternative(trip, G, cat, base) {
    if (base.status !== "ok" || !(base.risk in { red: 1, yellow: 1 })) return null;
    const avoid = new Set(); let cur = base, best = null;
    for (let k = 0; k < ALT_ROUNDS; k++) {
      const fresh = cur.factors.filter((f) => EDGE_CODES.has(f.code) && !avoid.has(f.segment)).map((f) => f.segment);
      if (!fresh.length) break;
      fresh.forEach((x) => avoid.add(x));
      cur = assessCore(JSON.parse(JSON.stringify(trip)), G, cat, avoid);
      if (cur.status !== "ok") break;
      if (RISK_RANK[cur.risk] < RISK_RANK[base.risk]) { if (cur.calc.route.distance_km <= ALT_MAX_EXTRA * base.calc.route.distance_km) best = cur; break; }
    }
    if (!best) return null;
    const b = base.calc.route, a = best.calc.route;
    const bc = new Set(base.factors.map((f) => f.code)), ac = new Set(best.factors.map((f) => f.code));
    return { risk: best.risk, distance_km: a.distance_km, drive_min: a.drive_min, extra_km: r1(a.distance_km - b.distance_km), extra_min: a.drive_min - b.drive_min,
      arrive_at: a.arrive_at, avoided_edges: [...avoid].sort(cmpStr), removed: [...bc].filter((c) => !ac.has(c)).sort(cmpStr), added: [...ac].filter((c) => !bc.has(c)).sort(cmpStr),
      segments: best.segments.map((sg) => ({ id: sg.id, day: sg.day, edges: sg.edges })) };
  }
  function assessCore(trip, G, mitCatalog, avoid) {
    const tid = String(trip.trip_id ?? ""); const res = new Result(tid);
    if (!tid) res.need("trip_id");
    const days = [...(trip.days || [])].sort((a, b) => (+a.day || 0) - (+b.day || 0));
    if (!days.length) { res.need("days"); return finish(trip, res, G, mitCatalog); }
    const vehicle = trip.vehicle || {}; const weather = new Weather(trip);
    const ptypes = {};
    for (const [k, v] of Object.entries(trip.point_types || {})) ptypes[String(k)] = String(v).toLowerCase();
    for (const p of trip.points || []) if (p && p.node && p.type) ptypes[String(p.node)] = String(p.type).toLowerCase();
    const windows = {};
    for (const src of [trip, ...days]) for (const w of src.night_windows || []) {
      try { (windows[String(w.node)] = windows[String(w.node)] || []).push([parseDt(w.sunset_at), parseDt(w.next_sunrise_at)]); } catch (e) { res.need("night_windows[].sunset_at/next_sunrise_at"); }
    }
    const fuelNodes = new Set(ids(first(trip, "fuel_stations", "available_fuel", "fuel_available", "refuel_nodes", "available_fuel_stations") || []));
    const visits = [], arrivals = [], dayDrive = {}, dayBounds = {};
    for (const d of days) {
      const dn = +(d.day || 0); const nodes = (d.nodes || []).map(String);
      if (!("start_at" in d)) { res.need(`days[${dn}].start_at`); continue; }
      if (nodes.length < 2) { res.need(`days[${dn}].nodes`); continue; }
      for (const p of d.points || []) if (p && p.node && p.type) ptypes[String(p.node)] = String(p.type).toLowerCase();
      for (const [k, v] of Object.entries(d.point_types || {})) ptypes[String(k)] = String(v).toLowerCase();
      let t = parseDt(d.start_at);
      const stops = [];
      for (const s of d.stops || []) if (s && typeof s === "object") { const m = num(first(s, "minutes", "duration_min", "dwell_min", "min", "duration")); if (s.node != null && m != null) stops.push([String(s.node), m]); }
      let drive = 0; dayBounds[dn] = [nodes[0], nodes[nodes.length - 1]];
      arrivals.push({ day: dn, node: nodes[0], at: t, required: true });
      for (const st of stops) if (st[0] === nodes[0] && st[1] != null) { t += st[1] * 60e3; st[1] = null; break; }
      for (let i = 0; i + 1 < nodes.length; i++) {
        const a = nodes[i], b = nodes[i + 1], leg = `${a}-${b}`; let path;
        try { path = G.shortestPath(a, b, avoid); } catch (exc) { res.need(`route ${a}->${b} (${exc.message})`); continue; }
        const depart = t;
        path.forEach((e, k) => {
          const tin = t; t += e.drive_min * 60e3; drive += e.drive_min;
          visits.push({ day: dn, edge: e, leg, tin, tout: t });
          arrivals.push({ day: dn, node: e.dst, at: t, required: k === path.length - 1 });
          for (const st of stops) if (st[1] != null && st[0] === e.dst) { t += st[1] * 60e3; st[1] = null; break; }
        });
        const dist = pySum(path.map((e) => e.length_km)), dmin = pySum(path.map((e) => e.drive_min));
        res.segments.push({ id: leg, day: dn, from: a, to: b, distance_km: r1(dist), drive_min: rmin(dmin), depart_at: fmtDt(depart),
          arrive_at: fmtDt(path.length ? arrivals[arrivals.length - 1].at : depart), edges: path.map((e) => e.id),
          surfaces: [...new Set(path.map((e) => e.surface))].sort(), flags: [...new Set(path.flatMap((e) => Object.keys(e.flags).filter((k) => e.flags[k])))].sort() });
      }
      dayDrive[dn] = drive;
    }
    const totalKm = pySum(visits.map((v) => v.edge.length_km)), totalMin = pySum(visits.map((v) => v.edge.drive_min));
    const dd = {}; for (const k of Object.keys(dayDrive)) dd[k] = { drive_min: rmin(dayDrive[k]) };
    res.calc.route = { distance_km: r1(totalKm), drive_min: rmin(totalMin), arrive_at: arrivals.length ? fmtDt(arrivals[arrivals.length - 1].at) : null, days: dd };
    checkFuel(res, visits, vehicle, fuelNodes); checkCoverage(res, visits); checkEdges(res, visits, trip, vehicle, weather);
    checkHeat(res, trip, visits, days, weather); checkLong(res, dayDrive); checkSunset(res, arrivals, windows, ptypes, days, dayBounds, G);
    checkCamps(res, trip, days); checkPermits(res, trip, visits); checkSacred(res, trip, arrivals, G);
    return finish(trip, res, G, mitCatalog);
  }

  function checkFuel(res, visits, vehicle, fuelNodes) {
    const full = num(first(vehicle, "full_range_km", "range_km", "full_tank_range_km")); let frac = num(first(vehicle, "fuel_fraction", "fuel_level", "fuel_share"));
    if (full == null) res.need("vehicle.full_range_km"); if (frac == null) res.need("vehicle.fuel_fraction");
    if (full == null || frac == null || !visits.length) return;
    if (frac > 1) frac /= 100;
    const s0 = visits[0].edge.src; const iv = [];
    let cur = fuelNodes.has(s0) ? { start: s0, range: full, km: 0, first: false, end_day: visits[0].day } : { start: s0, range: full * frac, km: 0, first: true, end_day: visits[0].day };
    visits.forEach((v, i) => {
      if (i > 0 && v.edge.src !== visits[i - 1].edge.dst && fuelNodes.has(v.edge.src)) { iv.push(Object.assign({}, cur, { end: v.edge.src })); cur = { start: v.edge.src, range: full, km: 0, first: false, end_day: v.day }; }
      cur.km += v.edge.length_km; cur.end_day = v.day;
      if (fuelNodes.has(v.edge.dst) && i !== visits.length - 1) { iv.push(Object.assign({}, cur, { end: v.edge.dst })); cur = { start: v.edge.dst, range: full, km: 0, first: false, end_day: v.day }; }
    });
    iv.push(Object.assign({}, cur, { end: visits[visits.length - 1].edge.dst }));
    res.calc.fuel = [];
    for (const it of iv) {
      if (it.km <= 0) continue;
      const thr = FUEL_GAP_SHARE * it.range, id = `${it.start}-${it.end}`;
      res.calc.fuel.push({ id, distance_km: r1(it.km), available_range_km: r1(it.range), threshold_km: r1(thr), day: it.end_day });
      if (it.km > thr + 1e-9) {
        const mit = [];
        if (it.first) { mit.push(["fuel_at_start", null]); if (it.km > FUEL_GAP_SHARE * full + 1e-9) mit.push(["carry_spare_fuel", Math.ceil(it.km - FUEL_GAP_SHARE * full)]); }
        else mit.push(["carry_spare_fuel", Math.ceil(it.km - thr)]);
        res.add("fuel_gap", id, it.end_day, { distance_km: r1(it.km), available_range_km: r1(it.range), threshold_km: r1(thr) }, { _mit: mit });
      }
    }
  }
  function checkCoverage(res, visits) {
    const runs = []; let cur = null;
    for (const v of visits) {
      if (v.edge.flags.no_coverage) { if (!cur) cur = { start: v.edge.src, km: 0, min: 0, edges: [] }; cur.km += v.edge.length_km; cur.min += v.edge.drive_min; cur.edges.push(v.edge.id); cur.end = v.edge.dst; cur.day = v.day; }
      else if (cur) { runs.push(cur); cur = null; }
    }
    if (cur) runs.push(cur);
    res.calc.no_coverage = runs.map((r) => ({ id: `${r.start}-${r.end}`, distance_km: r1(r.km), drive_min: rmin(r.min), day: r.day }));
    for (const r of runs) if (r.km > NO_COVERAGE_KM + 1e-9 || r.min > NO_COVERAGE_MIN + 1e-9)
      res.add("no_coverage_long", `${r.start}-${r.end}`, r.day, { distance_km: r1(r.km), drive_min: rmin(r.min), edges: r.edges }, { _mit: [["share_itinerary", null], ["satellite_messenger", null]] });
  }
  function checkEdges(res, visits, trip, vehicle, weather) {
    const drive = first(vehicle, "drive", "drivetrain", "drive_type"); const nveh = num(first(trip, "vehicles", "vehicle_count", "cars"));
    if (visits.some((v) => v.edge.flags.requires_4wd) && drive == null) res.need("vehicle.drive");
    if (nveh == null && visits.some((v) => v.edge.offroad && v.edge.flags.no_coverage)) res.need("vehicles");
    for (const v of visits) {
      const e = v.edge;
      if (e.flags.sor) { const rain = weather.get("rain_72h_mm", v.day, e, v.leg); if (rain == null) res.need(`weather.day${v.day}.rain_72h_mm`); else if (rain > SOR_RAIN_MM) res.add("sor_wet", e.id, v.day, { rain_72h_mm: rain, threshold_mm: SOR_RAIN_MM }, { _mit: [["avoid_sor_after_rain", null]] }); }
      if (e.flags.requires_4wd && drive != null && !FOUR_WD.has(String(drive).trim().toLowerCase())) res.add("vehicle_mismatch", e.id, v.day, { requires_4wd: true, vehicle_drive: drive }, { _mit: [["use_4wd", null]] });
      if (e.offroad && e.flags.no_coverage && nveh != null && nveh <= 1) res.add("single_vehicle_offroad", e.id, v.day, { vehicles: Math.trunc(nveh), offroad: true, no_coverage: true }, { _mit: [["second_vehicle", null]] });
      if (e.flags.open_terrain) { const g = weather.get("gust_m_s", v.day, e, v.leg); if (g == null) res.need(`weather.day${v.day}.gust_m_s`); else if (g > WIND_GUST_MS) res.add("wind_dust", e.id, v.day, { gust_m_s: g, threshold_m_s: WIND_GUST_MS }, { _mit: [["wait_out_wind", null]] }); }
    }
  }
  function checkHeat(res, trip, visits, days, weather) {
    const people = num(first(trip, "people", "persons", "group_size")), water = num(first(trip, "water_l", "water_liters", "water"));
    const n = num(first(trip, "trip_days", "duration_days", "n_days")); const ndays = n ? Math.trunc(n) : Math.max(days.length, 1);
    for (const d of days) {
      const dn = +(d.day || 0); const dv = visits.filter((v) => v.day === dn); const temps = []; let hot = null;
      for (const v of dv) { const t = weather.get("temp_c", dn, v.edge, v.leg); if (t != null) { temps.push(t); if (t > HEAT_TEMP_C && hot == null) hot = v.leg; } }
      if (!dv.length) { const t = weather.get("temp_c", dn); if (t != null) temps.push(t); }
      if (!temps.length) { res.need(`weather.day${dn}.temp_c`); continue; }
      const tmax = Math.max(...temps);
      if (tmax > HEAT_TEMP_C) {
        if (people == null || people <= 0) { res.need("people"); continue; }
        if (water == null) { res.need("water_l"); continue; }
        const pp = water / people / ndays;
        if (pp < WATER_L - 1e-12) res.add("heat_water", hot || "day", dn, { temp_c: tmax, water_l_per_person_day: pyRound(pp, 2), threshold_l: WATER_L }, { _mit: [["carry_water", Math.ceil(WATER_L * people * ndays)]] });
      }
    }
    if (people != null && water != null && people > 0) res.calc.water = { water_l: water, people, days: ndays, l_per_person_day: pyRound(water / people / ndays, 2) };
  }
  function checkLong(res, dayDrive) {
    for (const dn of Object.keys(dayDrive).map(Number).sort((a, b) => a - b)) { const m = dayDrive[dn]; if (m > LONG_DRIVE_MIN + 1e-9) res.add("long_drive", "day", dn, { drive_min: rmin(m), threshold_min: LONG_DRIVE_MIN }, { _mit: [["split_drive_day", rmin(m)]] }); }
  }
  function dayStart(days, dn) { for (const d of days) if (+(d.day || 0) === dn && d.start_at) return parseDt(d.start_at); return null; }
  function checkSunset(res, arrivals, windows, ptypes, days, dayBounds, G) {
    const dks = Object.keys(dayBounds).map(Number); const lastDay = dks.length ? Math.max(...dks) : null; const checks = [];
    for (const a of arrivals) {
      const typ = ptypes[a.node] || String((G.nodes[a.node] || {}).type || "").toLowerCase();
      const explicit = a.node in windows, typed = CHECK_TYPES.has(typ);
      const overnightEnd = a.required && (dayBounds[a.day] || [])[1] === a.node && a.day !== lastDay;
      if ((dayBounds[a.day] || [])[0] === a.node && a.at === dayStart(days, a.day)) continue;
      if (explicit || ((typed || overnightEnd) && a.required)) checks.push(a);
    }
    res.calc.sunset = [];
    for (const a of checks) {
      let method = "input", win; const wins = windows[a.node] || [];
      if (wins.length) { const cov = wins.filter((w) => w[0] <= a.at && a.at <= w[1]); win = cov.length ? cov[0] : wins.reduce((b, w) => (Math.abs(w[0] - a.at) < Math.abs(b[0] - a.at) ? w : b), wins[0]); }
      else { const c = (G.nodes[a.node] || {}).coordinates; if (!c) { res.need(`night_windows[${a.node}] or node coordinates`); continue; } win = nightWindow(a.at, c[0], c[1]); method = "astronomical_noaa"; }
      const [ss, sr] = win;
      res.calc.sunset.push({ node: a.node, day: a.day, arrive_at: fmtDt(a.at), sunset_at: fmtDt(ss), next_sunrise_at: fmtDt(sr), method, minutes_before_sunset: rmin((ss - a.at) / 60e3) });
      if (ss < a.at && a.at < sr) res.add("after_sunset", a.node, a.day, { arrive_at: fmtDt(a.at), sunset_at: fmtDt(ss), next_sunrise_at: fmtDt(sr), method }, { _mit: [["depart_earlier", Math.ceil((a.at - ss) / 60e3 - 1e-9)]] });
    }
  }
  function checkCamps(res, trip, days) {
    const all = [];
    for (const c of first(trip, "camps", "stays", "campsites") || []) all.push([c, +(c.day || 1)]);
    for (const d of days) for (const c of first(d, "camps", "stays", "campsites") || []) all.push([c, +(c.day || d.day || 1)]);
    for (const [c, dn] of all) {
      const cid = String(first(c, "id", "node", "name") ?? "camp"); const dist = num(first(c, "cliff_distance_m", "distance_to_cliff_m", "cliff_m"));
      if (dist == null) { res.need(`camps[${cid}].cliff_distance_m`); continue; } // the preview has no cliff layer distance
      (res.calc.camps = res.calc.camps || []).push({ id: cid, day: dn, cliff_distance_m: pyRound(dist, 1), method: "input" });
      if (dist < CLIFF_M - 1e-9) res.add("cliff_camp", cid, dn, { cliff_distance_m: pyRound(dist, 1), threshold_m: CLIFF_M, method: "input" }, { _mit: [["move_camp", CLIFF_M]] });
    }
  }
  function checkPermits(res, trip, visits) {
    const zones = first(trip, "permit_zones", "restricted_zones", "zones_with_permit") || []; const rn = {}, re = {};
    for (const v of visits) { (re[v.edge.id] = re[v.edge.id] || new Set()).add(v.day); (rn[v.edge.src] = rn[v.edge.src] || new Set()).add(v.day); (rn[v.edge.dst] = rn[v.edge.dst] || new Set()).add(v.day); }
    for (const z of zones) {
      let zid, zn, ze;
      if (z && typeof z === "object") { zid = String(first(z, "id", "zone", "name") ?? "zone"); zn = (z.nodes || []).map(String); ze = (z.edges || []).map(String); if (!zn.length && !ze.length) zn = ze = [zid]; }
      else { zid = String(z); zn = ze = [zid]; }
      const hit = []; for (const n of zn) for (const d of rn[n] || []) hit.push(d); for (const e of ze) for (const d of re[e] || []) hit.push(d);
      for (const v of visits) if (String(v.edge.props.zone || "") === zid) hit.push(v.day);
      for (const dn of [...new Set(hit)].sort((a, b) => a - b)) res.add("permit_required", zid, dn, { zone: zid }, { _mit: [["check_permit", null]] });
    }
    for (const v of visits) if (v.edge.flags.restricted) {
      const zid = String(v.edge.props.zone || v.edge.props.restricted_zone || v.edge.id);
      if (!res.factors.some((f) => f.code === "permit_required" && f.segment === zid && f.day === v.day)) res.add("permit_required", zid, v.day, { zone: zid, edge: v.edge.id }, { _mit: [["check_permit", null]] });
    }
  }
  function checkSacred(res, trip, arrivals, G) {
    const listed = new Map();
    for (const s of first(trip, "sacred_sites", "sacred_points", "sacred") || []) { if (s && typeof s === "object") listed.set(String(first(s, "node", "id")), s.place_id); else listed.set(String(s), null); }
    for (const [n, p] of Object.entries(G.nodes)) if (p.sacred && !listed.has(n)) listed.set(n, p.place_id);
    const seen = new Map(); for (const a of arrivals) if (!seen.has(a.node)) seen.set(a.node, a.day);
    for (const [n] of listed) {
      if (!seen.has(n)) continue;
      const rec = G.sacred[n]; const ev = { node: n }; const cites = [];
      if (rec) { ev.place_id = rec.place_id; if (rec.rules && Object.keys(rec.rules).length) { ev.rules = rec.rules; cites.push(`kb:place:${rec.place_id}#rules`); } }
      res.add("sacred_site_rules", n, seen.get(n), ev, { citations: cites, _mit: [["follow_site_rules", null]] });
    }
  }
  function riskLevel(codes) {
    if ([...codes].some((c) => RED.has(c)) || (codes.has("no_coverage_long") && codes.has("single_vehicle_offroad"))) return "red";
    if ([...codes].some((c) => c !== "sacred_site_rules")) return "yellow";
    return "green";
  }
  function finish(trip, res, G, catalog) {
    const codes = new Set(res.factors.map((f) => f.code)); let level = riskLevel(codes); let status = "ok";
    if (res.missing.length) { status = "insufficient_data"; if (level !== "red") level = "insufficient_data"; }
    const mitig = [], seen = new Set();
    for (const f of res.factors) {
      for (const [code, param] of f._mit || []) {
        const key = `${code}\u0000${f.segment}`; if (seen.has(key)) continue; seen.add(key);
        const row = (catalog || {})[code] || {}; const m = { code, factor: f.code, segment: f.segment, day: f.day }; if (param != null) m.param = param;
        for (const l of ["ru", "kk", "en"]) { const txt = row[l] ?? row["text_" + l] ?? ""; m["text_" + l] = param != null ? txt.split("{param}").join(String(param)) : txt; }
        mitig.push(m);
      }
      delete f._mit;
    }
    const out = { trip_id: res.trip_id, risk: level, status };
    if (res.missing.length) out.missing = res.missing;
    out.segments = res.segments; out.factors = res.factors; out.mitigations = mitig;
    for (const l of ["ru", "kk", "en"]) out["summary_" + l] = LEVEL[level][l];
    out.calc = res.calc; out.calc_ref = `calc:${res.trip_id}`;
    out.notes = { ru: "Запас хода — конкурсное приближение. Фактическая обстановка на маршруте может измениться.",
      kk: "Жүріс қоры — конкурстық жуықтау. Маршруттағы нақты жағдай өзгеруі мүмкін.", en: "Fuel range is a competition approximation. Actual conditions on the route may change." };
    out.engine = "browser";
    return out;
  }

  const api = { Graph, assess, nightWindow, fmtDt, parseDt };
  if (typeof module !== "undefined" && module.exports) module.exports = api; else root.SafeTripEngine = api;
})(typeof window !== "undefined" ? window : globalThis);
