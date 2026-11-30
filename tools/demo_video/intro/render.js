const { chromium } = require('/opt/node-tools/node_modules/playwright');
const fs = require('fs');
const mode = process.argv[2] || 'stills';
(async () => {
  const b = await chromium.launch();
  const p = await b.newPage({ viewport: { width: 1920, height: 1080 } });
  const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  await p.goto('file://' + require('path').resolve(__dirname, 'intro.html')); await p.waitForTimeout(800);
  if (mode === 'stills') {
    for (const t of [0.8, 2.5, 5.5, 7.4, 9.0, 10.25, 12.6, 14.5, 19]) { await p.evaluate((t) => render(t), t); await p.screenshot({ path: `${__dirname}/s_${t}.jpg`, quality: 70 }); }
  } else {
    const out = require('path').resolve(__dirname, 'frames'); fs.rmSync(out, { recursive: true, force: true }); fs.mkdirSync(out);
    const N = 24 * 30;
    for (let i = 0; i < N; i++) { await p.evaluate((t) => render(t), i / 30); await p.screenshot({ path: `${out}/${String(i).padStart(5, '0')}.jpg`, quality: 92 }); }
  }
  console.log(JSON.stringify({ errs })); await b.close();
})();
