// Windows taşınabilir paket üretici (docs/PAKETLEME_V1.md §2). Linux/macOS'ta çalışır; `zip`, `unzip`, `npm` gerekir.
// Kullanım: node scripts/paketle.mjs [--electron-zip DOSYA]
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { cpSync, existsSync, mkdirSync, readdirSync, readFileSync, renameSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { brandExe } from './simge.mjs';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..');
const repo = resolve(root, '..');
const dist = join(root, 'dist');
const tmp = join(dist, `.tmp-${process.pid}`);
const cache = join(dist, '.cache');
const AD = JSON.parse(readFileSync(join(root, 'src', 'ad.json'), 'utf8')).ad; const NAME = `${AD.replace(/[^A-Za-z0-9]/g, '')}-win-x64`; const EXE = `${AD}.exe`; // görünen ad (docs/AD.md)
const final = join(dist, NAME);
const VERSION = JSON.parse(readFileSync(join(root, 'package.json'), 'utf8')).devDependencies.electron;
const ZIPNAME = `electron-v${VERSION}-win32-x64.zip`;
const BASE = `https://github.com/electron/electron/releases/download/v${VERSION}`;

const die = (m) => { console.error(`HATA: ${m}`); try { rmSync(tmp, { recursive: true, force: true }); } catch { /* yok say */ } process.exit(1); };
const arg = (n) => { const i = process.argv.indexOf(n); return i > 0 ? process.argv[i + 1] : undefined; };
const sh = (cmd, args, opts = {}) => execFileSync(cmd, args, { stdio: 'inherit', ...opts });
const sha = (f) => createHash('sha256').update(readFileSync(f)).digest('hex');
const walk = (d) => readdirSync(d, { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? walk(join(d, e.name)) : [join(d, e.name)]));

async function download(url, to) {
  const r = await fetch(url, { redirect: 'follow' });
  if (!r.ok) die(`İndirilemedi (${r.status}): ${url}`);
  writeFileSync(to, Buffer.from(await r.arrayBuffer()));
}

// 1-2. Girdi + indirme + özet doğrulama
rmSync(tmp, { recursive: true, force: true });
mkdirSync(tmp, { recursive: true });
mkdirSync(cache, { recursive: true });
const sums = join(cache, `SHASUMS256-${VERSION}.txt`);
if (!existsSync(sums)) await download(`${BASE}/SHASUMS256.txt`, sums);
const want = readFileSync(sums, 'utf8').split('\n').map((l) => l.trim().split(/\s+\*?/)).find((p) => p[1] === ZIPNAME)?.[0];
if (!want) die(`SHASUMS256.txt içinde ${ZIPNAME} yok`);
let ezip = arg('--electron-zip') ? resolve(arg('--electron-zip')) : join(cache, ZIPNAME);
if (!existsSync(ezip)) { console.log('Electron indiriliyor…'); await download(`${BASE}/${ZIPNAME}`, ezip); }
if (sha(ezip) !== want) die('Electron zip özeti eşleşmiyor (bozuk veya değiştirilmiş indirme)');
console.log('Electron özeti doğrulandı.');

// 3. Aç
const pkg = join(tmp, NAME);
mkdirSync(pkg);
sh('unzip', ['-q', ezip, '-d', pkg]);
for (const f of ['electron.exe', 'resources']) if (!existsSync(join(pkg, f))) die(`Electron paketinde ${f} yok`);

// 4. Uygulama + sunucu
const res = join(pkg, 'resources');
const appDir = join(res, 'app');
cpSync(join(root, 'package.json'), join(appDir, 'package.json'), { recursive: true });
cpSync(join(root, 'src'), join(appDir, 'src'), { recursive: true });
const dpkg = JSON.parse(readFileSync(join(appDir, 'package.json'), 'utf8'));
delete dpkg.devDependencies; delete dpkg.scripts; // paketlenmiş uygulamada geliştirme bağımlılığı yok
writeFileSync(join(appDir, 'package.json'), JSON.stringify(dpkg, null, 2));
const srv = join(res, 'server');
mkdirSync(srv);
for (const f of ['package.json', 'package-lock.json']) cpSync(join(repo, 'app', f), join(srv, f));
for (const d of ['src', 'public', 'samples', 'scripts']) cpSync(join(repo, 'app', d), join(srv, d), { recursive: true });
sh('npm', ['ci', '--omit=dev', '--omit=optional', '--ignore-scripts', '--no-audit', '--no-fund'], { cwd: srv });
// Çalışırken kullanılmayan büyük dosyalar
const KEEP_ORT = /onnxruntime-web[\\/](package\.json|LICENSE|dist[\\/](ort\.node\.min\.mjs|ort-wasm-simd-threaded\.(mjs|wasm)))$/;
for (const f of walk(join(srv, 'node_modules'))) if (/pdfjs-dist.*(\.map$|[\\/](web|types|image_decoders)[\\/])/.test(f) || (/[\\/]onnxruntime-web[\\/]/.test(f) && !KEEP_ORT.test(f))) rmSync(f);
const natives = walk(join(srv, 'node_modules')).filter((f) => f.endsWith('.node'));
if (natives.length) die(`Yerel modül bulundu (Windows'ta çalışmayabilir): ${natives[0]}`);

// 5. Okuma modelleri (SHA-256 ile doğrulanır; indirme betiği tutmazsa hata verir)
sh('node', [join(repo, 'app', 'scripts', 'model-indir.mjs')]);
cpSync(join(repo, 'app', 'modeller'), join(srv, 'modeller'), { recursive: true });

if (/PUBLIC_KEYS: readonly string\[\] = \[\]/.test(readFileSync(join(srv, 'src', 'core', 'abonelik-ayar.ts'), 'utf8'))) console.warn('UYARI: abonelik açık anahtarı yok, bu paket abonelik denetimi OLMADAN çalışır (docs/ABONELIK_V7.md §5)');

// 6. Adlandır
renameSync(join(pkg, 'electron.exe'), join(pkg, EXE));
try { writeFileSync(join(pkg, EXE), brandExe(readFileSync(join(pkg, EXE)), readFileSync(join(root, 'simge', 'defteri.ico')), AD, dpkg.version)); } catch (e) { die(`Simge konamadı: ${e.message}`); } // imzadan önce (docs/AD.md)
rmSync(join(res, 'default_app.asar'), { force: true });
cpSync(join(repo, 'docs', 'BURO_DISI_ERISIM.md'), join(pkg, 'BURO_DISI_ERISIM.md'));
writeFileSync(join(pkg, 'OKU.txt'), [
  `${AD}, masaüstü (muhasebeci)`,
  '',
  `1. ${EXE} dosyasına çift tıklayın. Kurulum gerekmez.`,
  '2. "Windows bilgisayarınızı korudu" uyarısı çıkarsa: "Daha fazla bilgi" -> "Yine de çalıştır". (Uygulama henüz imzalı değil.)',
  '3. İlk açılışta gösterilen parolayı not edin; bir daha gösterilmez.',
  '4. Windows güvenlik duvarı sorarsa "Özel ağlar" için izin verin (telefon bağlantısı için).',
  '5. Fatura okuma programın içindedir; ayrıca bir şey kurmanız gerekmez.',
  '6. Telefon adresi: menü -> Telefon -> Telefon bağlantı adresi.',
  `7. Yedekler her gün Belgeler\\${AD}-Yedek klasörüne (eski sürümden geçtiyseniz Muhasebe-Yedek) şifreli alınır. Panelde Güvenlik ve yedek -> Kodu göster: kodu kâğıda yazıp saklayın.`,
  '',
].join('\r\n'));

// 6b. İmza (isteğe bağlı): SIGN_PFX + SIGN_PASSWORD (yalnız ortam değişkeni). Docs §4.
const pfx = process.env.SIGN_PFX; const pfxPw = process.env.SIGN_PASSWORD;
let signed = false;
if (Boolean(pfx) !== Boolean(pfxPw)) die('SIGN_PFX ve SIGN_PASSWORD birlikte verilmeli (biri eksik; sessizce imzasız bırakılmaz)');
if (pfx) {
  if (!existsSync(pfx)) die('SIGN_PFX dosyası yok');
  const exe = join(pkg, EXE); const out = `${exe}.imzali`;
  const common = ['-pkcs12', pfx, '-pass', pfxPw, '-h', 'sha256', ...(process.env.SIGN_NO_TIMESTAMP === '1' ? [] : ['-t', process.env.SIGN_TIMESTAMP_URL || 'http://timestamp.digicert.com']), '-n', AD, '-in', exe, '-out', out];
  try { execFileSync('osslsigncode', ['sign', ...common], { stdio: ['ignore', 'ignore', 'pipe'] }); } catch (e) { die(`İmzalanamadı (osslsigncode kurulu mu? parola/PFX/zaman damgası sunucusu doğru mu?): ${String(e.stderr ?? e.message).split('\n')[0].replace(pfxPw, '***')}`); }
  renameSync(out, exe);
  try { execFileSync('osslsigncode', ['verify', '-in', exe, ...(process.env.SIGN_CA_FILE ? ['-CAfile', process.env.SIGN_CA_FILE] : [])], { stdio: ['ignore', 'pipe', 'pipe'] }); } catch (e) { die(`İmza doğrulanamadı: ${String(e.stdout ?? '').split('\n').find((l) => /fail|error/i.test(l)) ?? 'bilinmeyen'}`); }
  signed = true;
}
console.log(signed ? `${EXE} İMZALANDI ve doğrulandı.` : 'UYARI: imzasız paket (SIGN_PFX/SIGN_PASSWORD verilmedi) — SmartScreen uyarısı çıkar.');

// 7. Statik doğrulama
const must = [EXE, 'resources/app/src/main.cjs', 'resources/app/src/lib.cjs', 'resources/app/src/dil-kopya.js', 'resources/server/public/dil.js', 'resources/server/public/dil-sq.js', 'resources/server/public/dil-en.js', 'resources/server/public/logo/logo.svg', 'resources/server/public/logo/favicon.svg', 'resources/server/public/logo/favicon.ico', 'resources/server/public/logo/apple-touch-icon.png', 'resources/app/src/preload.cjs', 'resources/app/src/atk.cjs', 'resources/app/src/atk-kural.cjs', 'resources/app/src/atk-prova.cjs', 'resources/server/public/giris.js',  'resources/server/public/kasa.js', 'resources/server/src/services/kasa-klasor.ts', 'resources/server/src/db/schema-kasa.ts', 'resources/server/public/kullanicilar.js', 'resources/server/src/core/yetki.ts', 'resources/server/src/services/users.ts', 'resources/server/public/fatura.js', 'resources/server/public/fatura-kagit.js', 'resources/server/public/stok.js', 'resources/server/public/beyanlar.js', 'resources/server/public/m.webmanifest', 'resources/server/public/logo/icon-192.png',   'resources/server/public/gecis.js', 'resources/server/src/core/aktarim.ts', 'resources/server/public/abonelik.js', 'resources/server/src/core/abonelik-ayar.ts', 'resources/server/public/ozet.js', 'resources/app/src/atk-panel.html', 'resources/app/src/atk-panel-preload.cjs', 'resources/server/public/satis.js', 'resources/server/src/ocr/z.ts', 'resources/server/samples/kasa-satis.csv', 'resources/app/package.json', 'resources/server/src/server.ts', 'resources/server/public/index.html', 'resources/server/scripts/geri-yukle.mjs', 'resources/server/scripts/parola-sifirla.mjs', 'resources/server/samples/fatura-ornek.png', 'resources/server/node_modules/exceljs/package.json', 'resources/server/node_modules/pdfjs-dist/build/pdf.min.mjs', 'resources/server/node_modules/pdfjs-dist/legacy/build/pdf.mjs', 'resources/server/node_modules/onnxruntime-web/dist/ort-wasm-simd-threaded.wasm', 'resources/server/node_modules/pdfjs-dist/wasm/openjpeg.wasm', 'resources/server/modeller/bul.onnx', 'resources/server/modeller/tani.onnx', 'resources/server/modeller/LISANS.md', 'resources/server/src/ocr/isci.ts', 'resources/server/public/fonts/instrument-sans-latin.woff2', 'OKU.txt', 'BURO_DISI_ERISIM.md', 'resources/server/public/bordro.js', 'resources/server/public/durum.js', 'resources/server/public/banka.js', 'resources/server/src/core/ad.ts', 'resources/app/src/ad.json', 'resources/server/src/services/atk.ts'];
for (const f of must) if (!existsSync(join(pkg, f))) die(`Zorunlu dosya eksik: ${f}`);
const bad = walk(pkg).filter((f) => {
  const rel = f.slice(pkg.length).replace(/\\/g, '/');
  if (/^\/resources\/(server|app)\/(data|\.env[^/]*)(\/|$)/.test(rel)) return true; // kullanıcı verisi / gizli ayar
  if (!rel.includes('/node_modules/') && /(yonetim|kasa\.mjs|abonelik-uret|abonelik-anahtar)/i.test(rel)) return true; // satıcının yönetim programı müşteriye gitmez (docs/ABONELIK_YONETIMI_V10.md)
  return !rel.includes('/node_modules/') && /\.(db|sqlite3?|pfx|p12|key|pem|dfty)$/.test(rel);
});
if (bad.length) die(`Pakette olmaması gereken dosya: ${bad[0]}`);

// 8. Yerine taşı + zip + özet
rmSync(final, { recursive: true, force: true });
renameSync(pkg, final);
rmSync(tmp, { recursive: true, force: true });
const zipPath = `${final}.zip`;
rmSync(zipPath, { force: true });
sh('zip', ['-r', '-q', '-9', zipPath, NAME], { cwd: dist });
const h = sha(zipPath);
writeFileSync(`${zipPath}.sha256`, `${h}  ${NAME}.zip\n`);
console.log(`\nTAMAM: ${zipPath}\nBoyut: ${(statSync(zipPath).size / 1048576).toFixed(1)} MB\nSHA-256: ${h}`);
