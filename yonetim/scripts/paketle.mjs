// Defteri Yönetim'in Windows paketi (docs/ABONELIK_YONETIMI_V10.md). YALNIZ SATICI İÇİN. Önce: npm ci --ignore-scripts (desktop klasöründe).
import { execFileSync } from 'node:child_process';
import { createHash } from 'node:crypto';
import { cpSync, existsSync, mkdirSync, readFileSync, readdirSync, rmSync, statSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { brandExe } from '../../desktop/scripts/simge.mjs';

const root = resolve(dirname(fileURLToPath(import.meta.url)), '..'); const repo = resolve(root, '..'); const dist = join(root, 'dist'); const cache = join(repo, 'desktop', 'dist', '.cache');
const AD = 'Defteri Yönetim'; const NAME = 'Defteri-Yonetim-win-x64'; const EXE = `${AD}.exe`; const pkg = join(dist, NAME);
const V = JSON.parse(readFileSync(join(repo, 'desktop', 'package.json'), 'utf8')).devDependencies.electron; const ZIP = `electron-v${V}-win32-x64.zip`; const BASE = `https://github.com/electron/electron/releases/download/v${V}`;
const die = (m) => { console.error(`HATA: ${m}`); rmSync(pkg, { recursive: true, force: true }); process.exit(1); };
const sha = (f) => createHash('sha256').update(readFileSync(f)).digest('hex'); const walk = (d) => readdirSync(d, { withFileTypes: true }).flatMap((e) => (e.isDirectory() ? walk(join(d, e.name)) : [join(d, e.name)]));
const get = async (url, to) => { if (existsSync(to)) return; const r = await fetch(url); if (!r.ok) die(`İndirilemedi (${r.status}): ${url}`); writeFileSync(to, Buffer.from(await r.arrayBuffer())); };

mkdirSync(cache, { recursive: true }); rmSync(pkg, { recursive: true, force: true }); mkdirSync(pkg, { recursive: true });
await get(`${BASE}/SHASUMS256.txt`, join(cache, `SHASUMS256-${V}.txt`)); await get(`${BASE}/${ZIP}`, join(cache, ZIP));
const want = readFileSync(join(cache, `SHASUMS256-${V}.txt`), 'utf8').split('\n').map((l) => l.trim().split(/\s+\*?/)).find((p) => p[1] === ZIP)?.[0]; if (!want || sha(join(cache, ZIP)) !== want) die('Electron özeti eşleşmiyor');
execFileSync('unzip', ['-q', join(cache, ZIP), '-d', pkg]); const app = join(pkg, 'resources', 'app'); rmSync(join(pkg, 'resources', 'default_app.asar'), { force: true });
const p = JSON.parse(readFileSync(join(root, 'package.json'), 'utf8')); delete p.scripts; mkdirSync(app); writeFileSync(join(app, 'package.json'), JSON.stringify(p, null, 2));
for (const d of ['src', 'ekran']) cpSync(join(root, d), join(app, d), { recursive: true });
for (const f of ['style.css', 'logo/logo.svg', 'fonts/instrument-sans-latin.woff2', 'fonts/instrument-sans-latin-ext.woff2', 'fonts/LICENSE.txt']) cpSync(join(repo, 'app', 'public', f), join(app, 'ortak', f));
writeFileSync(join(pkg, EXE), brandExe(readFileSync(join(pkg, 'electron.exe')), readFileSync(join(repo, 'desktop', 'simge', 'defteri.ico')), AD, p.version)); rmSync(join(pkg, 'electron.exe'));
writeFileSync(join(pkg, 'OKU.txt'), ['Defteri Yönetim: yalnız satıcı için. MÜŞTERİYE VERMEYİN.', '', `1. ${EXE} dosyasına çift tıklayın. Kurulum gerekmez.`, '2. "Windows bilgisayarınızı korudu" çıkarsa: "Daha fazla bilgi" -> "Yine de çalıştır".', '3. Parola belirleyin, kurtarma kodunu kâğıda yazın, yedek için USB bellek seçin.', '4. Bilgisayar değişirse bu programı orada açıp "yedekten aç" deyin.', ''].join('\r\n'));
for (const f of [EXE, ...['package.json', 'src/main.cjs', 'src/preload.cjs', 'src/kasa.mjs', 'src/is.mjs', 'src/ileti.mjs', 'src/uretilen/abonelik.mjs', 'src/uretilen/dates.mjs', 'ekran/index.html', 'ekran/ekran.js', 'ekran/ekran.css', 'ortak/style.css', 'ortak/logo/logo.svg'].map((x) => `resources/app/${x}`)]) if (!existsSync(join(pkg, f))) die(`Zorunlu dosya eksik: ${f}`);
const bad = walk(app).find((f) => /\.(dfty|pem|key|pfx|p12|db)$/.test(f)); if (bad) die(`Pakette olmaması gereken dosya: ${bad}`);
const zip = `${pkg}.zip`; rmSync(zip, { force: true }); execFileSync('zip', ['-r', '-q', '-6', zip, NAME], { cwd: dist }); const h = sha(zip); writeFileSync(`${zip}.sha256`, `${h}  ${NAME}.zip\n`);
console.log(`TAMAM: ${zip}\nBoyut: ${(statSync(zip).size / 1048576).toFixed(1)} MB\nSHA-256: ${h}`);
