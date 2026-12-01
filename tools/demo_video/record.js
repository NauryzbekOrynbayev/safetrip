// Records the demo: real terminal runs (outputs captured live) + the real app served by the offline container.
const { chromium } = require('/opt/node-tools/node_modules/playwright');
const fs = require('fs');
const APP = process.env.APP || 'http://172.18.0.2:8080/';
const OUT = '/tmp/claude-0/vid/frames'; fs.rmSync(OUT, { recursive: true, force: true }); fs.mkdirSync(OUT, { recursive: true });
const answers = fs.readFileSync('/tmp/claude-0/vid/io/a.jsonl', 'utf8').trim().split('\n').map((l) => JSON.parse(l));
const T0 = Date.now(); const log = (m) => console.log(((Date.now() - T0) / 1000).toFixed(1).padStart(6), m);

const OVERLAY = () => {
  const mk = () => {
    if (document.getElementById('__cap')) return;
    const st = document.createElement('style');
    st.textContent = `#__cap{position:fixed;left:calc(50% + 150px);bottom:26px;transform:translateX(-50%);max-width:960px;padding:11px 22px;border-radius:12px;background:rgba(20,20,24,.86);color:#fff;font:500 21px/1.35 Inter,system-ui,sans-serif;text-align:center;z-index:2147483647;pointer-events:none;transition:opacity .25s;letter-spacing:-.01em}
#__cap:empty{opacity:0}
#__cur{position:fixed;left:0;top:0;width:26px;height:26px;z-index:2147483647;pointer-events:none;transform:translate(-100px,-100px)}
#__cur.down::after{content:"";position:absolute;left:-9px;top:-9px;width:22px;height:22px;border-radius:11px;background:rgba(0,122,255,.35)}`;
    document.documentElement.append(st);
    const c = document.createElement('div'); c.id = '__cap'; document.documentElement.append(c);
    const k = document.createElement('div'); k.id = '__cur'; k.innerHTML = '<svg width="26" height="26" viewBox="0 0 24 24"><path d="M4 2l15 11-6.5 1.2L16 21l-3 1.3-3-6.6L5 20z" fill="#111" stroke="#fff" stroke-width="1.5" stroke-linejoin="round"/></svg>'; document.documentElement.append(k);
    addEventListener('mousemove', (e) => { k.style.transform = `translate(${e.clientX - 3}px,${e.clientY - 2}px)`; }, true);
    addEventListener('mousedown', () => k.classList.add('down'), true); addEventListener('mouseup', () => k.classList.remove('down'), true);
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', mk); else mk();
  window.__cap = (t) => { mk(); document.getElementById('__cap').textContent = t || ''; };
};

(async () => {
  const b = await chromium.launch();
  const ctx = await b.newContext({ viewport: { width: 1440, height: 810 }, deviceScaleFactor: 4 / 3, locale: 'ru-RU', timezoneId: 'Asia/Aqtau' });
  await ctx.addInitScript(OVERLAY);
  await ctx.addInitScript(() => { try { if (!sessionStorage.getItem('__init')) { localStorage.clear(); sessionStorage.setItem('__init', '1'); } } catch (e) {} });
  // the app may only talk to the offline container; anything else is blocked and counted
  let outside = 0;
  await ctx.route('**/*', (r) => { const u = r.request().url(); if (u.startsWith(APP) || u.startsWith('file://') || u.startsWith('data:')) return r.continue(); outside++; log('BLOCKED ' + u); return r.abort(); });
  const p = await ctx.newPage();
  const cdp = await ctx.newCDPSession(p); let n = 0; const meta = [];
  cdp.on('Page.screencastFrame', async (f) => { const name = `${String(n++).padStart(6, '0')}.jpg`; fs.writeFileSync(`${OUT}/${name}`, Buffer.from(f.data, 'base64')); meta.push([name, f.metadata.timestamp]); try { await cdp.send('Page.screencastFrameAck', { sessionId: f.sessionId }); } catch (e) {} });
  const cap = async (t) => { await p.evaluate((t) => window.__cap(t), t); log('CAP ' + t); };
  const wait = (ms) => p.waitForTimeout(ms);
  let mx = 720, my = 405;
  const moveTo = async (x, y) => { const steps = 18; for (let i = 1; i <= steps; i++) { const k = i / steps, e = k < .5 ? 2 * k * k : 1 - (-2 * k + 2) ** 2 / 2; await p.mouse.move(mx + (x - mx) * e, my + (y - my) * e); await wait(14); } mx = x; my = y; };
  const click = async (sel, opt = {}) => { const el = typeof sel === 'string' ? p.locator(sel).first() : sel; await el.scrollIntoViewIfNeeded(); const bx = await el.boundingBox(); await moveTo(bx.x + bx.width * (opt.fx || .5), bx.y + bx.height * (opt.fy || .5)); await wait(220); await p.mouse.down(); await wait(90); await p.mouse.up(); await wait(opt.after || 700); };
  const type = async (sel, text) => { await click(sel, { after: 200 }); await p.keyboard.type(text, { delay: 45 }); };

  // ---------- 1. terminal
  await p.goto('file:///tmp/claude-0/vid/term.html'); await p.mouse.move(-50, -50);
  await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 90, maxWidth: 1920, maxHeight: 1080, everyNthFrame: 1 });
  await cap('SafeTrip Mangystau: всё работает без интернета. Проверяем это в контейнере без сети.'); await wait(2500);
  await p.evaluate(() => runCmd(`docker run --rm --network none --entrypoint python safetrip:1.0 -c "import urllib.request as u; u.urlopen('https://www.google.com', timeout=5)"`, [['e', 'urllib.error.URLError: <urlopen error [Errno -3] Temporary failure in name resolution>']], 900));
  await cap('Выхода в интернет нет. Задаём три вопроса помощнику: на казахском, русском и английском.'); await wait(1200);
  await p.evaluate(() => runCmd('docker run --rm --network none -v $PWD/io:/io safetrip:1.0 ask --questions /io/q.jsonl --out /io/a.jsonl', [['o', 'ask[hybrid]: 3 questions in 3.05 s (1.02 s/question) -> /io/a.jsonl']], 3050));
  const lines = answers.map((a) => ['o', `${a.qid} [${a.lang}] ${a.answer.slice(0, 110)}… → ${a.abstained ? 'abstained' : a.citations.join(',')}`]);
  await p.evaluate((l) => runCmd(`jq -r '"\\(.qid) [\\(.lang)] \\(.answer[0:110])… → \\(.citations|join(","))"' io/a.jsonl`, l, 500), lines);
  await cap('У каждого ответа есть источник: запись базы или расчёт. Нет данных про Wi‑Fi, и помощник честно отказывает.'); await wait(5200);
  await p.evaluate(() => runCmd('docker run -d --network safetrip-offline safetrip:1.0 serve   # сеть --internal: без выхода наружу', [['o', '05cf4bd4bde4']], 600));
  await cap('Веб-интерфейс из того же образа. Контейнер в сети без выхода в интернет.'); await wait(2600);

  // ---------- 2. route risk
  await p.goto(APP); await wait(2600); await p.mouse.move(mx, my);
  await cap('Паломнический маршрут: 2 дня, 4 человека, 2 машины. Риск средний: 180 км подряд без связи.'); await wait(3400);
  await click('#pane-plan .factor', { after: 900 });
  await cap('Нажатие на проблему: участок на карте, число и меры до выезда.'); await wait(1200);
  await click('#f-map', { after: 2200 });
  await click('#pane-plan .check', { after: 900 });
  await cap('Каждая мера привязана к правилу и участку. Отмечаем сделанное.'); await wait(1800);
  await click('#page-back', { after: 900 });

  // ---------- 3. change a condition
  await click('#go-cond', { after: 900 });
  await cap('Меняем условие без сети: едем одной машиной.'); await wait(1000);
  const vehRow = p.locator('#pane-plan .row', { hasText: 'Машин в группе' }).first();
  await click(vehRow.locator('button[aria-label="−"]'), { after: 1400 });
  await click('#page-back', { after: 1600 });
  await cap('Риск стал высоким, появилась мера «вторая машина». Пересчёт на устройстве за доли секунды.'); await wait(3800);

  // ---------- 4. assistant
  await click('#tabs [data-tab=ask]', { after: 800 });
  await cap('Новый вопрос на казахском: как вести себя в мечети Бекет‑Ата.'); await wait(600);
  await type('#q', 'Бекет-Ата мешітінде өзімді қалай ұстауым керек?'); await wait(300);
  await click('#send', { after: 3500 });
  await cap('Ответ взят из базы правил святынь. Модель только понимает вопрос, факты не придумывает.'); await wait(2800);
  await click('#chat .src', { after: 1400 });
  await cap('Источник открывается прямо в приложении: запись базы со ссылкой и датой.'); await wait(3600);
  await p.keyboard.press('Escape'); await wait(700);
  await type('#q', 'Успеем до заката?'); await click('#send', { after: 3000 });
  await cap('Вопрос о закате: время считается по маршруту и положению солнца.'); await wait(3400);

  // ---------- 5. own route
  await click('#tabs [data-tab=plan]', { after: 700 });
  await click('#pick-route', { after: 900 });
  await cap('Можно собрать свой маршрут из точек на карте.'); await wait(900);
  await click('#new-route', { after: 1400 });
  for (const q of ['Жанаозен', 'Бекет']) { const inp = p.locator('#pane-plan .combo input').last(); await type(inp, q); await wait(500); await p.keyboard.press('Enter'); await wait(1600); }
  await cap('Каждая новая точка сразу проходит ту же проверку рисков.'); await wait(1500);
  await click('#page-back', { after: 2200 });
  await cap('Свой маршрут Актау — Жанаозен — Бекет‑Ата: уровень и причины готовы.'); await wait(3000);

  // ---------- 6. SOS
  await click('#tabs [data-tab=sos]', { after: 900 });
  await cap('SOS: официальные номера 112 и 101.'); await wait(2200);
  await click('#go-sms', { after: 1000 });
  await cap('Готовая SMS для 112: координаты, люди, вода, время возвращения. До 160 латинских символов.'); await wait(1200);
  const pplRow = p.locator('#pane-sos .row', { hasText: 'Человек' }).first();
  await click(pplRow.locator('button[aria-label="+"]'), { after: 800 });
  await click(pplRow.locator('button[aria-label="+"]'), { after: 1200 });
  await click('#sos-mode button >> nth=1', { after: 1500 });
  await cap('Координаты можно поправить вручную. Отправляет сам турист, как только появится сигнал.'); await wait(1600);
  await p.evaluate(() => { document.querySelector('#p-body').scrollTo({ top: 0, behavior: 'smooth' }); }); await wait(900);
  await click('#pane-sos .btn >> nth=0', { after: 2200 });

  // ---------- 7. visit centre + language
  await click('#tabs [data-tab=plan]', { after: 700 });
  await click('#go-leave', { after: 1200 });
  await cap('План для визит‑центра: маршрут и контрольное время остаются у гида или родных.'); await wait(3000);
  await click('#lang-btn', { after: 700 });
  await click('#lang-menu button >> nth=0', { after: 1600 });
  await cap('Интерфейс на казахском, русском и английском.'); await wait(3000);
  if (await p.locator('#page-back').isVisible().catch(() => false)) await click('#page-back', { after: 1200 });
  await cap('SafeTrip Mangystau: уровень, причина и мера за 30 секунд. github.com/NauryzbekOrynbayev/safetrip-mangystau'); await wait(4500);
  await cdp.send('Page.stopScreencast'); await wait(300);
  fs.writeFileSync('/tmp/claude-0/vid/frames.json', JSON.stringify({ meta, end: Date.now() / 1000 }));
  log(`frames ${n}, blocked outside requests: ${outside}`);
  await b.close();
})().catch((e) => { console.error('FAIL', e.message); process.exit(1); });
