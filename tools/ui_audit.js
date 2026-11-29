// UI text audit: truncated text, clipped text, numbers split from units, hyphenated names split across lines,
// one-word last lines in headings, overlapping row parts, sideways page scroll. Every screen, three languages,
// three widths. usage: node tools/ui_audit.js http://localhost:8090/test.html [out.json]
const { chromium } = require("playwright");
const URL_ = process.argv[2] || "http://localhost:8090/test.html";
const OUT = process.argv[3] || "";

const CHECK = () => {
  const out = [];
  const UNIT = /(\d)[\s  ]+(км|ч|мин|л|м|мм|м\/с|°C|km|h|min|L|m|mm|m\/s|сағ|с|s|%|ppl)(?![\p{L}])/gu;
  const vis = (el) => { const r = el.getBoundingClientRect(); const cs = getComputedStyle(el); return r.width > 0 && r.height > 0 && cs.visibility !== "hidden" && cs.display !== "none" && +cs.opacity > 0.05; };
  const name = (el) => { let s = el.tagName.toLowerCase(); if (el.id) s += "#" + el.id; if (el.classList.length) s += "." + [...el.classList].slice(0, 2).join("."); const p = el.closest("section, .sheet, #panel, .tip"); return (p && p !== el ? (p.id || p.className.split(" ")[0]) + " › " : "") + s; };
  const txt = (el) => (el.innerText || el.textContent || "").replace(/\s+/g, " ").trim().slice(0, 90);
  const all = [...document.querySelectorAll("body *")].filter((el) => !el.closest("svg") && !["SCRIPT", "STYLE", "OPTION", "OPTGROUP"].includes(el.tagName) && vis(el));
  // 1. truncation / clipping
  for (const el of all) {
    const cs = getComputedStyle(el);
    if (!el.childNodes.length || ![...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim())) continue;
    if (el.scrollWidth > el.clientWidth + 1 && (cs.textOverflow === "ellipsis" || cs.overflowX === "hidden" || cs.overflow === "hidden")) out.push(["truncated", name(el), txt(el)]);
    if (cs.whiteSpace === "nowrap" && el.scrollWidth > el.clientWidth + 1 && cs.textOverflow !== "ellipsis" && cs.display !== "inline") out.push(["overflow", name(el), txt(el)]);
    if (el.scrollHeight > el.clientHeight + 2 && (cs.overflowY === "hidden" || cs.overflow === "hidden") && el.clientHeight > 0) out.push(["clipped-v", name(el), txt(el)]);
  }
  // 2. text sticking out of its card
  for (const el of all) {
    if (!el.matches(".row, .group, .hero, .msg, .call, .tip, .chip, .btn, .src, .seg button, .ctx, .sms, .prose, h1, h2, h3")) continue;
    const r = el.getBoundingClientRect();
    const box = el.closest(".group, .hero, .msg, .prose, .tip, #panel, .sheet");
    if (box && box !== el) { const b = box.getBoundingClientRect(); if (r.right > b.right + 1 || r.left < b.left - 1) out.push(["sticks-out", name(el), txt(el)]); }
  }
  // 3. line breaks: unit split, hyphen split, lonely last word in headings
  const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  let n;
  while ((n = walker.nextNode())) {
    const p = n.parentElement; if (!p || p.closest("svg, script, style, option, textarea, pre") || !vis(p)) continue;
    const s = n.textContent; if (s.trim().length < 3) continue;
    const top = (i) => { const r = document.createRange(); r.setStart(n, i); r.setEnd(n, i + 1); const rc = r.getClientRects()[0]; return rc ? Math.round(rc.top) : null; };
    let m; UNIT.lastIndex = 0;
    while ((m = UNIT.exec(s))) { const a = top(m.index), b = top(m.index + m[0].length - 1); if (a != null && b != null && b > a + 2) out.push(["unit-split", name(p), s.slice(Math.max(0, m.index - 12), m.index + m[0].length + 6)]); }
    for (let i = 1; i < s.length - 1; i++) if (s[i] === "-" && /\p{L}/u.test(s[i - 1]) && /\p{L}/u.test(s[i + 1])) { const a = top(i), b = top(i + 1); if (a != null && b != null && b > a + 2) out.push(["hyphen-split", name(p), s.slice(Math.max(0, i - 14), i + 10)]); }
    if (p.matches("h1, h2, h3, .title, .big-title, b") && s.trim().split(/\s+/).length >= 3) {
      const last = s.trimEnd().lastIndexOf(" "); const prevSp = s.trimEnd().lastIndexOf(" ", last - 1);
      const a = top(prevSp + 1), b = top(last + 1); const firstTop = top(s.search(/\S/));
      if (a != null && b != null && b > a + 2 && b > firstTop + 2 && s.trimEnd().length - last <= 8) out.push(["widow", name(p), s.trim().slice(-40)]);
    }
  }
  // 4. label/value colliding inside rows
  for (const row of all.filter((el) => el.matches(".row, .sub, .tl-stop, .hero .stat, .phone-h"))) {
    const kids = [...row.children].filter(vis).map((c) => [c, c.getBoundingClientRect()]);
    for (let i = 0; i < kids.length; i++) for (let j = i + 1; j < kids.length; j++) {
      const [, a] = kids[i], [, b] = kids[j];
      if (a.right > b.left + 1 && b.right > a.left + 1 && a.bottom > b.top + 1 && b.bottom > a.top + 1) out.push(["overlap", name(row), txt(row)]);
    }
  }
  if (document.documentElement.scrollWidth > innerWidth + 1) out.push(["page-hscroll", "html", String(document.documentElement.scrollWidth)]);
  // 5. text too small
  for (const el of all) { const fs = parseFloat(getComputedStyle(el).fontSize); if (fs < 11 && [...el.childNodes].some((c) => c.nodeType === 3 && c.textContent.trim())) out.push(["tiny-text", name(el), txt(el)]); }
  return out;
};

(async () => {
  const b = await chromium.launch();
  const sizes = [["desk", { width: 1440, height: 900 }], ["pane", { width: 720, height: 900 }], ["phone", { width: 390, height: 844 }], ["small", { width: 360, height: 740 }]];
  const langs = ["ru", "kk", "en"];
  const found = new Map();
  const add = (where, list) => list.forEach(([kind, el, text]) => { const k = kind + "|" + el + "|" + text; if (!found.has(k)) found.set(k, { kind, el, text, where: [] }); found.get(k).where.push(where); });
  for (const [sn, vp] of sizes) for (const lang of langs) {
    const ctx = await b.newContext({ viewport: vp, deviceScaleFactor: 1, isMobile: sn === "phone" || sn === "small", hasTouch: sn === "phone" || sn === "small" });
    await ctx.addInitScript((l) => { try { localStorage.setItem("st2.lang", JSON.stringify(l)); } catch {} }, lang);
    const p = await ctx.newPage(); const errs = []; p.on("pageerror", (e) => errs.push(e.message));
    await p.goto(URL_); await p.waitForTimeout(2200);
    const W = `${sn}/${lang}`;
    const run = async (state) => add(`${W}/${state}`, await p.evaluate(CHECK));
    const full = async () => p.evaluate(() => { if (innerWidth < 880 && window.setSheet) setSheet("full"); });
    await full(); await p.waitForTimeout(450); await run("plan");
    // pushed pages on plan: every factor, days, sacred (+ its cite), conditions
    const nf = await p.evaluate(() => document.querySelectorAll("#pane-plan .factor").length);
    for (let i = 0; i < nf; i++) { await p.evaluate((i) => document.querySelectorAll("#pane-plan .factor")[i].click(), i); await p.waitForTimeout(300); await run("factor-" + i); await p.evaluate(() => pageBack()); await full(); await p.waitForTimeout(200); }
    for (const pg of ["days", "sacred", "cond", "leave"]) { const ok = await p.evaluate((pg) => { const e = document.querySelector("#go-" + pg); if (e) { e.click(); return true; } return false; }, pg); if (!ok) continue; await full(); await p.waitForTimeout(350); await run("page-" + pg);
      if (pg === "sacred") { await p.evaluate(() => { const l = document.querySelector("#pane-plan .link"); l && l.click(); }); await p.waitForTimeout(500); await run("sacred-cite"); await p.evaluate(() => window.closeSheet && closeSheet()); }
      await p.evaluate(() => pageBack()); await p.waitForTimeout(200); }
    // sheets: picker, calc parts, about
    const sheet = async (sel, state) => { const ok = await p.evaluate((s) => { const e = document.querySelector(s); if (e) { e.click(); return true; } return false; }, sel); if (!ok) return; await p.waitForTimeout(500); await run(state); };
    const close = () => p.evaluate(() => window.closeSheet && closeSheet());
    await sheet("#pick-route, .trip-head button", "picker");
    await p.evaluate(() => { const r = [...document.querySelectorAll("#sheet-body button.row")].find((x) => /·/.test(x.textContent)); r && r.click(); }); await p.waitForTimeout(400); await run("variants"); await close();
    await sheet(".hero .how, #how", "calc");
    const nparts = await p.evaluate(() => document.querySelectorAll("#sheet-body .group button.row").length);
    for (let i = 0; i < nparts; i++) { await p.evaluate((i) => document.querySelectorAll("#sheet-body .group button.row")[i].click(), i); await p.waitForTimeout(400); await run("calc-" + i); await p.evaluate(() => document.querySelector("#sheet-back").click()); await p.waitForTimeout(300); }
    await close();
    await sheet("#more", "about"); await close();
    // ask: every suggestion
    await p.evaluate(() => window.setTab && setTab("ask")); await p.waitForTimeout(300); await run("ask-empty");
    const qs = await p.evaluate(() => [...document.querySelectorAll("#suggest .chip, #suggest button, .welcome button")].map((x) => x.textContent));
    for (const q of qs) { await p.evaluate((q) => window.ask && ask(q), q); await p.waitForTimeout(520); }
    await run("ask-all");
    await p.evaluate(() => { const s = document.querySelector("#chat .src"); s && s.click(); }); await p.waitForTimeout(500); await run("ask-cite"); await close();
    await p.evaluate(() => { const s = document.querySelector("#chat .meta button"); s && s.click(); }); await p.waitForTimeout(400); await run("ask-info"); await close();
    await p.evaluate(() => window.setTab && setTab("sos")); await p.waitForTimeout(500); await full(); await p.waitForTimeout(400); await run("sos");
    for (const id of ["go-sms", "go-sosroute"]) { await p.evaluate((id) => { SOS.page = null; renderSos(); document.querySelector("#" + id)?.click(); }, id); await p.waitForTimeout(450); await run("sos-" + id); }
    // map tip
    if (errs.length) add(`${W}/errors`, errs.map((e) => ["js-error", "page", e]));
    await ctx.close();
    process.stderr.write(".");
  }
  await b.close();
  const rows = [...found.values()].sort((a, b) => a.kind.localeCompare(b.kind) || a.el.localeCompare(b.el));
  const by = {}; rows.forEach((r) => (by[r.kind] = (by[r.kind] || 0) + 1));
  console.log("\n" + JSON.stringify(by));
  for (const r of rows) console.log(`${r.kind.padEnd(12)} ${r.el.slice(0, 60).padEnd(60)} ${JSON.stringify(r.text).slice(0, 70)}  [${r.where.length}: ${r.where.slice(0, 3).join(", ")}]`);
  if (OUT) require("fs").writeFileSync(OUT, JSON.stringify(rows, null, 1));
})();
