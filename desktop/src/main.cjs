'use strict';
// Masaüstü (Electron kabuğu). Tüm iş sunucuda; bu uygulama sunucuyu başlatır ve ofis arayüzünü pencerede gösterir.
const { app, BrowserWindow, Menu, dialog, shell, session, clipboard } = require('electron');
const { spawn } = require('node:child_process');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { genPassword, freePort, waitForHealth, lanAddresses, isSameOrigin, isSafeExternal, resolvePaths, swapDirs, pickBackupDir } = require('./lib.cjs');
const atk = require('./atk.cjs');
const { ad: AD } = require('./ad.json'); // görünen ad (docs/AD.md). Veri klasörü package.json "name" değerinden gelir ve DEĞİŞMEZ.

const { serverEntry: SERVER_ENTRY } = resolvePaths({ isPackaged: app.isPackaged, resourcesPath: process.resourcesPath, appDirEnv: process.env.MUHASEBE_APP_DIR, dirname: __dirname, join: path.join });

const TUNNEL_PORT = 47821; // sabit: Cloudflare ayarında bu numara yazılı (docs/BURO_DISI_ERISIM.md)

let win = null;
let child = null;
let port = 0;
let quitting = false;
let restarts = 0;
let logFd = null;
let dataDir = '';
let backupDir = '';
let logPath = '';

function fail(title, detail) {
  dialog.showErrorBox(title, detail);
  quitting = true;
  stopChild().finally(() => app.exit(1));
}

function stopChild() {
  return new Promise((resolve) => {
    if (!child || child.exitCode !== null) return resolve();
    const c = child;
    const t = setTimeout(() => { try { c.kill('SIGKILL'); } catch { /* zaten bitti */ } }, 5000);
    c.once('exit', () => { clearTimeout(t); resolve(); });
    try { c.kill('SIGTERM'); } catch { resolve(); }
  });
}

function startServer(extraEnv) {
  const env = { ...process.env, ...extraEnv, ELECTRON_RUN_AS_NODE: '1', HOST: '0.0.0.0', PORT: String(port), DATA_DIR: dataDir, BACKUP_DIR: backupDir, LAN_PHONE_ONLY: '1', TUNNEL_PORT: String(TUNNEL_PORT) };
  delete env.ELECTRON_NO_ATTACH_CONSOLE;
  child = spawn(process.execPath, [SERVER_ENTRY], { env, stdio: ['ignore', logFd, logFd], windowsHide: true });
  child.on('exit', (code, sig) => {
    if (quitting) return;
    if (restarts < 1) {
      restarts++;
      fs.writeSync(logFd, `\n[masaüstü] sunucu beklenmedik kapandı (kod=${code}, sinyal=${sig}); yeniden başlatılıyor\n`);
      startServer({});
    } else {
      fail('Sunucu çalışmıyor', `Sunucu iki kez beklenmedik biçimde kapandı.\nGünlük: ${logPath}`);
    }
  });
}

function createWindow() {
  const origin = `http://127.0.0.1:${port}`;
  win = new BrowserWindow({
    width: 1360, height: 900, minWidth: 980, minHeight: 640, title: AD,
    backgroundColor: '#f4f6f9',
    webPreferences: { preload: path.join(__dirname, 'preload.cjs'), contextIsolation: true, nodeIntegration: false, sandbox: true, webSecurity: true, spellcheck: false },
  });
  // Başka köke gezinme ve yeni pencere engeli; harici http(s) bağlantı varsayılan tarayıcıda.
  win.webContents.on('will-navigate', (e, url) => { if (!isSameOrigin(url, origin)) e.preventDefault(); });
  win.webContents.setWindowOpenHandler(({ url }) => {
    if (isSafeExternal(url) && !isSameOrigin(url, origin)) shell.openExternal(url);
    return { action: 'deny' };
  });
  win.loadURL(origin + '/');
  win.on('closed', () => { win = null; atk.close(); });
}

function showPhoneInfo() {
  const addrs = lanAddresses(os.networkInterfaces());
  const lines = addrs.length
    ? addrs.map((a) => `http://${a.address}:${port}   (${a.name})`).join('\n')
    : 'Özel ağ adresi bulunamadı. Bilgisayarın Wi-Fi/Ethernet bağlantısını kontrol edin.';
  const r = dialog.showMessageBoxSync(win, {
    type: 'info', title: 'Telefon bağlantısı', buttons: ['Tamam', 'İlk adresi kopyala'], defaultId: 0,
    message: 'Mobil uygulamada "Sunucu adresi" olarak şunu girin:',
    detail: `${lines}\n\nTelefon bu bilgisayarla AYNI Wi-Fi ağında olmalı. Bağlanamazsa Windows/macOS güvenlik duvarında bu uygulamaya izin verin.\nMüşteri hesabı: panelde Müşteriler → "Hesap oluştur" (kullanıcı adı + parola).`,
  });
  if (r === 1 && addrs[0]) clipboard.writeText(`http://${addrs[0].address}:${port}`);
}

async function showTunnelInfo() {
  const open = await fetch(`http://127.0.0.1:${TUNNEL_PORT}/api/health`, { signal: AbortSignal.timeout(2000) }).then((r) => r.ok, () => false);
  const r = dialog.showMessageBoxSync(win, {
    type: 'info', title: 'Büro dışından erişim', buttons: ['Tamam', 'Adresi kopyala'], defaultId: 0,
    message: 'Cloudflare tünelinde "Service URL" olarak şunu yazın:',
    detail: `http://localhost:${TUNNEL_PORT}   (${open ? 'kapı çalışıyor' : 'KAPI AÇILAMADI: numarayı başka bir program kullanıyor olabilir, bilgisayarı yeniden başlatın'})\n\nBu kapı yalnız telefon sayfalarını açar; büro paneli internetten görünmez. Tünel kurulmadıkça dışarıya hiçbir şey açılmaz.\nAdımlar: kurulum klasöründeki BURO_DISI_ERISIM.md dosyası. Bu bilgisayar kapalıyken müşteriler bağlanamaz.`,
  });
  if (r === 1) clipboard.writeText(`http://localhost:${TUNNEL_PORT}`);
}

// Veri silinmez: eski klasör yedek adıyla YERİNDE bırakılır, uygulama yeni boş veriyle açılır (saklama kararı).
async function backupAndReset() {
  const r = dialog.showMessageBoxSync(win, {
    type: 'warning', buttons: ['Vazgeç', 'Yedekle ve yeni başlat'], defaultId: 0, cancelId: 0,
    message: 'Mevcut veri yedek klasörüne taşınsın ve boş veriyle yeni başlansın mı?',
    detail: 'Hiçbir veri silinmez; eski veri "data-yedek-…" klasöründe kalır. Parolanızı unuttuysanız bunun yerine "Parolamı unuttum" seçeneğini kullanın.',
  });
  if (r !== 1) return;
  quitting = true;
  await stopChild();
  try {
    const stamp = new Date().toISOString().replace(/[:.]/g, '-');
    fs.renameSync(dataDir, `${dataDir}-yedek-${stamp}`);
  } catch (e) {
    dialog.showErrorBox('Yedekleme başarısız', String(e && e.message));
    app.exit(1);
    return;
  }
  app.relaunch();
  app.exit(0);
}

/** Sunucu betiğini çalıştırır. Sırlar yalnız ortam değişkeniyle geçer; komut satırına ve günlüğe yazılmaz. */
function runScript(name, args, env) {
  return new Promise((resolve) => {
    const p = spawn(process.execPath, [path.join(path.dirname(SERVER_ENTRY), '..', 'scripts', name), ...args], { env: { ...process.env, ...env, ELECTRON_RUN_AS_NODE: '1' }, windowsHide: true });
    let err = '';
    p.stderr.on('data', (d) => { err += d; });
    p.on('error', (e) => resolve({ ok: false, message: e.message }));
    p.on('exit', (code) => resolve({ ok: code === 0, message: (err.match(/HATA: (.*)/) || [])[1] || `Çıkış kodu ${code}` }));
  });
}

async function resetPassword() {
  const r = dialog.showMessageBoxSync(win, {
    type: 'warning', buttons: ['Vazgeç', 'Yeni parola oluştur'], defaultId: 0, cancelId: 0,
    message: 'Büro parolası sıfırlansın mı?', detail: 'Verileriniz aynen kalır. Yeni parola oluşturulur, iki adımlı giriş kapatılır ve açık oturumlar sonlanır.',
  });
  if (r !== 1) return;
  const pw = genPassword();
  const x = await runScript('parola-sifirla.mjs', [dataDir], { YENI_PAROLA: pw });
  if (!x.ok) { dialog.showErrorBox('Parola sıfırlanamadı', x.message); return; }
  dialog.showMessageBoxSync(win, { type: 'info', buttons: ['Kopyala ve devam et'], message: 'Yeni parola', detail: `Parola: ${pw}\n\nBu parola yalnız şimdi gösterilir. Girişten sonra "Güvenlik ve yedek" bölümünden değiştirebilirsiniz.` });
  clipboard.writeText(pw);
  if (win) win.reload();
}

// Önce ayrı klasöre açılıp doğrulanır; ancak başarılıysa mevcut veri kenara alınır (silinmez) ve yer değiştirir.
async function restoreFromBackup() {
  const pick = dialog.showOpenDialogSync(win, { title: `Yedek klasörünü seçin (${path.basename(backupDir)})`, defaultPath: backupDir, properties: ['openDirectory'] });
  if (!pick) return;
  const r = dialog.showMessageBoxSync(win, {
    type: 'warning', buttons: ['Vazgeç', 'Kodu kopyaladım, geri yükle'], defaultId: 0, cancelId: 0,
    message: 'Kurtarma kodunu şimdi kopyalayın (Ctrl+C)', detail: 'Kod panodan okunur. Klasördeki en yeni yedek geri yüklenir. Mevcut veriler silinmez, "data-yedek-…" klasöründe kalır.',
  });
  if (r !== 1) return;
  const stamp = new Date().toISOString().replace(/[:.]/g, '-');
  const fresh = `${dataDir}-geri-${stamp}`;
  const x = await runScript('geri-yukle.mjs', [pick[0], fresh], { KURTARMA_KODU: clipboard.readText() });
  if (!x.ok) { dialog.showErrorBox('Geri yüklenemedi (mevcut verilere dokunulmadı)', x.message); return; }
  quitting = true;
  await stopChild();
  try { swapDirs(fs, dataDir, fresh, `${dataDir}-yedek-${stamp}`); } catch (e) {
    dialog.showErrorBox('Geri yükleme tamamlanamadı', `${e && e.message}\nGeri yüklenen veri: ${fresh}`);
    app.exit(1);
    return;
  }
  app.relaunch();
  app.exit(0);
}

function buildMenu() {
  Menu.setApplicationMenu(Menu.buildFromTemplate([
    { label: 'Dosya', submenu: [{ role: 'quit', label: 'Çıkış' }] },
    { label: 'Görünüm', submenu: [{ role: 'reload', label: 'Yenile' }, { role: 'togglefullscreen', label: 'Tam ekran' }, { role: 'zoomIn', label: 'Yakınlaştır' }, { role: 'zoomOut', label: 'Uzaklaştır' }, { role: 'resetZoom', label: 'Boyut sıfırla' }] },
    { label: 'Telefon', submenu: [{ label: 'Telefon bağlantı adresi…', click: showPhoneInfo }, { label: 'Büro dışından erişim…', click: showTunnelInfo }] },
    { label: 'Yardım', submenu: [
      { label: 'Günlük klasörünü aç', click: () => shell.showItemInFolder(logPath) },
      { label: 'Veri klasörünü aç', click: () => shell.openPath(dataDir) },
      { label: 'Yedek klasörünü aç', click: () => { fs.mkdirSync(backupDir, { recursive: true }); shell.openPath(backupDir); } },
      { label: 'Yedekten geri yükle…', click: restoreFromBackup },
      { label: 'Parolamı unuttum…', click: resetPassword },
      { label: 'Verileri yedekle ve yeni başlat…', click: backupAndReset },
      { label: 'Hakkında', click: () => dialog.showMessageBox(win, { type: 'info', message: `${AD} masaüstü (deneme sürümü)`, detail: `Sürüm ${app.getVersion()} · Sahte veri kullanın.` }) },
    ] },
  ]));
}

async function main() {
  if (!app.requestSingleInstanceLock()) { app.quit(); return; }
  app.on('second-instance', () => { if (win) { if (win.isMinimized()) win.restore(); win.focus(); } });

  await app.whenReady();
  session.defaultSession.setPermissionRequestHandler((_wc, _perm, cb) => cb(false)); // kamera/konum/bildirim vb. istekleri reddet

  dataDir = path.join(app.getPath('userData'), 'data');
  logPath = path.join(app.getPath('userData'), 'server.log');
  backupDir = process.env.MUHASEBE_BACKUP_DIR || pickBackupDir(fs, path, app.getPath('documents'), app.getPath('userData'), AD);
  try {
    fs.mkdirSync(dataDir, { recursive: true });
    fs.accessSync(dataDir, fs.constants.W_OK);
    logFd = fs.openSync(logPath, 'a');
  } catch (e) { return fail('Veri klasörü yazılamıyor', `${dataDir}\n${e && e.message}`); }
  if (!fs.existsSync(SERVER_ENTRY)) return fail('Sunucu dosyası bulunamadı', SERVER_ENTRY);

  const firstRun = !fs.existsSync(path.join(dataDir, 'muhasebe.db'));
  const extra = {};
  let password = '';
  if (firstRun) {
    password = process.env.MUHASEBE_PASSWORD || genPassword();
    extra.DEMO_PASSWORD = password;
    const seed = process.env.MUHASEBE_SEED === '1' ? 1 : process.env.MUHASEBE_SEED === '0' ? 0
      : dialog.showMessageBoxSync({ type: 'question', buttons: ['Boş başla', 'Örnek (sahte) verilerle başla'], defaultId: 1, cancelId: 0, message: 'İlk açılış', detail: 'Sunum için örnek firmalar, bir açılış mizanı ve örnek faturalar yüklensin mi? (Tamamı sahte veridir.)' });
    if (seed === 1) extra.DEMO_SEED = '1';
  }

  const portFile = path.join(app.getPath('userData'), 'port.txt');
  let lastPort = 0;
  try { lastPort = Number(fs.readFileSync(portFile, 'utf8').trim()); } catch { /* ilk açılış */ }
  try { port = await freePort(lastPort); } catch (e) { return fail('Boş port bulunamadı', String(e && e.message)); }
  try { fs.writeFileSync(portFile, String(port)); } catch { /* kritik değil: sonraki açılışta port değişebilir */ }
  startServer(extra);
  const ready = await waitForHealth(`http://127.0.0.1:${port}/api/health`, { isAlive: () => child && child.exitCode === null });
  if (!ready) return fail('Sunucu başlatılamadı', `Sunucu 30 saniyede hazır olmadı.\nGünlük: ${logPath}`);

  buildMenu();
  atk.install(() => win, `http://127.0.0.1:${port}`, app.getPath('userData'));
  createWindow();
  if (firstRun && !process.env.MUHASEBE_NO_DIALOG) {
    dialog.showMessageBoxSync(win, {
      type: 'info', title: 'Giriş bilgileriniz', buttons: ['Kopyala ve devam et'], defaultId: 0,
      message: 'Büro girişi', detail: `E-posta: muhasebeci@demo.local\nParola: ${password}\n\nBu parola yalnız şimdi gösterilir (kaydedilmez). Kaydettiğinizden emin olun. Unutursanız Yardım → "Parolamı unuttum".`,
    });
    clipboard.writeText(password);
  }
  if (process.env.MUHASEBE_TEST_ADDR_FILE) fs.writeFileSync(process.env.MUHASEBE_TEST_ADDR_FILE, `http://127.0.0.1:${port}`);
}

app.on('before-quit', (e) => {
  if (quitting) return;
  quitting = true;
  if (child && child.exitCode === null) { e.preventDefault(); stopChild().finally(() => app.quit()); }
});
app.on('window-all-closed', () => app.quit());
main().catch((e) => fail('Beklenmeyen hata', String((e && e.stack) || e)));
