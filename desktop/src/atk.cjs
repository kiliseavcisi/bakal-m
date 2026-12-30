'use strict';
// ATK yardımlı gönderim penceresi (docs/SATIS_VE_ATK_V5.md §2D). Girişi, doğrulama yazısını ve göndermeyi muhasebeci yapar.
const { app, BrowserWindow, WebContentsView, ipcMain, session, shell } = require('electron');
const crypto = require('node:crypto'); const fs = require('node:fs'); const os = require('node:os'); const path = require('node:path');
const R = require('./atk-kural.cjs');
const SIDE = 380; const PREFIX = 'defteri-atk-'; const WORLD = 971;
const TEST = app.isPackaged ? '' : (process.env.MUHASEBE_ATK_TEST_ORIGIN || ''); const START = TEST ? `${TEST}/` : R.START;
let cur = null;

/** Önceki açılıştan kalan geçici dosyalar (program ortada kapanmışsa) silinir. */
function sweep() { try { for (const n of fs.readdirSync(os.tmpdir())) if (n.startsWith(PREFIX)) fs.rmSync(path.join(os.tmpdir(), n), { recursive: true, force: true }); } catch { /* sonraki açılışta */ } }

function open(parent, rawJob, bytes) {
  if (cur) { cur.win.focus(); throw new Error('ATK penceresi zaten açık. Firma değişecekse önce onu kapatın.'); }
  const { job, data, fileName } = R.cleanJob(rawJob, bytes);
  let dir = '', file = ''; if (data) { dir = fs.mkdtempSync(path.join(os.tmpdir(), PREFIX)); file = path.join(dir, fileName); fs.writeFileSync(file, data, { mode: 0o600 }); }
  const ses = session.fromPartition(`atk-${crypto.randomUUID()}`); // "persist:" yok: çerez ve oturum yalnız bellekte
  ses.setPermissionRequestHandler((_w, _p, cb) => cb(false));
  const win = new BrowserWindow({ width: 1440, height: 920, minWidth: 1040, minHeight: 640, title: 'ATK gönderimi', backgroundColor: '#ffffff', webPreferences: { preload: path.join(__dirname, 'atk-panel-preload.cjs'), contextIsolation: true, nodeIntegration: false, sandbox: true } });
  win.setMenuBarVisibility(false);
  const view = new WebContentsView({ webPreferences: { session: ses, contextIsolation: true, nodeIntegration: false, sandbox: true, webSecurity: true, spellcheck: false } }); const wc = view.webContents;
  win.contentView.addChildView(view); const fit = () => { const b = win.getContentBounds(); view.setBounds({ x: SIDE, y: 0, width: Math.max(0, b.width - SIDE), height: b.height }); }; fit(); win.on('resize', fit);
  const S = { job, hasFile: !!file, address: '', state: 'Sayfa açılıyor.', tone: '', placed: false, ref: '', busy: false }; const say = (p) => { Object.assign(S, p); if (!win.isDestroyed()) win.webContents.send('atk:durum', S); };
  const me = cur = { win, parent, job };
  const guard = (e, url) => { if (!R.allowed(url, TEST)) { e.preventDefault(); say({ tone: 'warn', state: 'ATK dışındaki bir adrese geçiş engellendi.' }); } };
  wc.on('will-navigate', guard); wc.on('will-redirect', (e, url, _i, main) => { if (main) guard(e, url); });
  wc.setWindowOpenHandler(({ url }) => { if (R.allowed(url, TEST)) setImmediate(() => { if (!wc.isDestroyed()) wc.loadURL(url).catch(() => {}); }); return { action: 'deny' }; });
  win.webContents.on('will-navigate', (e) => e.preventDefault()); win.webContents.setWindowOpenHandler(() => ({ action: 'deny' }));
  const look = async () => { const forms = R.periodForms(job.period); return wc.executeJavaScriptInIsolatedWorld(WORLD, [{ code: `(${R.inspect})(${JSON.stringify(R.MARKS)},${JSON.stringify(job.taxId)},${JSON.stringify(forms)})` }]); };
  wc.on('did-navigate', () => say({ address: safeHost(wc.getURL()), placed: false }));
  wc.on('did-fail-load', (_e, code, _d, _u, main) => { if (main && code !== -3) say({ tone: 'err', state: 'ATK sitesi açılamadı. İnternetinizi denetleyin ya da siteyi tarayıcınızda açıp dosyayı elle yükleyin.' }); });
  const watch = async () => { if (S.busy) return; try { const f = await look(); if (f.done) say({ tone: 'ok', ref: f.ref.join(' / '), state: f.ref.length ? 'ATK başarı iletisi gösterdi. Numarayı sayfadakiyle karşılaştırıp kaydedin.' : 'ATK başarı iletisi gösterdi. Numarayı sayfadan alıp kaydedin.' });
    else if (f.ref.length) say({ tone: '', ref: f.ref.join(' / '), state: 'Sayfada bir UNIREF numarası var. Gönderim şimdi tamamlandıysa kaydedin.' }); else if (f.password) say({ tone: '', state: 'Giriş yapın. Parolanızı program görmez ve saklamaz.' }); else if (!S.placed && S.tone !== 'warn') say({ tone: '', state: S.hasFile ? `"${job.page}" yükleme sayfasını açın, sonra "Dosyayı yerleştir" deyin.` : `"${job.page}" sayfasını açın, rakamları kutu numarasına göre yazın.` }); } catch { /* sayfa değişti */ } };
  wc.on('did-finish-load', watch); wc.on('did-navigate-in-page', () => { setTimeout(() => { if (!wc.isDestroyed()) void watch(); }, 800); });

  async function place() {
    if (!file || S.busy) return; say({ busy: true });
    const stop = (why) => say({ busy: false, placed: false, tone: 'warn', state: `${why} Hiçbir şey değiştirmedim. İsterseniz dosyayı elle seçin.` });
    try {
      if (wc.isLoading()) return stop('Sayfa hâlâ açılıyor.');
      let f = await look(); let why = R.decide(wc.getURL(), f, job, TEST); if (why) return stop(why);
      let period = f.period.length === 1; // tek karşılık yoksa dönemi muhasebeci seçer
      if (period && !f.period[0].on) { await wc.executeJavaScriptInIsolatedWorld(WORLD, [{ code: `(${R.choose})(${f.period[0].s},${f.period[0].i})` }]); await settle(wc); f = await look(); why = R.decide(wc.getURL(), f, job, TEST); if (why) return stop(`Dönem seçilince sayfa değişti: ${why}`); period = f.period.length === 1 && f.period[0].on; }
      const d = wc.debugger; d.attach('1.3');
      try { const { root } = await d.sendCommand('DOM.getDocument'); const { nodeIds } = await d.sendCommand('DOM.querySelectorAll', { nodeId: root.nodeId, selector: 'input[type=file]:not([disabled])' }); if (nodeIds.length !== 1) return stop('Sayfa değişti.'); await d.sendCommand('DOM.setFileInputFiles', { nodeId: nodeIds[0], files: [file] }); } finally { try { d.detach(); } catch { /* sayfa kapandı */ } }
      await settle(wc); f = await look(); if (f.fileName !== fileName) return say({ busy: false, placed: false, tone: 'warn', state: 'Dosyanın seçildiğini doğrulayamadım. Sayfada dosya adını denetleyin, yoksa elle seçin.' });
      say({ busy: false, placed: true, tone: 'ok', state: `Dosya yerleşti.${period ? ' Dönem seçildi.' : ' Dönemi siz seçin.'}${job.correction ? ' Bu bir düzeltme, "Korrigjim" seçin.' : ''} Rakamları karşılaştırın, sonra gönderme düğmesine siz basın.` });
    } catch { stop('Sayfa okunamadı.'); }
  }
  const on = (ch, fn) => ipcMain.on(ch, (e) => { if (e.sender === win.webContents) fn(); });
  const CH = { 'atk:hazir': () => say({}), 'atk:yerlestir': () => { void place(); }, 'atk:klasor': () => { if (file) shell.showItemInFolder(file); }, 'atk:tarayici': () => shell.openExternal(R.START), 'atk:bas': () => { wc.loadURL(START).catch(() => {}); },
    'atk:kaydet': async () => { try { const f = await look(); if (f.ref.length) S.ref = f.ref.join(' / '); } catch { /* numara elle yazılır */ } if (!parent.isDestroyed()) { parent.webContents.send('atk:numara', { companyId: job.companyId, filingId: job.filingId, title: job.title, ref: S.ref }); parent.focus(); } } };
  for (const [ch, fn] of Object.entries(CH)) on(ch, fn);
  win.on('closed', () => {
    for (const ch of Object.keys(CH)) ipcMain.removeAllListeners(ch); if (cur === me) cur = null;
    try { if (!wc.isDestroyed()) wc.close(); } catch { /* kapandı */ } void ses.clearStorageData().catch(() => {}); void ses.clearCache().catch(() => {});
    if (dir) try { fs.rmSync(dir, { recursive: true, force: true }); } catch { /* açılışta silinir */ }
  });
  win.loadFile(path.join(__dirname, 'atk-panel.html')); wc.loadURL(START).catch(() => {});
}
const safeHost = (u) => { try { return new URL(u).host; } catch { return ''; } };
/** Sayfanın durulmasını bekler (seçim sonrası yeniden yüklenebilir). En çok 10 sn. */
async function settle(wc) { await new Promise((r) => setTimeout(r, 700)); for (let i = 0; i < 40 && !wc.isDestroyed() && wc.isLoading(); i++) await new Promise((r) => setTimeout(r, 250)); }

/** Yalnız büro panelinin kendi sayfasından gelen çağrı kabul edilir. */
function install(getWin, origin) {
  sweep();
  ipcMain.handle('atk:ac', (e, job, bytes) => { const w = getWin(); if (!w || e.sender !== w.webContents || new URL(e.senderFrame.url).origin !== origin) throw new Error('İzin yok'); try { open(w, job, bytes); return { ok: true }; } catch (x) { return { ok: false, message: x.message }; } });
}
const close = () => { if (cur && !cur.win.isDestroyed()) cur.win.close(); };
module.exports = { install, close };
