'use strict';
// Üç aylık vergi ve stopaj gönderimi provası (docs/DIGER_BEYANLAR.md §2F): programın kendi sahte sayfasında, gerçek ATK sitesine bağlanmaz.
// Kullanım: xvfb-run node test/beyan-e2e.cjs <electron ikilisi> [ekran görüntüsü klasörü]   (playwright gerekir; `npm test` içinde değildir)
const fs = require('node:fs'); const os = require('node:os'); const path = require('node:path'); const assert = require('node:assert/strict');
const { _electron } = require('playwright'); const [, , exe, shots] = process.argv; const PW = 'deneme-parola-2026'; const wait = (ms) => new Promise((r) => setTimeout(r, ms));
(async () => {
  const home = fs.mkdtempSync(path.join(os.tmpdir(), 'beyan-e2e-')); const env = { ...process.env, HOME: home, XDG_CONFIG_HOME: home, MUHASEBE_PASSWORD: PW, MUHASEBE_SEED: '1', MUHASEBE_NO_DIALOG: '1' }; delete env.NODE_OPTIONS;
  const el = await _electron.launch({ executablePath: exe, args: [path.join(__dirname, '..'), '--no-sandbox', '--lang=tr'], env }); const w = await el.firstWindow(); w.setDefaultTimeout(20000);
  await w.fill('input[type=password]', PW); await w.keyboard.press('Enter'); await w.waitForSelector('.strip');
  // Kapanmış çeyrek: satışı olan üç ay, ayar, bir kira ödemesi
  const now = new Date(); const q0 = Math.floor(now.getMonth() / 3) * 3; const last = new Date(Date.UTC(now.getFullYear(), q0, 0)); const Y = last.getUTCFullYear(), M = last.getUTCMonth() + 1; const mm = (m) => `${Y}-${String(m).padStart(2, '0')}`;
  const cid = await w.evaluate(async ([Y, months]) => {
    const { call, state, keyed } = await import('/ui.js'); const id = state.companies.find((c) => /llumbi/.test(c.name)).id; const at = (x) => `/api/companies/${id}/tax/${x}`;
    for (const [i, m] of months.entries()) await keyed()('POST', `/api/companies/${id}/sales`, { kind: 'daily', docNo: `Z-08${i}`, zNo: `08${i}`, register: '1', date: `${m}-15`, priceMode: 'gross', lines: [{ description: 'x', amount: '1180,00', vatPercent: 18 }] });
    await call('POST', at('settings'), { year: Y, form: 'company', regime: 'small', method: 'estimate', startYear: 2024, classes: { 4010: 'trade' } });
    await keyed()('POST', at('leases'), { name: 'Arben Demo', taxId: '1000000009', area: '120', monthly: '800,00', from: `${months[0]}-01` }); const { leases } = await call('GET', at(`wht?period=${months[2]}`));
    await keyed()('POST', at('wht'), { kind: 'rent', leaseId: leases[0].id, date: `${months[2]}-05`, gross: '800,00', accountCode: '1020', expenseCode: '5030' }); state.period = months[2]; return id;
  }, [Y, [mm(M - 2), mm(M - 1), mm(M)]]);
  let side; const st = () => side.innerText('#durum'); const till = async (re) => { for (let i = 0; i < 60; i++) { if (re.test(await st())) return; await wait(200); } throw new Error(`beklenen ${re}, görünen: ${await st()}`); };
  const own = new URL(w.url()).origin; const site = (fn, a) => el.evaluate(({ webContents }, [f, x, o]) => { const c = webContents.getAllWebContents().find((y) => y.getURL().startsWith('http://127.0.0.1') && !y.getURL().startsWith(o)); return c.executeJavaScript(`(${f})(${JSON.stringify(x ?? null)})`); }, [fn.toString(), a, own]);
  const go = async (u) => { await site((x) => { location.href = x; }, u); await wait(700); };
  const click = async (sel) => { const p = await site((q) => { const e = document.querySelector(q); e.scrollIntoView({ block: 'center' }); const r = e.getBoundingClientRect(); return [r.x + r.width / 2, r.y + r.height / 2]; }, sel); await el.evaluate(({ webContents }, [xy, o]) => { const c = webContents.getAllWebContents().find((y) => y.getURL().startsWith('http://127.0.0.1') && !y.getURL().startsWith(o)); for (const type of ['mouseDown', 'mouseUp']) c.sendInputEvent({ type, x: Math.round(xy[0]), y: Math.round(xy[1]), button: 'left', clickCount: 1 }); }, [p, own]); await wait(300); };
  const rehearse = async (tab, title) => {
    await w.evaluate((x) => { location.hash = x; }, `#/f/${cid}/beyanlar${tab}`); const f = w.locator('.filing', { hasText: title }); await f.getByText('Son kontrol ve onay').click(); await w.locator('dialog input[type=password]').fill(PW); await w.locator('dialog').getByText('Onayla', { exact: true }).click(); await f.getByText('ATK\'ya gönder').waitFor();
    [side] = await Promise.all([el.waitForEvent('window', { predicate: (x) => x.waitForURL(/atk-panel\.html/, { timeout: 5000 }).then(() => true, () => false) }), f.getByText('Prova yap').click()]); await side.waitForSelector('#rakam div'); await till(/Giriş yapın/); await site(() => { document.querySelector('[type=password]').value = 'x'; document.querySelector('form button').click(); }); await wait(700);
  };
  const snap = async (n) => { if (shots) await side.screenshot({ path: path.join(shots, `${n}.png`) }); }; const mapFile = path.join(home, 'muhasebe-masaustu', 'atk-alanlar.json');
  // ---- Üç aylık: öğret, doldur; başka formun sayfasına yazılmaz; gönderme düğmesine program basmaz ----
  await rehearse('', 'Üç aylık vergi beyanı'); await go('/tremujori'); await side.click('#ogret'); const total = await site(() => document.querySelectorAll('input[type=text]').length);
  let prev = ''; for (let k = 0; k < total; k++) { for (let i = 0; i < 40 && (await st()) === prev; i++) await wait(100); prev = await st(); const label = /Sitede (.+) kutusuna tıklayın/.exec(prev)[1]; assert.doesNotMatch(prev, /görmedim/); await click(`#${await site((x) => [...document.querySelectorAll('tr')].find((r) => r.cells[0].textContent === x).querySelector('input').id, label)}`); } if (await side.locator('#kurus').isVisible()) await side.click('[data-kurus=","]'); await till(/Öğrendim/);
  await side.click('#doldur'); await till(/yazıldı, geri okudum/); const vals = await site(() => [...document.querySelectorAll('input[type=text]')].map((e) => e.value)); assert.equal(vals[0].replace('.', ''), '3000,00'); assert.equal(vals.at(-1), '90,00'); assert.equal(await site(() => document.querySelector('select').value), `TM${M / 3} ${Y}`); assert.equal(await site(() => location.pathname), '/tremujori'); await snap('ceyrek');
  await site(() => { document.getElementById('kutia0').value = '3001,00'; }); await till(/GÖNDERMEYİN/); await go('/vjetore'); await side.click('#doldur'); await till(/öğrettiğiniz sayfa değil/); assert.ok(!fs.existsSync(mapFile) || !/tremujori/.test(fs.readFileSync(mapFile, 'utf8')), 'prova gerçek alan haritasına yazmamalı');
  await side.close(); await wait(500);
  // ---- Stopaj: liste dosyası yalnız kendi sayfasına yerleşir ----
  await rehearse('/stopaj', 'Stopaj beyanı'); await go('/shitjet'); await side.click('#yerlestir'); await till(/emin olamadım/); await go('/burimi'); await side.click('#yerlestir'); await till(/Dosya yerleşti\. Dönem seçildi/); assert.match(await site(() => document.querySelector('input[type=file]').files[0].name), new RegExp(`^wht-${mm(M)}\\.xlsx$`)); assert.equal(await site(() => location.pathname), '/burimi'); await snap('stopaj');
  await side.close(); await el.close(); fs.rmSync(home, { recursive: true, force: true }); console.log('Diğer beyanlar uçtan uca: geçti');
})().catch((e) => { console.error(e); process.exit(1); });
