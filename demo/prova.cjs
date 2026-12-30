'use strict';
// Masaüstü programında "Prova yap" akışını iki dilde çalıştırıp ekranını çeker (belge: DEMO_VE_SUNUM.md). Gerçek ATK sitesine bağlanmaz.
// Kullanım: xvfb-run node prova.cjs ELECTRON_IKILISI DEPO_KLASORU CIKTI   (DEPO_KLASORU: içinde app/ ve desktop/ olan kopya)
const fs = require('node:fs'), os = require('node:os'), path = require('node:path'); const { _electron } = require('playwright');
const [, , exe, repo, out] = process.argv; if (!out) throw new Error('Kullanım: prova.cjs ELECTRON DEPO CIKTI'); fs.mkdirSync(out, { recursive: true });
const PW = 'deneme-parola-2026'; const { ceviri } = require(path.resolve(repo, 'desktop/src/dil-kopya.js'));
(async () => { for (const dil of ['tr', 'sq']) {
  const S = (x) => { const v = dil === 'tr' ? x : ceviri('sq', x); if (dil === 'sq' && v === x) throw new Error('Çeviri yok: ' + x); return v; };
  const home = fs.mkdtempSync(path.join(os.tmpdir(), 'prova-')); const env = { ...process.env, HOME: home, XDG_CONFIG_HOME: home, MUHASEBE_PASSWORD: PW, MUHASEBE_SEED: '1', MUHASEBE_NO_DIALOG: '1' }; delete env.NODE_OPTIONS;
  const el = await _electron.launch({ executablePath: path.resolve(exe), args: [path.resolve(repo, 'desktop'), '--no-sandbox', '--force-device-scale-factor=2'], env });
  try {
    const w = await el.firstWindow(); w.setDefaultTimeout(20000); await w.waitForSelector('input[type=password]'); await w.locator('.dil').getByText(dil === 'sq' ? 'Shqip' : 'Türkçe').click(); await w.fill('input[type=password]', PW); await w.keyboard.press('Enter'); await w.waitForSelector('.strip');
    const id = await w.evaluate(() => [...document.querySelectorAll('select option')].find((o) => /llumbi/.test(o.textContent)).value); await w.evaluate((x) => { location.hash = `#/f/${x}/bordro`; }, id);
    const sv = w.getByText(S('Bordroyu kaydet')); await sv.click(); await sv.waitFor({ state: 'detached' }); await w.evaluate((x) => { location.hash = `#/f/${x}/vergi`; }, id);
    const f = w.locator('.filing', { hasText: S('Ücret listesi') }).first(); await f.getByText(S('Son kontrol ve onay')).click(); await w.fill('dialog input[type=password]', PW); await w.locator('dialog').getByRole('button', { name: S('Onayla'), exact: true }).click(); await f.getByText(S('Prova yap')).waitFor(); await w.waitForTimeout(6000); await w.screenshot({ path: path.join(out, `dugme-${dil}.png`) });
    const [side] = await Promise.all([el.waitForEvent('window', { predicate: (x) => x.waitForURL(/atk-panel\.html/, { timeout: 5000 }).then(() => true, () => false) }), f.getByText(S('Prova yap')).click()]); await side.waitForSelector('#rakam div');
    if (!(await side.isVisible('#prova'))) throw new Error('Pencere prova değil, durduruldu');
    const O = new URL(w.url()).origin; const site = (fn, a) => el.evaluate(({ webContents }, [x, y, o]) => webContents.getAllWebContents().find((c) => c.getURL().startsWith('http://127.0.0.1') && !c.getURL().startsWith(o)).executeJavaScript(`(${x})(${JSON.stringify(y ?? null)})`), [fn.toString(), a, O]);
    const wait = async (re, fn, what) => { for (let i = 0; i < 60; i++) { if (re.test(await fn())) return; await new Promise((r) => setTimeout(r, 250)); } throw new Error('Beklenen olmadı: ' + what + ' / ' + await fn()); };
    const st = () => side.innerText('#durum'), body = () => site(() => document.body.innerText).catch(() => '');
    const snap = async (n) => { await new Promise((r) => setTimeout(r, 500)); const b = await el.evaluate(async ({ BrowserWindow, webContents }, o) => { const c = webContents.getAllWebContents().find((y) => y.getURL().startsWith('http://127.0.0.1') && !y.getURL().startsWith(o)); const p = BrowserWindow.getAllWindows().find((x) => x.contentView.children.length && x.webContents.getURL().includes('atk-panel')); const g = p.contentView.children.map((v) => v.getBounds()); return { side: (await p.webContents.capturePage()).toPNG().toString('base64'), site: (await c.capturePage()).toPNG().toString('base64'), g }; }, O); fs.writeFileSync(path.join(out, `${n}-yan-${dil}.png`), Buffer.from(b.side, 'base64')); fs.writeFileSync(path.join(out, `${n}-site-${dil}.png`), Buffer.from(b.site, 'base64')); console.log(n, dil, JSON.stringify(b.g)); };
    await wait(/PROVA/, body, 'prova sayfası'); await site(() => { document.querySelector('[type=password]').value = 'x'; document.querySelector('form button').click(); }); await wait(/Deklarimet/, body, 'menü'); await site(() => { [...document.querySelectorAll('nav a')].find((a) => /Pagave/.test(a.textContent)).click(); }); await wait(/Skedari/, body, 'dosya sayfası');
    await side.click('#yerlestir'); await wait(dil === 'tr' ? /Dosya yerleşti/ : /Skedari u vendos/i, st, 'dosya yerleşti'); await snap('prova');
    await site(() => document.querySelector('form button').click()); await wait(/sukses/, body, 'sonuç'); await snap('prova-son'); console.log(dil, await st());
  } catch (e) { for (const p of el.windows()) console.error(p.url(), (await p.innerText('body').catch(() => '')).slice(0, 700)); throw e; } finally { await el.close(); fs.rmSync(home, { recursive: true, force: true }); }
} console.log('TAMAM'); })().catch((e) => { console.error(e); process.exit(1); });
