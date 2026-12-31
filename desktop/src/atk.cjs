'use strict';
// ATK yardımlı gönderim penceresi (docs/SATIS_VE_ATK_V5.md §2D). Girişi, doğrulama yazısını ve göndermeyi muhasebeci yapar.
const { app, BrowserWindow, WebContentsView, ipcMain, session, shell } = require('electron');
const crypto = require('node:crypto'); const fs = require('node:fs'); const os = require('node:os'); const path = require('node:path');
const R = require('./atk-kural.cjs'); const { ceviri } = require('./dil-kopya.js');
const SIDE = 380; const PREFIX = 'defteri-atk-'; const WORLD = 971;
const DEV = app.isPackaged ? '' : (process.env.MUHASEBE_ATK_TEST_ORIGIN || ''); const prova = require('./atk-prova.cjs');
let cur = null; let dataDir = '';
/** Öğretilmiş yerler: rakam, parola, firma bilgisi içermez. */
const mapOf = (trial) => { const mapFile = path.join(dataDir, trial ? 'atk-prova-alanlar.json' : 'atk-alanlar.json');
const loadMap = () => { try { return R.cleanMap(JSON.parse(fs.readFileSync(mapFile, 'utf8'))); } catch { return R.cleanMap(null); } };
const saveMap = (m) => { const t = `${mapFile}.yeni`; fs.writeFileSync(t, JSON.stringify(m, null, 1), { mode: 0o600 }); fs.renameSync(t, mapFile); }; return { loadMap, saveMap }; };

/** Önceki açılıştan kalan geçici dosyalar (program ortada kapanmışsa) silinir. */
function sweep() { try { for (const n of fs.readdirSync(os.tmpdir())) if (n.startsWith(PREFIX)) fs.rmSync(path.join(os.tmpdir(), n), { recursive: true, force: true }); } catch { /* sonraki açılışta */ } }

/** fake: prova sunucusu. Verilmişse pencere yalnız ona gider, gerçek site bu pencerede hiç açılamaz (§2D, GIRIS_VE_PROVA_V7). */
function open(parent, rawJob, bytes, fake = null) {
  const TEST = fake ? fake.origin : DEV; const START = TEST ? `${TEST}/` : R.START; const { loadMap, saveMap } = mapOf(!!fake);
  if (cur) { cur.win.focus(); throw new Error('ATK penceresi zaten açık. Firma değişecekse önce onu kapatın.'); }
  const { job, data, fileName } = R.cleanJob(rawJob, bytes);
  let dir = '', file = ''; if (data) { dir = fs.mkdtempSync(path.join(os.tmpdir(), PREFIX)); file = path.join(dir, fileName); fs.writeFileSync(file, data, { mode: 0o600 }); }
  const ses = session.fromPartition(`atk-${crypto.randomUUID()}`); // "persist:" yok: çerez ve oturum yalnız bellekte
  ses.setPermissionRequestHandler((_w, _p, cb) => cb(false));
  if (fake) { ses.webRequest.onBeforeRequest((d, cb) => cb({ cancel: !d.url.startsWith(`${fake.origin}/`) })); ses.webRequest.onBeforeSendHeaders((d, cb) => cb({ requestHeaders: { ...d.requestHeaders, [fake.header]: fake.key } })); }
  const win = new BrowserWindow({ width: 1440, height: 920, minWidth: 1040, minHeight: 640, title: ceviri(rawJob?.lang, fake ? 'ATK provası' : 'ATK gönderimi'), backgroundColor: '#ffffff', webPreferences: { preload: path.join(__dirname, 'atk-panel-preload.cjs'), contextIsolation: true, nodeIntegration: false, sandbox: true } });
  win.setMenuBarVisibility(false);
  const view = new WebContentsView({ webPreferences: { session: ses, contextIsolation: true, nodeIntegration: false, sandbox: true, webSecurity: true, spellcheck: false } }); const wc = view.webContents;
  win.contentView.addChildView(view); const fit = () => { const b = win.getContentBounds(); view.setBounds({ x: SIDE, y: 0, width: Math.max(0, b.width - SIDE), height: b.height }); }; fit(); win.on('resize', fit);
  const S = { prova: !!fake, job, hasFile: !!file, address: '', state: 'Sayfa açılıyor.', tone: '', placed: false, ref: '', busy: false, vat: R.BOX_KINDS.includes(job.kind), taught: !!R.mapFor(loadMap(), job), teach: null, askDec: false, site: {}, canRemember: false, nav: 0 }; const say = (p) => { Object.assign(S, p); if (!win.isDestroyed()) win.webContents.send('atk:durum', S); };
  const me = cur = { win, parent, job, fake };
  const guard = (e, url) => { if (!R.allowed(url, TEST)) { e.preventDefault(); say({ tone: 'warn', state: 'ATK dışındaki bir adrese geçiş engellendi.' }); } };
  wc.on('will-navigate', guard); wc.on('will-redirect', (e, url, _i, main) => { if (main) guard(e, url); });
  wc.setWindowOpenHandler(({ url }) => { if (R.allowed(url, TEST)) setImmediate(() => { if (!wc.isDestroyed()) wc.loadURL(url).catch(() => {}); }); return { action: 'deny' }; });
  win.webContents.on('will-navigate', (e) => e.preventDefault()); win.webContents.setWindowOpenHandler(() => ({ action: 'deny' }));
  const look = async () => { const forms = R.periodForms(job.period); return wc.executeJavaScriptInIsolatedWorld(WORLD, [{ code: `(${R.inspect})(${JSON.stringify(R.MARKS)},${JSON.stringify(job.taxId)},${JSON.stringify(forms)})` }]); };
  let teachNo = 0, guardOn = false, T = null; const run = (code) => wc.executeJavaScriptInIsolatedWorld(WORLD, [{ code }]);
  wc.on('did-navigate', () => { guardOn = false; const was = S.teach || S.askDec; teachNo++; T = null; say({ nav: S.nav + 1, address: safeHost(wc.getURL()), placed: false, site: {}, teach: null, askDec: false, canRemember: false, ...(was ? { tone: 'warn', state: 'Sayfa değişti, öğretme yarıda kaldı ve kaydedilmedi.' } : {}) }); });
  wc.on('did-fail-load', (_e, code, _d, _u, main) => { if (main && code !== -3) say({ tone: 'err', state: 'ATK sitesi açılamadı. İnternetinizi denetleyin ya da siteyi tarayıcınızda açıp dosyayı elle yükleyin.' }); });
  const watch = async () => { if (S.busy || S.teach || S.askDec) return; try { const f = await look(); if (f.done && fake) say({ tone: 'ok', ref: '', state: 'Prova tamam, hiçbir yere bir şey gönderilmedi. Gerçek gönderimde bu anda onay numarası çıkar ve kaydedilir.' }); else if (f.done) say({ tone: 'ok', ref: f.ref.join(' / '), state: f.ref.length ? 'ATK başarı iletisi gösterdi. Numarayı sayfadakiyle karşılaştırıp kaydedin.' : 'ATK başarı iletisi gösterdi. Numarayı sayfadan alıp kaydedin.' });
    else if (f.ref.length) say({ tone: '', ref: f.ref.join(' / '), state: 'Sayfada bir UNIREF numarası var. Gönderim şimdi tamamlandıysa kaydedin.' }); else if (f.password) say({ tone: '', state: 'Giriş yapın. Parolanızı program görmez ve saklamaz.' }); else if (!S.placed && S.tone !== 'warn') say({ tone: '', state: S.hasFile ? `"${job.page}" yükleme sayfasını açın, sonra "Dosyayı yerleştir" deyin.` : S.taught ? `"${job.page}" sayfasını açın, sonra "Rakamları doldur" deyin.` : `"${job.page}" sayfasını açın ve "Kutuları öğret" deyin. Bir kez gösterirsiniz, sonraki aylarda program doldurur.` }); } catch { /* sayfa değişti */ } };
  wc.on('did-finish-load', watch); wc.on('did-navigate-in-page', () => { setTimeout(() => { if (!wc.isDestroyed()) void watch(); }, 800); });

  // ---- KDV kutuları (§2E) ----
  const boxes = job.lines.filter((l) => l.box);
  /** Rakamı olan kutular önce; öğretilmiş olanlar yalnız "yeniden öğret" ile sorulur. */
  async function teach(again) {
    if (S.busy || !S.vat) return; const old = R.mapFor(loadMap(), job); let f; try { f = await look(); } catch { f = null; }
    if (!f || !R.allowed(wc.getURL(), TEST)) return say({ tone: 'warn', state: 'Açık sayfa ATK\'nın sayfası değil.' }); if (f.password) return say({ tone: 'warn', state: 'Önce ATK hesabına kendiniz giriş yapın.' });
    const page = R.pageKey(wc.getURL()); const keep = !again && old && old.page === page ? old : null; const todo = boxes.filter((b) => !keep?.fields[b.label]).sort((a, b) => Number(!!b.cents) - Number(!!a.cents));
    if (!todo.length) return say({ tone: 'ok', state: 'Bütün kutular öğretilmiş. Yer değiştiyse "Yeniden öğret" deyin.' });
    guardOn = false; T = { page, dec: keep?.dec ?? '', fields: { ...(keep?.fields ?? {}) }, todo, i: 0 }; S.site = {}; void ask('');
  }
  async function ask(note, tone = '') {
    const no = ++teachNo; const b = T?.todo[T.i]; if (!T) return; if (!b) return finish();
    say({ teach: { i: T.i + 1, n: T.todo.length, label: b.label, rest: !T.todo.slice(T.i).some((x) => x.cents) }, tone, state: `${note}Sitede ${b.label} kutusuna tıklayın.` });
    let d; try { d = await run(R.pickCode()); } catch { return; } if (no !== teachNo || !T || !d) return;
    if (R.pageKey(wc.getURL()) !== T.page) { T = null; return say({ teach: null, tone: 'warn', state: 'Sayfa değişti, öğretme yarıda kaldı ve kaydedilmedi.' }); }
    if (d.bad) return void ask('Bu alan güvenle tanınamıyor, başka bir yere tıklayın. ', 'warn');
    const twin = Object.entries(T.fields).find(([, x]) => !x.none && x.id === d.id && x.name === d.name); if (twin) return void ask(`Bu alanı zaten ${twin[0]} için gösterdiniz. `, 'warn');
    T.fields[b.label] = d; T.i++; const seen = R.showsBox(b.label, d.ctx); void ask(seen ? '' : `${b.label} kaydedildi, ama yanında bu numarayı görmedim. Yanlışsa "Geri" deyin. `, seen ? '' : 'warn');
  }
  const halt = async () => { teachNo++; try { await run(R.STOP); } catch { /* sayfa değişti */ } };
  const step = async (what) => { if (!T || !S.teach) return; await halt(); const b = T.todo[T.i]; if (what === 'yok') { T.fields[b.label] = { none: true }; T.i++; } else if (what === 'geri') { if (T.i) { T.i--; delete T.fields[T.todo[T.i].label]; } } else if (what === 'bitir') T.i = T.todo.length; else { T = null; return say({ teach: null, tone: '', state: 'Öğretme bırakıldı, kaydedilmedi.' }); } void ask(''); };
  function finish(dec = '') {
    if (!T) return; const real = Object.values(T.fields).filter((d) => !d.none); if (!real.length) { T = null; return say({ teach: null, tone: 'warn', state: 'Hiç kutu gösterilmedi, kaydedilmedi.' }); }
    if (!T.dec) { if (dec) T.dec = dec; else if (real.every((d) => d.type === 'number')) T.dec = '.'; else return say({ teach: null, askDec: true, tone: '', state: 'Son soru: bu sitede kuruş nasıl yazılıyor?' }); }
    try { const m = loadMap(); R.putMap(m, job, { page: T.page, dec: T.dec, fields: T.fields }); saveMap(m); T = null; say({ teach: null, askDec: false, taught: true, tone: 'ok', state: 'Öğrendim. Şimdi "Rakamları doldur" deyin.' }); } catch { T = null; say({ teach: null, askDec: false, tone: 'err', state: 'Öğretilen yerler kaydedilemedi. Diskte yer olup olmadığına bakın.' }); }
  }
  /** Sitedeki değerleri onaylı rakamlarla cent olarak karşılaştırır. */
  const compare = (map, labels, raw) => { const site = {}; const diff = []; labels.forEach((l, i) => { const d = map.fields[l]; const want = boxes.find((b) => b.label === l).cents; const got = raw?.[i] == null ? null : R.fromSite(raw[i], map.dec, d.type); const ok = got === want; site[l] = { ok, text: raw?.[i] == null ? 'yok' : raw[i] || 'boş' }; if (!ok) diff.push(`${l}: onaylı ${boxes.find((b) => b.label === l).value}, sitede ${site[l].text}${d.ro ? ' (site hesaplıyor)' : ''}`); }); return { site, diff }; };
  const verdict = (map, labels, raw, first) => { const { site, diff } = compare(map, labels, raw); const none = boxes.filter((b) => b.cents && map.fields[b.label]?.none).map((b) => b.label);
    if (diff.length) return say({ busy: false, placed: false, site, tone: 'err', state: `GÖNDERMEYİN. ${diff.length} kutu onayladığınızla aynı değil. ${diff.slice(0, 4).join('; ')}. Site hesabı bekliyorsa hesaplatın; düzelince burası yeşile döner.` });
    if (first || !S.placed || S.tone !== 'ok') say({ busy: false, placed: true, site, tone: 'ok', state: `Rakamlar yazıldı, geri okudum, ${labels.length} kutu onayladığınızla aynı.${none.length ? ` Sitede yok dediğiniz kutulara siz bakın: ${none.join(', ')}.` : ''}${job.correction ? ' Bu bir düzeltme, "Korrigjim" seçin.' : ''} Kontrol edip gönderme düğmesine siz basın.` }); };
  async function fill(seenPeriod) {
    if (S.busy || S.teach || S.askDec || !S.vat) return; guardOn = false; say({ busy: true, site: {} }); let touched = false;
    const stop = (why) => say({ busy: false, placed: false, tone: touched ? 'err' : 'warn', state: touched ? `GÖNDERMEYİN. ${why} Rakamların bir kısmı yazıldı; sayfayı yenileyip baştan başlayın.` : `${why} Hiçbir şey yazmadım.` });
    try {
      if (wc.isLoading()) return stop('Sayfa hâlâ açılıyor.'); const map = R.mapFor(loadMap(), job); const url = wc.getURL(); const labels = map ? boxes.map((b) => b.label).filter((l) => map.fields[l] && !map.fields[l].none) : []; const ds = labels.map((l) => map.fields[l]);
      const facts = async () => [await look(), await run(R.readCode(ds))]; const listed = (f) => f.period.length === 1; let [f, raw] = await facts();
      let why = R.preFill(url, f, job, map, labels, raw, seenPeriod || listed(f), TEST); if (why) return stop(why);
      if (listed(f) && !f.period[0].on) { await run(`(${R.choose})(${f.period[0].s},${f.period[0].i})`); await settle(wc); [f, raw] = await facts(); why = R.preFill(wc.getURL(), f, job, map, labels, raw, listed(f) && f.period[0].on, TEST); if (why) return stop(`Dönem seçilince sayfa değişti: ${why}`); }
      const at = wc.getURL();
      for (const [i, l] of labels.entries()) { const d = ds[i]; const c = boxes.find((b) => b.label === l).cents; if (d.ro || R.fromSite(raw[i], map.dec, d.type) === c) continue; if (wc.isDestroyed() || wc.getURL() !== at) return stop('Yazarken sayfa değişti.'); touched = true; if (!(await run(R.writeCode(d, R.toSite(c, map.dec, d.type))))) return stop(`${l} kutusuna yazamadım.`); await new Promise((r) => setTimeout(r, 60)); if (wc.isLoading()) await settle(wc); }
      await settle(wc); raw = await run(R.readCode(ds)); verdict(map, labels, raw, true);
      guardOn = true; void (async () => { while (guardOn && !wc.isDestroyed()) { await new Promise((r) => setTimeout(r, 3000)); if (!guardOn || wc.isDestroyed() || S.busy) return; try { const now = await run(R.readCode(ds)); if (guardOn && now.some((x) => x !== null)) verdict(map, labels, now, false); } catch { /* sayfa değişti */ } } })();
    } catch { stop('Sayfa okunamadı.'); }
  }
  async function remember() { // dosya sayfası: tür yazıdan anlaşılmadıysa muhasebeci "doğru" der
    if (!file || S.busy) return; try { const f = await look(); const known = { page: R.pageKey(wc.getURL()), key: f.key }; if (R.decide(wc.getURL(), f, job, TEST, known)) return void place(); const m = loadMap(); m.files[job.kind] = known; saveMap(m); void place(); } catch { say({ tone: 'warn', state: 'Sayfa okunamadı.' }); }
  }

  async function place() {
    if (!file || S.busy) return; say({ busy: true });
    const stop = (why) => say({ busy: false, placed: false, tone: 'warn', state: `${why} Hiçbir şey değiştirmedim. İsterseniz dosyayı elle seçin.` });
    try {
      if (wc.isLoading()) return stop('Sayfa hâlâ açılıyor.');
      const known = loadMap().files[job.kind] ?? null; let f = await look(); let why = R.decide(wc.getURL(), f, job, TEST, known); if (why) { stop(why); if (!known || known.page !== R.pageKey(wc.getURL())) say({ canRemember: !R.decide(wc.getURL(), f, job, TEST, { page: R.pageKey(wc.getURL()), key: f.key }) }); return; } say({ canRemember: false });
      let period = f.period.length === 1; // tek karşılık yoksa dönemi muhasebeci seçer
      if (period && !f.period[0].on) { await wc.executeJavaScriptInIsolatedWorld(WORLD, [{ code: `(${R.choose})(${f.period[0].s},${f.period[0].i})` }]); await settle(wc); f = await look(); why = R.decide(wc.getURL(), f, job, TEST, known); if (why) return stop(`Dönem seçilince sayfa değişti: ${why}`); period = f.period.length === 1 && f.period[0].on; }
      const d = wc.debugger; d.attach('1.3');
      try { const { root } = await d.sendCommand('DOM.getDocument'); const { nodeIds } = await d.sendCommand('DOM.querySelectorAll', { nodeId: root.nodeId, selector: 'input[type=file]:not([disabled])' }); if (nodeIds.length !== 1) return stop('Sayfa değişti.'); await d.sendCommand('DOM.setFileInputFiles', { nodeId: nodeIds[0], files: [file] }); } finally { try { d.detach(); } catch { /* sayfa kapandı */ } }
      await settle(wc); f = await look(); if (f.fileName !== fileName) return say({ busy: false, placed: false, tone: 'warn', state: 'Dosyanın seçildiğini doğrulayamadım. Sayfada dosya adını denetleyin, yoksa elle seçin.' });
      say({ busy: false, placed: true, tone: 'ok', state: `Dosya yerleşti.${period ? ' Dönem seçildi.' : ' Dönemi siz seçin.'}${job.correction ? ' Bu bir düzeltme, "Korrigjim" seçin.' : ''} Rakamları karşılaştırın, sonra gönderme düğmesine siz basın.` });
    } catch { stop('Sayfa okunamadı.'); }
  }
  const on = (ch, fn) => ipcMain.on(ch, (e, a) => { if (e.sender === win.webContents) fn(a); });
  const CH = { 'atk:hazir': () => say({}), 'atk:yerlestir': () => { void place(); }, 'atk:ogret': () => { void teach(false); }, 'atk:yeniden': () => { void teach(true); }, 'atk:adim': (a) => { void step(a); }, 'atk:kurus': (a) => { if (S.askDec && [',', '.'].includes(a)) finish(a); }, 'atk:doldur': (a) => { void fill(a === true); }, 'atk:hatirla': () => { void remember(); }, 'atk:klasor': () => { if (file) shell.showItemInFolder(file); }, 'atk:tarayici': () => fake || shell.openExternal(R.START), 'atk:bas': () => { wc.loadURL(START).catch(() => {}); },
    'atk:kaydet': async () => { if (fake) return; try { const f = await look(); if (f.ref.length) S.ref = f.ref.join(' / '); } catch { /* numara elle yazılır */ } if (!parent.isDestroyed()) { parent.webContents.send('atk:numara', { companyId: job.companyId, filingId: job.filingId, title: job.title, ref: S.ref }); parent.focus(); } } };
  for (const [ch, fn] of Object.entries(CH)) on(ch, fn);
  win.on('closed', () => {
    guardOn = false; teachNo++; fake?.close();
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
function install(getWin, origin, dir) {
  sweep(); dataDir = dir;
  ipcMain.handle('atk:ac', async (e, job, bytes) => { const w = getWin(); if (!w || e.sender !== w.webContents || new URL(e.senderFrame.url).origin !== origin) throw new Error('İzin yok'); let fake = null; try { if (job?.prova === true) { if (cur) throw new Error('ATK penceresi zaten açık. Firma değişecekse önce onu kapatın.'); fake = await prova.start(R.cleanJob(job, bytes).job).catch((x) => { throw x.code ? new Error('Prova sayfası açılamadı. Gerçek siteye geçilmedi.') : x; }); } open(w, job, bytes, fake); return { ok: true }; } catch (x) { if (fake && cur?.fake !== fake) fake.close(); return { ok: false, message: x.message }; } });
}
const close = () => { if (cur && !cur.win.isDestroyed()) cur.win.close(); };
module.exports = { install, close };
