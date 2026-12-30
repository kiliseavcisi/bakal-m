// Demo ekranlarını çeker. Kullanım: node cek.mjs UYGULAMA_KOPYASI CIKTI_KLASORU [tr|sq|en] (büro panelinin dili)  (docs: DEMO_VE_SUNUM.md)
import { spawn } from 'node:child_process';
import { mkdtempSync, mkdirSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { createRequire } from 'node:module';
import { pathToFileURL } from 'node:url';
const { chromium } = createRequire(import.meta.url)('playwright');
const [app, out, dil = 'tr'] = process.argv.slice(2); if (!app || !out) throw new Error('Kullanım: node cek.mjs UYGULAMA CIKTI'); mkdirSync(out, { recursive: true });
const PW = 'demo-parola-2026', PORT = Number(process.env.PORT ?? ({ sq: 3124, en: 3125 }[dil] ?? 3123)), B = `http://127.0.0.1:${PORT}`; let log = '';
const srv = spawn(process.execPath, ['src/server.ts'], { cwd: app, env: { ...process.env, DATA_DIR: mkdtempSync(join(tmpdir(), 'demo-')), DEMO_SEED: '1', DEMO_PASSWORD: PW, PORT: String(PORT) } });
srv.stdout.on('data', (d) => { log += d; }); srv.stderr.on('data', (d) => { log += d; });
const until = async (f, what, ms = 30000) => { const t = Date.now(); while (Date.now() - t < ms) { if (await f()) return; await new Promise((r) => setTimeout(r, 200)); } throw new Error('Beklenen olmadı: ' + what); };
// Panel dili: tam metin uygulamanın sözlüğünden, parçalar aşağıdan. Karşılığı yoksa durur.
const PARCA_EN = { 'belge onay bekliyor': 'documents awaiting approval', '3 belge onay bekliyor': '3 documents awaiting approval', 'alan dolduruldu': 'fields were filled in', 'dolduruldu': 'fields were filled in', 'deftere işlendi': 'posted to the ledger', 'satışı deftere işlendi': 'were posted to the ledger', 'satış deftere işlendi': 'sales posted to the ledger', 'daha önce': 'already', 'Mükerrer fatura': 'Duplicate invoice', 'Onaylandı, yüklenmesi': 'waiting to be uploaded' };
const PARCA_SQ = { 'Giriş yap': 'Hyr', 'belge onay bekliyor': 'dokumente presin miratim', '3 belge onay bekliyor': '3 dokumente presin miratim', 'alan dolduruldu': 'U plotësuan', 'dolduruldu': 'U plotësuan', 'deftere işlendi': 'u regjistrua në libër', 'satışı deftere işlendi': 'u regjistrua në libër', 'satış deftere işlendi': 'u regjistruan në libër', 'daha önce': 'më parë', 'Mükerrer fatura': 'Faturë e dyfishtë', 'KDV': 'TVSH', 'Onaylandı, yüklenmesi': 'pret ngarkimin' };
const al = async (f) => import(pathToFileURL(join(app, 'public', f)).href); const { SQ, EN } = await al('i18n.js');
const PARCA = dil === 'en' ? PARCA_EN : PARCA_SQ, PANEL = dil === 'sq' ? { ...SQ, ...(await al('dil-sq.js')).PANEL } : dil === 'en' ? { ...EN, ...(await al('dil-en.js')).PANEL_EN } : {};
const DUGME = { tr: 'Türkçe', sq: 'Shqip', en: 'English' };
const P = (s) => { if (dil === 'tr') return s; const v = PARCA[s] ?? PANEL[s]; if (!v) throw new Error(dil + ' karşılığı yok: ' + s); return v; };
let br;
try {
  await until(() => log.includes('Demo: http'), 'sunucu'); if (!/"warnings":\[\]/.test(log)) throw new Error('Tohum uyarısı: ' + log);
  br = await chromium.launch({ args: ['--lang=tr-TR'], env: { ...process.env, LANG: 'tr_TR.UTF-8', LANGUAGE: 'tr' } }); const errs = [];
  const zp = await (await br.newContext({ viewport: { width: 900, height: 1200 }, deviceScaleFactor: 2 })).newPage(); await zp.goto(new URL('z.html', import.meta.url).href); const zjpg = await zp.screenshot({ type: 'jpeg', quality: 88 }); await zp.close();
  const desk = await (await br.newContext({ viewport: { width: 1440, height: 900 }, deviceScaleFactor: 2, locale: 'tr-TR', timezoneId: 'Europe/Belgrade' })).newPage();
  const phone = await (await br.newContext({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true, locale: 'sq', timezoneId: 'Europe/Belgrade' })).newPage();
  for (const p of [desk, phone]) p.on('pageerror', (e) => errs.push(e.message));
  const see = (p, t) => p.getByText(t, { exact: false }).first().waitFor({ timeout: 40000 });
  const shot = async (p, n, o = {}) => { await p.waitForTimeout(400); await until(async () => !(await p.locator('.toast').first().isVisible().catch(() => false)), 'bildirim kapanmadı', 20000); await p.screenshot({ path: join(out, n + '.png'), ...o }); console.log(n); };
  const go = async (h) => { await desk.goto(`${B}/${h}`); await desk.waitForTimeout(700); };
  // telefon ekranını üç dilde çek
  const both = async (n, tr) => { for (const l of ['sq', 'en', 'tr']) { const t = l === 'tr' ? tr : (l === 'sq' ? SQ : EN)[tr]; if (!t) throw new Error(l + ' telefon karşılığı yok: ' + tr); await phone.getByRole('button', { name: DUGME[l] }).click(); await see(phone, t); await shot(phone, `${n}-${l}`); } };

  await desk.goto(B); await desk.getByRole('button', { name: DUGME[dil] }).click(); await desk.locator('input[type=password]').fill(PW); await desk.getByRole('button', { name: P('Giriş yap') }).first().click(); await see(desk, P('belge onay bekliyor'));
  const tok = await desk.evaluate(() => Object.values({ ...sessionStorage, ...localStorage })[0]);
  const api = async (m, p, b) => { const r = await fetch(B + p, { method: m, headers: { authorization: 'Bearer ' + tok, 'content-type': 'application/json' }, body: b && JSON.stringify(b) }); const j = await r.json(); if (!r.ok) throw new Error(p + ' ' + JSON.stringify(j)); return j; };
  const id = (await api('GET', '/api/companies')).companies.find((c) => c.name.includes('Pëllumbi')).id; const F = `#/f/${id}`;
  const cl = await api('POST', `/api/companies/${id}/customer-logins`, { username: 'pellumbi' }); const L = (await api('GET', `/api/companies/${id}/customer-logins`)).logins[0]; await api('POST', `/api/customer-logins/${L.id}/finance`, { on: true });
  await see(desk, 'Dardania'); // sıradaki belgeler okundu
  // 1 telefon
  await phone.goto(B + '/m'); await phone.locator('#u').fill('pellumbi'); await phone.locator('#p').fill(cl.password); await phone.locator('button[type=submit]').click(); await both('01-telefon-fatura', 'Fatura çek');
  const [fc] = await Promise.all([phone.waitForEvent('filechooser'), phone.getByRole('button', { name: 'Z raporu çek' }).click()]); await fc.setFiles({ name: 'z.jpg', mimeType: 'image/jpeg', buffer: zjpg }); await see(phone, 'Gönderildi. Muhasebecin'); await phone.waitForTimeout(500); await both('02-telefon-gonderildi', 'Gönderdiklerin');
  // 2 büro
  await until(async () => (await api('GET', '/api/overview')).queue.length === 3, '3 bekleyen belge'); await go('#/bugun'); await desk.reload(); await see(desk, P('3 belge onay bekliyor')); await desk.waitForTimeout(8000); await desk.reload(); await see(desk, 'Dardania'); await shot(desk, '03-bugun');
  await desk.getByRole('button', { name: P('İncelemeye başla') }).click(); await see(desk, P('alan dolduruldu')); await desk.locator('label.opt', { hasText: P('KDV indirilir') }).click(); await desk.waitForTimeout(900); await shot(desk, '04-okuma');
  await desk.getByRole('button', { name: P('Onayla ve deftere işle') }).click(); await see(desk, P('deftere işlendi')); await see(desk, P('alan dolduruldu')); await see(desk, P('daha önce')).catch(() => {}); await desk.waitForTimeout(1200);
  await see(desk, P('Mükerrer fatura')); await desk.locator('.msg.err').first().evaluate((e) => e.scrollIntoView({ block: 'center' })); await shot(desk, '05-mukerrer'); 
  await desk.getByRole('button', { name: P('Geri gönder') }).click(); await desk.locator('dialog input').first().fill('Kjo faturë është dërguar më parë'); await desk.locator('dialog input[type=checkbox]').uncheck(); await desk.locator('dialog').getByRole('button', { name: P('Geri gönder') }).click();
  await see(desk, P('Raporun günü')); await see(desk, P('dolduruldu')); await desk.waitForTimeout(1200); await shot(desk, '06-z-raporu'); await desk.getByRole('button', { name: { sq: /regjistro/i, en: /post/i, tr: /işle/ }[dil] }).first().click(); await see(desk, P('satışı deftere işlendi')); await desk.waitForTimeout(500);
  await go(F + '/satis-dosya'); await desk.locator('input[type=file]').first().setInputFiles(join(app, 'samples/kasa-satis.csv')); await see(desk, P('Alınacak gün')); await shot(desk, '07-kasa'); const imp = desk.getByRole('button', { name: { sq: /ditë në libër/, en: /days to the ledger/, tr: /günü deftere işle/ }[dil] }); console.log(await imp.innerText()); await imp.click(); await see(desk, P('satış deftere işlendi'));
  await go(F + '/banka'); await see(desk, P('Öneri')); await shot(desk, '08-banka');
  await go(F + '/bordro'); await see(desk, P('Net ücret')); await desk.getByRole('button', { name: P('Bordroyu kaydet') }).click(); await see(desk, P('Bordro kâğıtları')); await desk.waitForTimeout(6000); await shot(desk, '09-bordro');
  await go(F + '/kdv'); await see(desk, P('KDV')); await shot(desk, '10-kdv'); await shot(desk, '10-kdv-tam', { fullPage: true });
  await go(F + '/vergi'); await see(desk, P('Ücret listesi')); await desk.getByRole('button', { name: P('Son kontrol ve onay') }).first().click(); await desk.locator('dialog').waitFor(); await shot(desk, '11-onay'); await desk.locator('dialog input[type=password]').fill(PW); await desk.locator('dialog').getByRole('button', { name: P('Onayla') }).click(); await see(desk, P('Onaylandı, yüklenmesi')); await desk.waitForTimeout(6000); await shot(desk, '12-onaylandi');
  await go(F + '/arsiv'); await shot(desk, '13-arsiv');
  await go(F + '/ozet'); await see(desk, P('Son altı ay')); await shot(desk, '14-ozet'); await desk.keyboard.press('Control+k'); await desk.locator('dialog.ara input').fill('dardania'); await see(desk, 'DM-3381'); await desk.waitForTimeout(500); await shot(desk, '15-ara'); await desk.keyboard.press('Escape');
  // 3 telefonda sonuç
  await phone.reload(); await phone.waitForTimeout(500); await phone.locator('.mtabs button').nth(1).click(); await phone.waitForTimeout(700); await both('20-telefon-durum', 'Gelir');
  await phone.locator('.mtabs button').nth(2).click(); await see(phone, 'çalışan'); await phone.locator('.rowbtn').first().click(); await see(phone, 'Temel ücret');
  await shot(phone, '21-telefon-bordro-tr'); for (const [l, X] of [['en', EN], ['sq', SQ]]) { await phone.getByRole('button', { name: DUGME[l] }).click(); await phone.waitForTimeout(700); await phone.locator('.rowbtn').first().click(); await see(phone, X['Temel ücret']); await shot(phone, '21-telefon-bordro-' + l); }
  await phone.locator('.mtabs button').nth(3).click(); await see(phone, 'Kërko nga kontabilisti'); await phone.locator('#in').fill('për bankën'); await phone.locator('select').selectOption('certificate'); await phone.locator('form button[type=submit]').click(); await see(phone, 'Kërkesa i shkoi'); const ask = (await api('GET', `/api/companies/${id}/asks`)).asks[0]; await api('POST', `/api/companies/${id}/asks/${ask.id}/answer`, { reject: false, reply: 'Vërtetimi është gati, mund ta merrni nesër.' }); await phone.reload(); await phone.waitForTimeout(800);
  await both('23-telefon-sonuc', 'Onaylandı'); await phone.locator('.mtabs button').nth(3).click(); await see(phone, 'Yanıtlandı'); await both('22-telefon-istek', 'Yanıtlandı');
  if (errs.length) throw new Error('Sayfa hatası: ' + errs.join(' | '));
  console.log('TAMAM');
} catch (e) { if (br) for (const c of br.contexts()) for (const p of c.pages()) await p.screenshot({ path: join(out, `HATA-${c.pages().indexOf(p)}-${br.contexts().indexOf(c)}.png`) }).catch(() => {}); throw e; } finally { await br?.close(); srv.kill(); }
