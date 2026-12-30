'use strict';
// Defteri Yönetim (satıcı). MÜŞTERİYE VERİLMEZ. docs/ABONELIK_YONETIMI_V10.md. Ağ bağlantısı yoktur.
const { app, BrowserWindow, Menu, clipboard, dialog, ipcMain, powerMonitor, protocol, session } = require('electron');
const fs = require('node:fs');
const path = require('node:path');
const { pathToFileURL } = require('node:url');

const AD = 'Defteri Yönetim'; const IDLE = 15 * 60_000;
const EKRAN = path.join(__dirname, '..', 'ekran');
const ORTAK = app.isPackaged ? path.join(__dirname, '..', 'ortak') : path.join(__dirname, '..', '..', 'app', 'public');
const FILES = { '/': [EKRAN, 'index.html'], '/ekran.js': [EKRAN, 'ekran.js'], '/ekran.css': [EKRAN, 'ekran.css'], '/style.css': [ORTAK, 'style.css'], '/fonts/instrument-sans-latin.woff2': [ORTAK, 'fonts/instrument-sans-latin.woff2'], '/fonts/instrument-sans-latin-ext.woff2': [ORTAK, 'fonts/instrument-sans-latin-ext.woff2'], '/logo/logo.svg': [ORTAK, 'logo/logo.svg'] };
const TUR = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.css': 'text/css; charset=utf-8', '.svg': 'image/svg+xml', '.woff2': 'font/woff2' };
const CSP = "default-src 'none'; script-src 'self'; style-src 'self'; font-src 'self'; img-src 'self'; base-uri 'none'; form-action 'none'";
for (const s of ['disable-component-update', 'disable-background-networking', 'disable-domain-reliability', 'no-pings']) app.commandLine.appendSwitch(s); // Chromium'un kendi istekleri de kapalı
app.commandLine.appendSwitch('lang', 'tr'); // tarih kutuları gün.ay.yıl
app.commandLine.appendSwitch('host-resolver-rules', 'MAP * ~NOTFOUND'); // hiçbir ad çözülmez: dışarıya bağlantı kurulamaz
protocol.registerSchemesAsPrivileged([{ scheme: 'defteri', privileges: { standard: true, secure: true } }]);

let win = null; let is = null; let last = Date.now();
if (!app.requestSingleInstanceLock()) app.quit();
else {
  app.on('second-instance', () => { if (win) { if (win.isMinimized()) win.restore(); win.focus(); } });
  app.on('window-all-closed', () => { is?.kilitle(); app.quit(); });
  app.whenReady().then(start).catch((e) => { dialog.showErrorBox(AD, `Program açılamadı: ${e.message}`); app.exit(1); });
}

function lock() { if (is?.data) { is.kilitle(); win?.webContents.send('kilitlendi'); } }

/** Dosya yolu gerektiren işler: yolu ekran değil, Windows'un kendi kutusu verir. */
const KUTULU = {
  async yedekKlasoru() { const r = await dialog.showOpenDialog(win, { title: 'Yedek klasörünü seçin (USB bellek gibi ayrı bir yer)', properties: ['openDirectory', 'createDirectory'] }); return r.canceled ? { vazgecti: true } : is.yedekKlasoru({ dir: r.filePaths[0] }); },
  async yedektenAc({ secret, how }) { const r = await dialog.showOpenDialog(win, { title: 'Yedek dosyasını seçin', filters: [{ name: 'Defteri Yönetim yedeği', extensions: ['dfty'] }], properties: ['openFile'] }); return r.canceled ? { vazgecti: true } : is.yedektenAc({ path: r.filePaths[0], secret, how }); },
  async csv() { const text = is.csv(); const r = await dialog.showSaveDialog(win, { title: 'Listeyi kaydet', defaultPath: path.join(app.getPath('documents'), `defteri-aboneler-${is.today()}.csv`), filters: [{ name: 'CSV', extensions: ['csv'] }] }); if (r.canceled) return { vazgecti: true }; fs.writeFileSync(r.filePath, text); return { path: r.filePath }; },
  kopyala({ text }) { clipboard.writeText(String(text ?? '').slice(0, 5000)); return {}; },
};

async function start() {
  const { Kasa, Hata } = await import(pathToFileURL(path.join(__dirname, 'kasa.mjs')).href); const { Yonetim, CAGRI } = await import(pathToFileURL(path.join(__dirname, 'is.mjs')).href);
  is = new Yonetim(new Kasa(app.getPath('userData')));
  const ses = session.defaultSession;
  ses.setPermissionRequestHandler((_w, _p, cb) => cb(false));
  ses.setSpellCheckerEnabled(false);
  ses.webRequest.onBeforeRequest((d, cb) => cb({ cancel: !/^(defteri|devtools):/.test(d.url) }));
  protocol.handle('defteri', async (req) => { const f = FILES[new URL(req.url).pathname]; if (!f) return new Response('yok', { status: 404 }); try { return new Response(await fs.promises.readFile(path.join(...f)), { headers: { 'Content-Type': TUR[path.extname(f[1])], 'Content-Security-Policy': CSP, 'X-Content-Type-Options': 'nosniff' } }); } catch { return new Response('yok', { status: 404 }); } });
  ipcMain.handle('is', async (e, ad, veri) => {
    if (e.senderFrame?.url !== 'defteri://yonetim/') return { hata: 'İzin yok', kod: 'IZIN' };
    last = Date.now(); const v = veri && typeof veri === 'object' ? veri : {};
    try { if (Object.hasOwn(KUTULU, ad)) return { veri: await KUTULU[ad](v) }; if (!CAGRI.includes(ad)) return { hata: 'Bilinmeyen işlem', kod: 'IZIN' }; return { veri: is[ad](v) }; }
    catch (x) { return x instanceof Hata ? { hata: x.message, kod: x.code } : { hata: `Beklenmeyen hata (${x.code ?? x.name}). Değişiklik yapılmadı.`, kod: 'HATA' }; }
  });
  setInterval(() => { if (Date.now() - last > IDLE) lock(); }, 30_000);
  powerMonitor.on('lock-screen', lock); powerMonitor.on('suspend', lock);
  Menu.setApplicationMenu(Menu.buildFromTemplate([{ label: 'Düzen', submenu: [{ role: 'undo', label: 'Geri al' }, { role: 'cut', label: 'Kes' }, { role: 'copy', label: 'Kopyala' }, { role: 'paste', label: 'Yapıştır' }, { role: 'selectAll', label: 'Tümünü seç' }] }, { label: 'Program', submenu: [{ label: 'Kilitle', accelerator: 'CmdOrCtrl+L', click: lock }, { role: 'togglefullscreen', label: 'Tam ekran' }, { role: 'quit', label: 'Çıkış' }] }]));
  win = new BrowserWindow({ width: 1240, height: 860, minWidth: 900, minHeight: 600, title: AD, backgroundColor: '#ffffff', webPreferences: { preload: path.join(__dirname, 'preload.cjs'), contextIsolation: true, nodeIntegration: false, sandbox: true, spellcheck: false, devTools: !app.isPackaged } });
  win.webContents.on('will-navigate', (e) => e.preventDefault()); win.webContents.setWindowOpenHandler(() => ({ action: 'deny' }));
  win.on('closed', () => { win = null; });
  await win.loadURL('defteri://yonetim/');
}
