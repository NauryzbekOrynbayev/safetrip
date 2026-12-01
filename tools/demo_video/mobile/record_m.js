// Mobile demo: the real app in a 375x648 phone frame, captions beside it. No terminal.
const { chromium } = require('/opt/node-tools/node_modules/playwright');
const fs = require('fs');
const APP = process.env.APP || 'http://localhost:8080/';
const DIR = __dirname;
const SHOTS = process.argv[2] === 'shots';
const OUT = DIR + '/frames'; fs.rmSync(OUT, { recursive: true, force: true }); fs.mkdirSync(OUT, { recursive: true });
fs.mkdirSync(DIR + '/shots', { recursive: true });
const T0 = Date.now(); const log = (m) => console.log(((Date.now() - T0) / 1000).toFixed(1).padStart(6), m);

(async () => {
  const b = await chromium.launch();
  const ctx = await b.newContext({ viewport: { width: 1728, height: 972 }, deviceScaleFactor: 1920 / 1728, locale: 'ru-RU', timezoneId: 'Asia/Aqtau' });
  await ctx.addInitScript(() => { try { if (location.port === '8080' && !sessionStorage.getItem('__i')) { localStorage.clear(); sessionStorage.setItem('__i', '1'); } } catch (e) {} });
  let outside = 0;
  await ctx.route('**/*', (r) => { const u = r.request().url(); if (u.startsWith(APP) || u.startsWith('file://') || u.startsWith('data:') || u.startsWith('about:')) return r.continue(); outside++; log('BLOCKED ' + u); return r.abort(); });
  const p = await ctx.newPage(); const errs = []; p.on('pageerror', (e) => errs.push(e.message));
  await p.goto('file://' + DIR + '/stage.html');
  await p.evaluate((u) => { document.getElementById('app').src = u; }, APP);
  await p.waitForTimeout(3500);
  const f = p.frames().find((x) => x.url().startsWith(APP)); f.on && 0;
  const cdp = await ctx.newCDPSession(p); let n = 0; const meta = [];
  cdp.on('Page.screencastFrame', async (fr) => { const name = `${String(n++).padStart(6, '0')}.jpg`; fs.writeFileSync(`${OUT}/${name}`, Buffer.from(fr.data, 'base64')); meta.push([name, fr.metadata.timestamp]); try { await cdp.send('Page.screencastFrameAck', { sessionId: fr.sessionId }); } catch (e) {} });
  const wait = (ms) => p.waitForTimeout(SHOTS ? Math.min(ms, 400) : ms);
  let shot = 0; const snap = async (name) => { if (SHOTS) await p.screenshot({ path: `${DIR}/shots/${String(shot++).padStart(2, '0')}-${name}.png` }); };
  const cap = async (step, c, sub) => { await p.evaluate(([a, b, c]) => window.__cap(a, b, c), [step, c, sub || '']); log('CAP ' + c); };
  const sheet = async (s) => { await f.evaluate((s) => setSheet(s), s); await wait(500); };
  const tap = async (loc, after = 800) => {
    const el = typeof loc === 'string' ? f.locator(loc).first() : loc;
    await el.scrollIntoViewIfNeeded(); await wait(150);
    const bx = await el.boundingBox(); if (!bx) throw new Error('no box ' + loc);
    const x = bx.x + bx.width / 2, y = bx.y + bx.height / 2;
    await p.evaluate(([x, y]) => window.__tap(x, y, true), [x, y]); await wait(260);
    await p.mouse.click(x, y); await wait(160);
    await p.evaluate(([x, y]) => window.__tap(x, y, false), [x, y]); await wait(after);
  };
  const type = async (loc, text) => { await tap(loc, 200); await p.keyboard.type(text, { delay: SHOTS ? 0 : 45 }); };

  if (!SHOTS) await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 90, maxWidth: 1920, maxHeight: 1080, everyNthFrame: 1 });

  // 1. route risk
  await cap('Без интернета', 'Всё работает офлайн: карта, правила и помощник уже внутри.', 'Можно включить режим полёта и пользоваться.'); await wait(3600); await snap('start');
  await sheet('full');
  await cap('Маршрут', 'Паломнический маршрут: 2 дня, 4 человека, 2 машины.', 'Риск средний: 180 км подряд без связи.'); await wait(3800); await snap('route');
  await tap('#pane-plan .factor', 900);
  await cap('Причина и мера', 'Нажимаем на проблему: число, участок и что сделать до выезда.', ''); await wait(1600); await snap('factor');
  await tap('#f-map', 300); await sheet('mid'); await wait(2000); await snap('fmap');
  await sheet('full');
  await tap('#pane-plan .check', 900);
  await cap('Причина и мера', 'Каждая мера привязана к правилу и участку.', 'Отмечаем то, что уже сделано.'); await wait(2000); await snap('check');
  await tap('#page-back', 900);

  // 2. change a condition
  await tap('#go-cond', 900); await snap('gocond');
  await cap('Условия', 'Меняем условие: едем одной машиной.', ''); await wait(1000);
  const vehRow = f.locator('#pane-plan .row', { hasText: 'Машин в группе' }).first();
  await tap(vehRow.locator('button[aria-label="−"]'), 1300); await snap('cond');
  await tap('#page-back', 1500);
  await cap('Условия', 'Риск стал высоким. Появилась мера «вторая машина».', 'Пересчёт на устройстве за доли секунды.'); await wait(3800); await snap('high');

  // 3. assistant
  await tap('#tabbar [data-tab=ask]', 700); await sheet('full');
  await cap('Помощник', 'Вопрос на казахском: как вести себя в мечети Бекет‑Ата.', ''); await wait(500);
  await type('#q', 'Бекет-Ата мешітінде өзімді қалай ұстауым керек?'); await wait(300);
  await tap('#send', 3600); await snap('answer');
  await cap('Помощник', 'Ответ взят из базы правил святынь.', 'Модель понимает вопрос, но факты не придумывает.'); await wait(2800);
  await tap(f.locator('#chat .src').last(), 1300); await snap('src');
  await cap('Помощник', 'Источник открывается прямо в приложении.', 'Запись базы со ссылкой и датой.'); await wait(3200);
  await p.keyboard.press('Escape'); await wait(700);
  if (await f.locator('#sheet.open').count()) { await f.evaluate(() => document.querySelector('#sheet .done, #sheet-done, #sheet [data-close]')?.click()); await wait(500); }
  await type('#q', 'Успеем до заката?'); await tap('#send', 3000);
  await cap('Помощник', 'Успеем до заката?', 'Время считается по маршруту и положению солнца.'); await wait(3400); await snap('sunset');

  // 4. own route
  await tap('#tabbar [data-tab=plan]', 700); await sheet('full');
  await tap('#pick-route', 900);
  await cap('Свой маршрут', 'Можно собрать свой маршрут из точек на карте.', ''); await wait(900); await snap('picker');
  await tap('#new-route', 1400);
  for (const q of ['Жанаозен', 'Бекет']) { const inp = f.locator('#pane-plan .combo input').last(); await type(inp, q); await wait(500); await p.keyboard.press('Enter'); await wait(1600); }
  await f.evaluate(() => document.activeElement && document.activeElement.blur()); await wait(300);
  await cap('Свой маршрут', 'Каждая новая точка сразу проходит проверку рисков.', ''); await wait(1600); await snap('build');
  await tap('#page-back', 2200); await f.evaluate(() => { const b = document.querySelector('#p-body'); if (b) b.scrollTop = 0; });
  await cap('Свой маршрут', 'Актау — Жанаозен — Бекет‑Ата: уровень и причины готовы.', ''); await wait(3000); await snap('myrisk');

  // 5. SOS
  await tap('#tabbar [data-tab=sos]', 900); await sheet('full');
  await cap('SOS', 'Только официальные номера: 112 и 101.', ''); await wait(2200); await snap('sos');
  await tap('#go-sms', 1000);
  await cap('SOS', 'Готовая SMS для 112.', 'Координаты, люди, вода, время возвращения. До 160 символов.'); await wait(1600); await snap('sms');
  const pplRow = f.locator('#pane-sos .row', { hasText: 'Человек' }).first();
  await tap(pplRow.locator('button[aria-label="+"]'), 800);
  await tap('#sos-mode button >> nth=1', 1500);
  await cap('SOS', 'Координаты можно поправить вручную.', 'Отправляет сам турист, как только появится сигнал.'); await wait(2400); await snap('coords');
  await f.evaluate(() => { document.querySelector('#p-body').scrollTo({ top: 0, behavior: 'smooth' }); }); await wait(900);
  await tap('#page-back', 900);

  // 6. visit centre + language
  await tap('#tabbar [data-tab=plan]', 700); await sheet('full');
  await tap('#go-leave', 1200);
  await cap('Визит‑центр', 'План для визит‑центра Бозжыры.', 'Маршрут и контрольное время остаются у гида или родных.'); await wait(3200); await snap('leave');
  await tap('#lang-btn', 700);
  await tap('#lang-menu button >> nth=0', 1500);
  await cap('Языки', 'Интерфейс на казахском, русском и английском.', ''); await wait(3000); await snap('kk');
  await cap('SafeTrip Mangystau', 'Уровень риска, причина и мера за 30 секунд.', 'Без интернета. github.com/NauryzbekOrynbayev/safetrip-mangystau'); await wait(4500); await snap('end');
  if (!SHOTS) { await cdp.send('Page.stopScreencast'); await wait(300); fs.writeFileSync(DIR + '/frames.json', JSON.stringify({ meta, end: Date.now() / 1000 })); }
  log(`frames ${n}, blocked ${outside}, errs ${JSON.stringify(errs)}`);
  await b.close();
})().catch((e) => { console.error('FAIL', e.message); process.exit(1); });
