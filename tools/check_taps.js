// Walk every screen reachable through rows with a chevron (›) and check each chevron row:
// it must be an enabled button/link, and tapping it must change something.
// Also report any disabled control that still looks tappable (chevron or link colour).
const { chromium } = require('/opt/node-tools/node_modules/playwright');
const URL0 = process.argv[2] || 'http://localhost:8090/test.html';
(async () => {
  const b = await chromium.launch(); const issues = []; const errs = []; const seen = new Set(); let checked = 0;
  for (const [w, hh, k] of [[1440, 900, 'dk'], [390, 844, 'ph']]) {
    const ctx = await b.newContext({ viewport: { width: w, height: hh } });
    const p = await ctx.newPage(); p.on('pageerror', (e) => errs.push(k + ': ' + e.message));
    await p.addInitScript(() => { window.__mut = 0; new MutationObserver(() => window.__mut++).observe(document, { subtree: true, childList: true, attributes: true, characterData: true }); });
    const tabs = k === 'ph' ? '#tabbar' : '#tabs';
    const starts = [['plan', `${tabs} [data-tab=plan]`], ['ask', `${tabs} [data-tab=ask]`], ['sos', `${tabs} [data-tab=sos]`]];
    // a path is a list of [description, index among chevron rows]
    const open = async (start, path, extra) => {
      await p.goto(URL0); await p.waitForTimeout(1600); await p.evaluate(() => { try { localStorage.clear(); } catch (e) {} });
      await p.goto(URL0); await p.waitForTimeout(1600);
      if (extra) await extra();
      await p.click(start); await p.waitForTimeout(350);
      if (k === 'ph') { await p.evaluate(() => setSheet('full')); await p.waitForTimeout(350); }
      for (const [, i] of path) { const rows = await chevRows(); await rows[i].el.click(); await p.waitForTimeout(550); }
    };
    const chevRows = async () => {
      const hs = await p.$$('#panel svg path[d="M9 5l7 7-7 7"], .sheet svg path[d="M9 5l7 7-7 7"], .modal svg path[d="M9 5l7 7-7 7"]');
      const out = [];
      for (const hnd of hs) {
        const info = await hnd.evaluate((path) => {
          const svg = path.closest('svg'); const rr = svg && svg.getBoundingClientRect(); if (!svg || !rr.width || svg.closest('[hidden]') || !(svg.closest('button,a,.row')||svg).offsetParent || rr.right < 0 || rr.left > innerWidth || rr.top > innerHeight * 3) return null; if (getComputedStyle(svg).visibility === 'hidden') return null;
          const ctl = svg.closest('button, a[href], [role=button], label, select');
          const row = svg.closest('.row') || svg.parentElement;
          const name = (row.innerText || '').replace(/\s+/g, ' ').trim().slice(0, 60);
          return { name, ctl: !!ctl, disabled: !!(ctl && (ctl.disabled || ctl.getAttribute('aria-disabled') === 'true')), id: ctl?.id || '' };
        });
        if (info) out.push({ ...info, el: await hnd.evaluateHandle((path) => path.closest('button, a[href], [role=button], label, select') || path.closest('.row') || path.closest('svg').parentElement) });
      }
      return out;
    };
    const walk = async (sname, start, path, depth, extra) => {
      await open(start, path, extra);
      const rows = await chevRows();
      for (let i = 0; i < rows.length; i++) {
        const r = rows[i]; const key = k + '|' + sname + '|' + path.map((x) => x[0]).join('>') + '|' + r.name;
        if (seen.has(key)) continue; seen.add(key); checked++;
        const where = `${k} ${sname}${path.length ? ' > ' + path.map((x) => x[0]).join(' > ') : ''}: «${r.name}»`;
        if (!r.ctl) { issues.push(where + ' has › but is not a button'); continue; }
        if (r.disabled) { issues.push(where + ' has › but is disabled'); continue; }
        await open(start, path, extra); const fresh = (await chevRows())[i]; if (!fresh) continue;
        const m0 = await p.evaluate(() => window.__mut); const t0 = await p.evaluate(() => document.querySelector('#panel h1')?.innerText || '');
        try { await fresh.el.click({ timeout: 2000 }); } catch (e) { issues.push(where + ' cannot be clicked: ' + e.message.split('\n')[0]); continue; }
        await p.waitForTimeout(550);
        if ((await p.evaluate(() => window.__mut)) === m0) { issues.push(where + ' does nothing'); continue; }
        // did it push a new page? (new chevrons or a back button) -> go deeper
        const pushed = await p.evaluate((t0) => !!document.querySelector('#page-back') && (document.querySelector('#panel h1')?.innerText || '') !== t0, t0);
        if (depth < 2 && pushed) await walk(sname, start, [...path, [r.name.slice(0, 24), i]], depth + 1, extra);
      }
      // disabled controls that still look tappable
      const fake = await p.$$eval('#panel button[disabled], #panel [aria-disabled=true]', (els) => els.filter((e) => e.offsetParent && getComputedStyle(e).visibility !== 'hidden' && (e.querySelector('path[d="M9 5l7 7-7 7"]') || e.querySelector('.link') || getComputedStyle(e).cursor === 'pointer')).map((e) => (e.id ? '#' + e.id + ' ' : '') + (e.innerText.replace(/\s+/g, ' ').trim().slice(0, 50) || e.outerHTML.slice(0, 120))));
      for (const f of fake) { const key = k + '|fake|' + f; if (!seen.has(key)) { seen.add(key); issues.push(`${k} ${sname}: disabled control looks tappable «${f}»`); } }
    };
    for (const [sname, start] of starts) await walk(sname, start, [], 0);
    // edit mode of a custom route, too
    await walk('plan-custom', `${tabs} [data-tab=plan]`, [], 0, async () => { await p.click('#pick-route').catch(() => {}); await p.waitForTimeout(400); await p.click('#new-route').catch(() => {}); await p.waitForTimeout(1200); });
    await ctx.close();
  }
  console.log(JSON.stringify({ checked, issues, errs }, null, 1)); await b.close();
})();
