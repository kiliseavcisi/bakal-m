// Logo (docs/AD.md, "Logo: T hesabı")
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import { existsSync, readFileSync } from 'node:fs';
import type { AddressInfo } from 'node:net';
import { createApp } from '../src/server.ts';
import { AD } from '../src/core/ad.ts';
import { setup } from './helpers.ts';
import { assertNetwork } from '../src/net.ts';
import type { IncomingMessage } from 'node:http';

const at = (p: string): URL => new URL(p, import.meta.url); const bytes = (p: string): Buffer => readFileSync(at(p));
const PNG = '89504e470d0a1a0a';
test('logo: dosyalar var, doğru türde ve güvenli; logodaki ad uygulamanın adı', () => {
  for (const f of ['../public/logo/logo.svg', '../public/logo/favicon.svg']) { const s = bytes(f).toString('utf8'); assert.match(s, /^<svg /); assert.ok(s.includes(`<title>${AD}</title>`), `${f}: ad değişmiş, logo yeniden hazırlanmalı`); assert.ok(!/<script|\s(?:xlink:)?href=|\son\w+=|<foreignObject/i.test(s), f); }
  for (const f of ['../public/logo/apple-touch-icon.png', ...['icon', 'adaptive-icon-foreground', 'adaptive-icon-monochrome', 'bildirim', 'logo'].map((n) => `../../mobile/assets/${n}.png`)]) assert.equal(bytes(f).subarray(0, 8).toString('hex'), PNG, f);
  for (const f of ['../public/logo/favicon.ico', '../../desktop/simge/defteri.ico']) assert.equal(bytes(f).subarray(0, 4).toString('hex'), '00000100', f);
});
test('logo: telefon uygulamasının ayarı var olan dosyaları gösterir, kimlik değişmez', () => {
  const e = JSON.parse(bytes('../../mobile/app.json').toString('utf8')).expo; assert.equal(e.android.package, 'com.example.muhasebefatura');
  const n = e.plugins.find((p: unknown) => Array.isArray(p) && p[0] === 'expo-notifications')[1];
  for (const f of [e.icon, e.android.adaptiveIcon.foregroundImage, e.android.adaptiveIcon.monochromeImage, n.icon]) assert.ok(existsSync(at(`../../mobile/${f}`)), f);
});
test('logo: sayfalar simgeleri kendi sunucusundan alır; giriş, menü ve telefonda yazılı karşılığı var', async () => {
  const c = setup(); const app = createApp(c.db, { dataDir: c.dir, secret: c.secret }); const srv = createServer((q, r) => void app(q, r)); await new Promise<void>((r) => srv.listen(0, '127.0.0.1', () => r())); const base = `http://127.0.0.1:${(srv.address() as AddressInfo).port}`;
  try {
    for (const page of ['/', '/m']) { const r = await fetch(base + page); const html = await r.text(); assert.match(r.headers.get('content-security-policy') ?? '', /img-src 'self'/); const urls = [...html.matchAll(/<link rel="(?:icon|apple-touch-icon)" href="([^"]+)"/g)].map((m) => m[1]!); assert.equal(urls.length, 3); for (const u of [...urls, '/logo.svg']) { const q = await fetch(base + u); assert.equal(q.status, 200, u); assert.match(q.headers.get('content-type') ?? '', /^image\//); assert.ok((await q.arrayBuffer()).byteLength > 500); } }
  } finally { srv.close(); }
  for (const f of ['app', 'giris', 'm']) assert.match(bytes(`../public/${f}.js`).toString('utf8'), /h\('img', \{ src: '\/logo\.svg', alt: AD,/);
});
test('ekran: sayfaya eklenen dizi açılır, yoksa "[object …]" yazısı görünür', () => {
  const s = bytes('../public/ozet.js').toString('utf8'); assert.match(s, /\.\.\.\(v\.expenses\.length \? \[h\('h2', \{\}, 'En büyük giderler'\)/);
});
test('dil düğmeleri: uzun firma adı English düğmesini ekran dışına itmez', () => {
  const css = bytes('../public/style.css').toString('utf8'); assert.match(css, /\.lang\{flex:none\}/); assert.match(css, /\.mobile \.top\{flex-wrap:wrap\}/);
  const rn = bytes('../../mobile/src/screens/styles.ts').toString('utf8'); assert.match(rn, /lang: \{ flexShrink: 0/); assert.match(rn, /top: \{[^}]*flexWrap: 'wrap'/);
});
test('telefon sayfası: kullandığı her dosya telefona açık, ana ekrana eklenebilir, çevrimdışı kopya tutmaz', () => {
  const html = bytes('../public/m.html').toString('utf8'), js = bytes('../public/m.js').toString('utf8'); const man = JSON.parse(bytes('../public/m.webmanifest').toString('utf8'));
  assert.deepEqual([man.name, man.start_url, man.display], [AD, '/m', 'standalone']); assert.ok(html.includes(`web-app-title" content="${AD}"`));
  const urls = [...[...html.matchAll(/(?:href|src)="(\/[^"]+)"/g)].map((m) => m[1]!), ...[...js.matchAll(/(?:from|src:) '(\/[^']+)'/g)].map((m) => m[1]!), ...man.icons.map((i: { src: string }) => i.src)]; assert.ok(urls.length >= 11);
  const req = { socket: { remoteAddress: '192.168.1.5' }, headers: {} } as unknown as IncomingMessage; const server = bytes('../src/server.ts').toString('utf8');
  for (const u of urls) { assert.doesNotThrow(() => assertNetwork(req, u, { lanPhoneOnly: true }), u); assert.ok(server.includes(`'${u}': {`), `${u} sunulmuyor`); }
  assert.ok(!/serviceWorker/.test(js));
});
