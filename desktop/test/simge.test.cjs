// Windows simgesi (docs/AD.md): bozuk girdide paket üretilmez.
const { test } = require('node:test'); const assert = require('node:assert/strict'); const fs = require('node:fs'); const path = require('node:path');
test('simge: bozuk program ya da simge dosyası reddedilir', async () => {
  const { brandExe } = await import('../scripts/simge.mjs'); const ico = fs.readFileSync(path.join(__dirname, '..', 'simge', 'defteri.ico'));
  assert.throws(() => brandExe(Buffer.from('MZ bozuk'), ico, 'Defteri', '1.0.0')); assert.throws(() => brandExe(Buffer.alloc(1024), Buffer.alloc(0), 'Defteri', '1.0.0'));
});
test('simge: indirilmiş gerçek Electron üzerinde ad ve simge yazılır', async (t) => {
  const zip = path.join(__dirname, '..', 'dist', '.cache', `electron-v${require('../package.json').devDependencies.electron}-win32-x64.zip`); if (!fs.existsSync(zip)) return t.skip('Electron Windows paketi indirilmemiş');
  const exe = require('node:child_process').execFileSync('unzip', ['-p', zip, 'electron.exe'], { maxBuffer: 1 << 29 }); const { brandExe } = await import('../scripts/simge.mjs');
  const out = brandExe(exe, fs.readFileSync(path.join(__dirname, '..', 'simge', 'defteri.ico')), 'Defteri', '1.2.3'); assert.ok(out.length > exe.length * 0.95); assert.ok(out.includes(Buffer.from('Defteri.exe', 'utf16le')));
});
test('yedekten geri yükleme: panodaki kod beklenerek okunur (Electron 45 readText söz döndürür)', () => {
  const s = fs.readFileSync(path.join(__dirname, '..', 'src', 'main.cjs'), 'utf8'); for (const m of s.matchAll(/(.{0,8})clipboard\.readText\(\)/g)) assert.match(m[1], /await $/);
});
