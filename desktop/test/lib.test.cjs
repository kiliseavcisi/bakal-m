'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const { genPassword, freePort, waitForHealth, lanAddresses, isSameOrigin, isSafeExternal, PASSWORD_ALPHABET } = require('../src/lib.cjs');

test('parola: uzunluk, alfabe, benzersizlik; kısa parola reddedilir', () => {
  const seen = new Set();
  for (let i = 0; i < 200; i++) {
    const p = genPassword();
    assert.equal(p.length, 14);
    assert.ok([...p].every((c) => PASSWORD_ALPHABET.includes(c)));
    seen.add(p);
  }
  assert.equal(seen.size, 200);
  assert.throws(() => genPassword(8), /12/);
});

test('boş port: geçerli ve kullanılabilir', async () => {
  const p = await freePort();
  assert.ok(Number.isInteger(p) && p > 1023 && p < 65536);
});

test('sağlık yoklaması: gecikmeli hazır olunca true', async () => {
  let n = 0;
  const fetchFn = async () => {
    n++;
    if (n < 4) throw new Error('ECONNREFUSED');
    return { ok: true, json: async () => ({ ok: true, app: 'muhasebe' }) };
  };
  assert.equal(await waitForHealth('http://x', { fetchFn, sleepFn: async () => {}, timeoutMs: 5000 }), true);
  assert.equal(n, 4);
});

test('sağlık yoklaması: süre dolar → false; yanlış uygulama yanıtı → false; süreç öldüyse hemen false', async () => {
  const never = async () => { throw new Error('x'); };
  assert.equal(await waitForHealth('http://x', { fetchFn: never, sleepFn: async () => {}, timeoutMs: 1000, intervalMs: 250 }), false);
  const other = async () => ({ ok: true, json: async () => ({ ok: true, app: 'baska' }) });
  assert.equal(await waitForHealth('http://x', { fetchFn: other, sleepFn: async () => {}, timeoutMs: 500 }), false);
  let calls = 0;
  const f = async () => { calls++; throw new Error('x'); };
  assert.equal(await waitForHealth('http://x', { fetchFn: f, sleepFn: async () => {}, isAlive: () => false }), false);
  assert.equal(calls, 0);
});

test('LAN adresleri: yalnız özel ağ IPv4, loopback/IPv6/genel hariç', () => {
  const r = lanAddresses({
    lo: [{ family: 'IPv4', address: '127.0.0.1', internal: true }],
    eth0: [{ family: 'IPv4', address: '192.168.1.20', internal: false }, { family: 'IPv6', address: 'fe80::1', internal: false }],
    wifi: [{ family: 4, address: '10.0.0.7', internal: false }, { family: 'IPv4', address: '172.20.1.2', internal: false }, { family: 'IPv4', address: '172.32.0.1', internal: false }],
    pub: [{ family: 'IPv4', address: '8.8.8.8', internal: false }],
  });
  assert.deepEqual(r.map((x) => x.address), ['192.168.1.20', '10.0.0.7', '172.20.1.2']);
  assert.deepEqual(lanAddresses(undefined), []);
});

test('gezinme güvenliği: aynı kök ve harici bağlantı kuralları', () => {
  assert.equal(isSameOrigin('http://127.0.0.1:3000/x', 'http://127.0.0.1:3000'), true);
  assert.equal(isSameOrigin('http://127.0.0.1:3001/', 'http://127.0.0.1:3000'), false);
  assert.equal(isSameOrigin('http://evil.example/', 'http://127.0.0.1:3000'), false);
  assert.equal(isSameOrigin('not a url', 'http://127.0.0.1:3000'), false);
  assert.equal(isSafeExternal('https://example.com'), true);
  for (const bad of ['file:///etc/passwd', 'javascript:alert(1)', 'smb://x', 'data:text/html,x', '']) assert.equal(isSafeExternal(bad), false);
});

test('yol çözümü: paketli ve geliştirme modu, boşluklu/Türkçe yol', () => {
  const { resolvePaths } = require('../src/lib.cjs');
  const path = require('node:path');
  const win = path.win32;
  const r = resolvePaths({ isPackaged: true, resourcesPath: 'C:\\Users\\Ömer Çelik\\Muhasebe\\resources', dirname: '', join: win.join, exists: () => true });
  assert.equal(r.serverEntry, 'C:\\Users\\Ömer Çelik\\Muhasebe\\resources\\server\\src\\server.ts');
  assert.equal(r.tessdata, 'C:\\Users\\Ömer Çelik\\Muhasebe\\resources\\tessdata');
  assert.equal(resolvePaths({ isPackaged: true, resourcesPath: '/r', dirname: '', join: path.join, exists: () => false }).tessdata, null);
  assert.equal(resolvePaths({ isPackaged: false, resourcesPath: '/r', appDirEnv: '/x/app', dirname: '/d/src', join: path.join, exists: () => true }).serverEntry, '/x/app/src/server.ts');
  assert.equal(resolvePaths({ isPackaged: false, resourcesPath: '/r', dirname: '/d/src', join: path.join, exists: () => true }).serverEntry, '/app/src/server.ts');
});

test('swapDirs: yer değiştirir; ikinci adım başarısızsa eski veri yerine döner', () => {
  const fs = require('node:fs'); const os = require('node:os'); const path = require('node:path');
  const { swapDirs } = require('../src/lib.cjs');
  const d = fs.mkdtempSync(path.join(os.tmpdir(), 'swap-')); const p = (n) => path.join(d, n);
  fs.mkdirSync(p('data')); fs.writeFileSync(p('data/eski'), ''); fs.mkdirSync(p('yeni')); fs.writeFileSync(p('yeni/yeni'), '');
  swapDirs(fs, p('data'), p('yeni'), p('kenar'));
  assert.ok(fs.existsSync(p('data/yeni')) && fs.existsSync(p('kenar/eski')));
  assert.throws(() => swapDirs(fs, p('data'), p('yok'), p('kenar2')));
  assert.ok(fs.existsSync(p('data/yeni')) && !fs.existsSync(p('kenar2')));
});

test('port tercihi: önceki port boşsa korunur, doluysa veya geçersizse başka port', async () => {
  const net = require('node:net');
  const p = await freePort();
  assert.equal(await freePort(p), p);
  const s = net.createServer(); await new Promise((r) => s.listen(p, '0.0.0.0', r));
  const q = await freePort(p); assert.notEqual(q, p); assert.ok(q > 1023);
  s.close();
  assert.ok(await freePort(NaN) > 1023); assert.ok(await freePort(80) > 1023);
});
