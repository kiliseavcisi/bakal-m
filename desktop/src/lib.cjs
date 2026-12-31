'use strict';
// Saf (Electron'dan bağımsız) yardımcılar: test edilebilir.
const crypto = require('node:crypto');
const net = require('node:net');

const PASSWORD_ALPHABET = 'ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnpqrstuvwxyz23456789'; // karışan karakterler (0 O 1 l I) yok

/** CSPRNG ile parola; modulo sapması olmaması için reddetme örneklemesi. */
function genPassword(len = 14) {
  if (!Number.isInteger(len) || len < 12) throw new Error('parola en az 12 karakter olmalı');
  const out = [];
  const n = PASSWORD_ALPHABET.length;
  const limit = 256 - (256 % n);
  while (out.length < len) {
    for (const b of crypto.randomBytes(len * 2)) {
      if (b < limit && out.length < len) out.push(PASSWORD_ALPHABET[b % n]);
    }
  }
  return out.join('');
}

/** Boş port. preferred (önceki açılışın portu) boşsa o kullanılır: telefondaki kayıtlı adres değişmesin. Doluysa rastgele boş port. */
function freePort(preferred = 0) {
  const want = Number.isInteger(preferred) && preferred > 1023 && preferred < 65536 ? preferred : 0;
  return new Promise((resolve, reject) => {
    const s = net.createServer();
    s.once('error', (e) => (want ? freePort(0).then(resolve, reject) : reject(e)));
    s.listen(want, '0.0.0.0', () => {
      const { port } = s.address();
      s.close(() => resolve(port));
    });
  });
}

/** Sunucu hazır olana dek yokla. fetchFn/sleepFn enjekte edilir (test). Hazır → true; süre dolarsa → false. */
async function waitForHealth(url, { fetchFn = fetch, sleepFn = (ms) => new Promise((r) => setTimeout(r, ms)), timeoutMs = 30000, intervalMs = 250, isAlive = () => true } = {}) {
  let waited = 0;
  while (waited <= timeoutMs) {
    if (!isAlive()) return false; // alt süreç öldü: boşuna bekleme
    try {
      const r = await fetchFn(url, { signal: AbortSignal.timeout(2000) });
      if (r.ok) {
        const j = await r.json();
        if (j && j.ok === true && j.app === 'muhasebe') return true;
      }
    } catch { /* henüz hazır değil */ }
    await sleepFn(intervalMs);
    waited += intervalMs;
  }
  return false;
}

/** os.networkInterfaces() çıktısından telefonun bağlanabileceği özel ağ IPv4 adresleri. */
function lanAddresses(ifaces) {
  const out = [];
  for (const [name, list] of Object.entries(ifaces || {})) {
    for (const a of list || []) {
      if (a.family !== 'IPv4' && a.family !== 4) continue;
      if (a.internal) continue;
      const [o1, o2] = a.address.split('.').map(Number);
      const priv = o1 === 10 || (o1 === 172 && o2 >= 16 && o2 <= 31) || (o1 === 192 && o2 === 168);
      if (priv) out.push({ name, address: a.address });
    }
  }
  return out;
}

/** Pencerenin gezinebileceği tek köken. Başka her şey engellenir. */
function isSameOrigin(url, origin) {
  try {
    return new URL(url).origin === origin;
  } catch {
    return false;
  }
}

/** Harici bağlantıyı varsayılan tarayıcıda açmak güvenli mi (yalnız http/https). */
function isSafeExternal(url) {
  try {
    const u = new URL(url);
    return u.protocol === 'https:' || u.protocol === 'http:';
  } catch {
    return false;
  }
}

/** Sunucu ve dil verisi yolları: paketlenmişse resources/ altında, değilse depo içinde (MUHASEBE_APP_DIR ile değiştirilebilir). */
function resolvePaths({ isPackaged, resourcesPath, appDirEnv, dirname, join }) {
  if (isPackaged) {
    return { serverEntry: join(resourcesPath, 'server', 'src', 'server.ts') };
  }
  return { serverEntry: join(appDirEnv || join(dirname, '..', '..', 'app'), 'src', 'server.ts') };
}

/** current → aside, fresh → current. İkinci adım başarısızsa ilki geri alınır (veri klasörsüz kalmaz). */
function swapDirs(fs, current, fresh, aside) {
  fs.renameSync(current, aside);
  try { fs.renameSync(fresh, current); } catch (e) { fs.renameSync(aside, current); throw e; }
}

/**
 * Yedek klasörü. Ad değişse de aynı klasör sürer: önce kayıtlı yol, sonra eski adla açılmış klasör (Muhasebe-Yedek), ikisi de yoksa yeni adla.
 * Kayıt yazılamazsa seçim yine geçerlidir; sonraki açılışta aynı sırayla bulunur.
 */
function pickBackupDir(fs, path, documents, userData, ad) {
  const memo = path.join(userData, 'yedek-klasoru.txt');
  try { const p = fs.readFileSync(memo, 'utf8').trim(); if (p && path.isAbsolute(p) && fs.existsSync(p)) return p; } catch { /* kayıt yok */ }
  const old = path.join(documents, 'Muhasebe-Yedek'); const dir = fs.existsSync(old) ? old : path.join(documents, `${ad}-Yedek`);
  try { fs.mkdirSync(userData, { recursive: true }); fs.writeFileSync(memo, dir); } catch { /* kritik değil */ }
  return dir;
}

/** Saklı dil geçerliyse o, değilse bilgisayar Arnavutçaysa Arnavutça, yoksa Türkçe (docs/PANEL_DILI_V6.md §2C). */
const pickDil = (saved, locale) => (['tr', 'sq', 'en'].includes(saved) ? saved : ['sq', 'en'].find((l) => String(locale || '').toLowerCase().startsWith(l)) ?? 'tr');

module.exports = {
  pickDil, pickBackupDir, swapDirs,  resolvePaths, genPassword, freePort, waitForHealth, lanAddresses, isSameOrigin, isSafeExternal, PASSWORD_ALPHABET };
