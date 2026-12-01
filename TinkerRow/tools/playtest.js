const { chromium, devices } = require('playwright');
// Automated phone playtest: plays one full repair on an emulated iPhone and screenshots each step.
// Usage:  python3 -m http.server -d TinkerRow/web 8765   (in another terminal)
//         npm i playwright && npx playwright install chromium
//         node TinkerRow/tools/playtest.js
const path = require('path'); const fs = require('fs');
const OUT = path.join(__dirname, 'shots') + path.sep; fs.mkdirSync(OUT, { recursive: true });
const sleep = ms => new Promise(r => setTimeout(r, ms));
(async () => {
  const browser = await chromium.launch();
  const ctx = await browser.newContext({ ...devices['iPhone 13'] });
  const page = await ctx.newPage();
  const errors = [];
  page.on('pageerror', e => errors.push('pageerror: ' + e.message));
  page.on('console', m => { if (m.type() === 'error') errors.push('console: ' + m.text()); });
  await page.goto('http://localhost:8765/play.html');
  await page.waitForFunction(() => window.__tinker && window.__tinker.G.scene === 'title', null, { timeout: 60000 });
  const toCss = async (x, y) => page.evaluate(([x, y]) => { const r = document.getElementById('game').getBoundingClientRect(); const k = r.width / 720; return [r.left + x * k, r.top + y * k]; }, [x, y]);
  const tapBtn = async (id) => {
    const b = await page.evaluate((id) => { const b = window.__tinker.buttons().find(b => b.id === id); return b && [b.x + b.w / 2, b.y + b.h / 2]; }, id);
    if (!b) throw new Error('no button ' + id);
    const [x, y] = await toCss(...b); await page.mouse.move(x, y); await page.mouse.down(); await sleep(90); await page.mouse.up(); await sleep(300);
  };
  const drag = async (x0, y0, x1, y1, steps = 12, hold = 0) => {
    let [a, b] = await toCss(x0, y0); await page.mouse.move(a, b); await page.mouse.down();
    if (hold) await sleep(hold);
    for (let i = 1; i <= steps; i++) { const [c, d] = await toCss(x0 + (x1 - x0) * i / steps, y0 + (y1 - y0) * i / steps); await page.mouse.move(c, d); await sleep(25); }
    await page.mouse.up(); await sleep(250);
  };
  const shot = async (n) => { await sleep(150); await page.screenshot({ path: OUT + n + '.png' }); };
  const T = () => page.evaluate(() => window.__tinker);
  const step = () => page.evaluate(() => window.__tinker.G.step);

  await shot('01_title');
  await tapBtn('open'); await sleep(2200); await shot('02_counter');
  await page.waitForFunction(() => window.__tinker.G.dlg && window.__tinker.G.dlg.done || window.__tinker.buttons().some(b => b.id === 'skip'));
  if (await page.evaluate(() => !window.__tinker.G.dlg.done)) await tapBtn('skip');
  await sleep(300); await shot('03_counter_done');
  await tapBtn('bench'); await sleep(800); await shot('04_bench_scan');

  // scan: probe tip sits 95 px above the finger
  const faults = await page.evaluate(() => window.__tinker.G.job.faults);
  for (const f of faults) {
    const p = await page.evaluate((f) => window.__tinker.socketPos(f), f);
    const [a, b] = await toCss(p.x + 120, p.y + 95 + 120); await page.mouse.move(a, b); await page.mouse.down();
    for (let i = 1; i <= 10; i++) { const [c, d] = await toCss(p.x + 120 - 12 * i, p.y + 95 + 120 - 12 * i); await page.mouse.move(c, d); await sleep(40); }
    if (f === faults[0]) await shot('05_scanning');
    await sleep(1100); await page.mouse.up(); await sleep(200);
  }
  await sleep(700); console.log('after scan step:', await step());
  // unscrew: hold on two, twist two
  for (let i = 0; i < 4; i++) {
    const p = await page.evaluate((i) => window.__tinker.screwPos(i), i);
    if (i % 2 === 0) {
      const [a, b] = await toCss(p.x, p.y); await page.mouse.move(a, b); await page.mouse.down();
      await sleep(600); if (i === 0) await shot('06_unscrewing'); await sleep(900); await page.mouse.up();
    } else {
      // circular twist
      let [a, b] = await toCss(p.x + 40, p.y); await page.mouse.move(a, b); await page.mouse.down();
      for (let k = 1; k <= 60; k++) { const ang = -k * 0.25; const [c, d] = await toCss(p.x + 40 * Math.cos(ang), p.y + 40 * Math.sin(ang)); await page.mouse.move(c, d); await sleep(12); }
      await page.mouse.up();
    }
    await sleep(500);
  }
  await sleep(700); console.log('after unscrew:', await step()); await shot('07_lift');
  const L = await page.evaluate(() => window.__tinker.L);
  await drag(L.chX + L.chW / 2, L.chY + L.chH / 2, L.chX + L.chW / 2 + 320, L.chY + L.chH / 2 + 30, 14);
  await sleep(700); console.log('after lift:', await step()); await shot('08_open');
  for (const f of faults) {
    const p = await page.evaluate((f) => window.__tinker.socketPos(f), f);
    await drag(p.x, p.y, p.x + 30, p.y + 240, 16);
    await sleep(500);
    if ((await step()) === 'curio') { const [a, b] = await toCss(p.x, p.y); await page.mouse.click(a, b); await sleep(600); await shot('08b_curio'); }
  }
  await sleep(500); console.log('after pull:', await step()); await shot('09_seat');
  // first a wrong part on purpose, then the right ones
  const job = await page.evaluate(() => window.__tinker.G.job);
  const wrongIdx = job.tray.findIndex(t => !faults.some(f => job.sockets[f].part === t.part));
  if (wrongIdx >= 0) { const sp = await page.evaluate((i) => window.__tinker.traySlot(i), wrongIdx); const p = await page.evaluate((f) => window.__tinker.socketPos(f), faults[0]); await drag(sp.x, sp.y, p.x, p.y + 40, 12); await sleep(400); }
  for (const f of faults) {
    const need = job.sockets[f].part;
    const ti = job.tray.findIndex(t => t.part === need);
    const sp = await page.evaluate((i) => window.__tinker.traySlot(i), ti);
    const p = await page.evaluate((f) => window.__tinker.socketPos(f), f);
    let [a, b] = await toCss(sp.x, sp.y); await page.mouse.move(a, b); await page.mouse.down();
    for (let i = 1; i <= 12; i++) { const [c, d] = await toCss(sp.x + (p.x - sp.x) * i / 12, sp.y + (p.y + 40 - sp.y) * i / 12); await page.mouse.move(c, d); await sleep(25); }
    if (f === faults[0]) await shot('10_dragging_part');
    await page.mouse.up(); await sleep(500);
  }
  await sleep(600); console.log('after seat:', await step()); await shot('11_close');
  const L2 = await page.evaluate(() => window.__tinker.L);
  await drag(720 - 60, L2.chY + L2.chH / 2, 720 - 60 - (720 - 120 - L2.chX), L2.chY + L2.chH / 2, 16);
  await sleep(900); console.log('after close:', await step()); await shot('12_screwin');
  for (let i = 0; i < 4; i++) {
    const p = await page.evaluate((i) => window.__tinker.screwPos(i), i);
    const [a, b] = await toCss(p.x, p.y);
    await page.mouse.click(a, b); await sleep(700);
    await page.mouse.move(a, b); await page.mouse.down(); await sleep(1200); await page.mouse.up(); await sleep(300);
  }
  await sleep(700); console.log('after screwin:', await step()); await shot('13_power');
  const tg = await page.evaluate(() => ({ x: 360, y: window.__tinker.L.trY + window.__tinker.L.trH / 2 }));
  await drag(tg.x, tg.y + 20, tg.x, tg.y - 100, 8);
  await sleep(500); await shot('14_powering');
  await page.waitForFunction(() => window.__tinker.G.scene === 'payout', null, { timeout: 8000 });
  await sleep(3500); await shot('15_payout');
  console.log('mistakes', await page.evaluate(() => window.__tinker.G.job.mistakes), 'credits', await page.evaluate(() => window.__tinker.save().credits));
  // open the sound sheet
  await page.click('#btnSettings'); await sleep(400); await shot('16_settings');
  await page.click('#btnJournal').catch(()=>{}); 
  console.log('ERRORS', JSON.stringify(errors));
  await browser.close();
})().catch(e => { console.error('FAIL', e); process.exit(1); });
