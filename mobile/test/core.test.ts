import { test } from 'node:test';
import assert from 'node:assert/strict';
import { normalizeServerUrl } from '../src/core/url.ts';
import { normalizeInviteCode, isValidInviteFormat, formatInviteInput, isValidPasswordFormat, formatPasswordInput, isValidUsername, normalizePassword } from '../src/core/invite.ts';
import { backoffMs, MAX_MS } from '../src/core/backoff.ts';
import { createApi, ApiError } from '../src/core/api.ts';
import type { FetchLike, Uploader } from '../src/core/api.ts';

test('sunucu adresi normalleştirme: tablo', () => {
  const ok: Array<[string, string]> = [
    ['192.168.1.5:3000', 'http://192.168.1.5:3000'],
    ['  http://192.168.1.5:3000/ ', 'http://192.168.1.5:3000'],
    ['HTTPS://Demo.Example.com', 'https://demo.example.com'],
    ['muhasebe.local:8080', 'http://muhasebe.local:8080'],
    ['localhost:3000', 'http://localhost:3000'],
    ['10.0.0.7', 'http://10.0.0.7'],
  ];
  for (const [i, o] of ok) assert.equal(normalizeServerUrl(i), o, i);
  for (const [i, o] of [['muhasebe.firma.com', 'https://muhasebe.firma.com'], ['http://muhasebe.firma.com', 'https://muhasebe.firma.com'], ['172.32.0.1', 'https://172.32.0.1'], ['172.20.0.1:3000', 'http://172.20.0.1:3000'], ['10.evil.com', 'https://10.evil.com'], ['bilgisayar:3000', 'http://bilgisayar:3000']] as const) assert.equal(normalizeServerUrl(i), o, i); // alan adında parola açık gitmez
  const bad = ['', '   ', 'ftp://x.com', 'http://user:pw@x.com', 'http://x.com/yol', 'http://x.com?a=1', 'http://x.com#a', 'x y', 'http://', 'http://:3000', '999.1.1.1:3000', 'http://x.com:0', 'http://x.com:70000', 'javascript:alert(1)', 'http://-bad-.com', 'a'.repeat(300)];
  for (const b of bad) assert.equal(normalizeServerUrl(b), null, b);
});

test('davet kodu: normalleştirme ve biçim', () => {
  assert.equal(normalizeInviteCode('abcde-fghjk'), 'ABCDEFGHJK');
  assert.equal(normalizeInviteCode('o1il-0 0000'), '011100000'); // O→0, I/L→1
  assert.equal(isValidInviteFormat('ABCDE-FGHJK'), true);
  assert.equal(isValidInviteFormat('ABCDE-FGHJ'), false);
  assert.equal(isValidInviteFormat('ABCDE-FGHJU'), false); // U Crockford'da yok
  assert.equal(formatInviteInput('abcdefghjk12'), 'ABCDE-FGHJK');
  assert.equal(formatInviteInput('abc'), 'ABC');
});

test('geri çekilme: artar, tavanı aşmaz, sapma sınırlı', () => {
  assert.ok(backoffMs(1, () => 0.5) === 5000);
  assert.ok(backoffMs(2, () => 0.5) === 10000);
  assert.ok(backoffMs(3, () => 0.5) === 20000);
  for (let n = 1; n < 30; n++) for (const r of [0, 0.5, 0.999]) assert.ok(backoffMs(n, () => r) <= MAX_MS);
  assert.ok(backoffMs(20, () => 0.99) <= MAX_MS);
  assert.ok(backoffMs(0, () => 0.5) === 5000); // geçersiz giriş güvenli
});

function mkApi(fetchFn: FetchLike, uploader: Uploader = async () => ({ status: 201, body: '{"documentId":1,"duplicate":false}' }), token: string | null = 'tok') {
  return createApi('http://srv', { fetchFn, uploader, getToken: () => token, timeoutMs: 50, uploadTimeoutMs: 100 });
}
const res = (status: number, body: unknown) => ({ ok: status >= 200 && status < 300, status, text: async () => (typeof body === 'string' ? body : JSON.stringify(body)) });

test('api.health: yalnız muhasebe sunucusu true; ağ hatası/başka uygulama false', async () => {
  assert.equal(await mkApi(async () => res(200, { ok: true, app: 'muhasebe' })).health(), true);
  assert.equal(await mkApi(async () => res(200, { ok: true, app: 'baska' })).health(), false);
  assert.equal(await mkApi(async () => res(200, '<html>')).health(), false);
  assert.equal(await mkApi(async () => { throw new Error('x'); }).health(), false);
  assert.equal(await mkApi(async () => res(500, {})).health(), false);
});

test('api: jeton başlığı, hata eşleme, zaman aşımı, jetonsuz çağrı', async () => {
  let seen: Record<string, string> = {};
  const a = mkApi(async (_u, init) => { seen = init.headers; return res(200, { companyName: 'X' }); });
  assert.deepEqual(await a.me(), { companyName: 'X' });
  assert.equal(seen.Authorization, 'Bearer tok');
  await assert.rejects(() => mkApi(async () => res(401, { error: { code: 'UNAUTHENTICATED', message: 'Oturum geçersiz' } })).me(), (e: ApiError) => e.status === 401 && e.code === 'UNAUTHENTICATED');
  await assert.rejects(() => mkApi(async () => res(502, 'bad gateway')).me(), (e: ApiError) => e.status === 502 && /Sunucu hatası/.test(e.message));
  await assert.rejects(() => mkApi(async () => { throw new Error('net'); }).me(), (e: ApiError) => e.status === 0 && e.code === 'NETWORK');
  await assert.rejects(() => mkApi((_u, init) => new Promise((_r, rej) => init.signal?.addEventListener('abort', () => rej(new Error('abort'))))).me(), (e: ApiError) => e.code === 'TIMEOUT');
  await assert.rejects(() => mkApi(async () => res(200, 'html'), undefined, null).me(), (e: ApiError) => e.code === 'NO_TOKEN');
  await assert.rejects(() => mkApi(async () => res(200, 'html')).me(), (e: ApiError) => e.code === 'BAD_RESPONSE');
});

test('api.redeem: kodu gövdede yollar, jeton başlığı OLMADAN; hata mesajı sunucudan', async () => {
  let h: Record<string, string> = {}; let b = '';
  const a = mkApi(async (_u, init) => { h = init.headers; b = init.body ?? ''; return res(200, { token: 'T' }); }, undefined, null);
  assert.deepEqual(await a.redeem('ABCDEFGHJK', 'Telefon'), { token: 'T' });
  assert.equal(h.Authorization, undefined);
  assert.deepEqual(JSON.parse(b), { code: 'ABCDEFGHJK', label: 'Telefon' });
  await assert.rejects(() => mkApi(async () => res(401, { error: { code: 'BAD_INVITE', message: 'Kod geçersiz, kullanılmış veya süresi dolmuş' } }), undefined, null).redeem('X', 'T'), (e: ApiError) => e.code === 'BAD_INVITE' && /geçersiz/.test(e.message));
  await assert.rejects(() => mkApi(async () => res(429, { error: { code: 'RATE_LIMIT', message: 'Çok fazla deneme' } }), undefined, null).redeem('X', 'T'), (e: ApiError) => e.status === 429);
});

test('api.uploadDocument: 201 → sonuç; duplicate; 415 hata; ağ kopması → NETWORK', async () => {
  const f: FetchLike = async () => res(200, {});
  let url = '';
  const up = (status: number, body: string): Uploader => async (u) => { url = u; return { status, body }; };
  assert.deepEqual(await mkApi(f, up(201, '{"documentId":7,"duplicate":false}')).uploadDocument('file:///a.jpg', null), { documentId: 7, duplicate: false });
  assert.equal(url, 'http://srv/api/m/documents');
  assert.deepEqual(await mkApi(f, up(201, '{"documentId":7,"duplicate":true}')).uploadDocument('file:///a.jpg', 3), { documentId: 7, duplicate: true });
  assert.equal(url, 'http://srv/api/m/documents?requestId=3');
  const urls: string[] = []; const rec = async (u: string) => { urls.push(u); return { status: 201, body: '{"documentId":7}' }; };
  await mkApi(f, rec).uploadDocument('x', 3, 'z'); await mkApi(f, rec).uploadDocument('x', null, 'z'); await mkApi(f, rec).uploadDocument('x', null);
  assert.deepEqual(urls.map((u) => u.split('/documents')[1]), ['?requestId=3&kind=z', '?kind=z', '']);
  await assert.rejects(() => mkApi(f, up(415, '{"error":{"code":"BAD_TYPE","message":"Yalnız JPEG, PNG veya PDF kabul edilir"}}')).uploadDocument('x', null), (e: ApiError) => e.status === 415 && e.code === 'BAD_TYPE');
  await assert.rejects(() => mkApi(f, async () => { throw new Error('kopt'); }).uploadDocument('x', null), (e: ApiError) => e.status === 0);
  await assert.rejects(() => mkApi(f, up(201, 'html')).uploadDocument('x', null), (e: ApiError) => e.code === 'BAD_RESPONSE');
  await assert.rejects(() => mkApi(f, up(201, '{}'), null).uploadDocument('x', null), (e: ApiError) => e.code === 'NO_TOKEN');
});

test('parola/kullanıcı adı biçimi', () => {
  assert.equal(isValidPasswordFormat('abcd-efgh-jkmn'), true);
  assert.equal(isValidPasswordFormat('ABCD EFGH JKMN'), true);
  assert.equal(isValidPasswordFormat('ABCD-EFGH-JKM'), false);
  assert.equal(isValidPasswordFormat('ABCD-EFGH-JKMU'), false);
  assert.equal(normalizePassword('oi1l-abcd-efgh'), '0111ABCDEFGH');
  assert.equal(formatPasswordInput('abcdefghjkmn99'), 'ABCD-EFGH-JKMN');
  assert.equal(formatPasswordInput('abcdef'), 'ABCD-EF');
  assert.equal(isValidUsername(' Pellumbi.Mutfak '), true);
  for (const b of ['ab', 'a b', 'ç.user', '', 'x'.repeat(31)]) assert.equal(isValidUsername(b), false, b);
});

test('api.login: gövde ve jetonsuz çağrı; yanlış parola 401 mesajı', async () => {
  let b = ''; let h: Record<string, string> = {};
  const a = mkApi(async (_u, init) => { b = init.body ?? ''; h = init.headers; return res(200, { token: 'T' }); }, undefined, null);
  assert.deepEqual(await a.login('pellumbi', 'ABCDEFGHJKMN', 'Telefon'), { token: 'T' });
  assert.deepEqual(JSON.parse(b), { username: 'pellumbi', password: 'ABCDEFGHJKMN', label: 'Telefon' });
  assert.equal(h.Authorization, undefined);
  await assert.rejects(() => mkApi(async () => res(401, { error: { code: 'BAD_CREDENTIALS', message: 'Kullanıcı adı veya parola hatalı' } }), undefined, null).login('x', 'y', 'T'), (e: ApiError) => e.status === 401 && /hatalı/.test(e.message));
});

test('dil: app/public/i18n.js ile birebir aynı; eksik çeviri Türkçe görünür; varsayılan telefon dili', async () => {
  const { readFileSync } = await import('node:fs');
  const { toTs } = await import('../../app/scripts/dil-kopyala.mjs' as string) as { toTs: (s: string) => string };
  assert.equal(readFileSync(decodeURI(new URL('../src/core/i18n.ts', import.meta.url).pathname), 'utf8'), toTs(readFileSync(decodeURI(new URL('../../app/public/i18n.js', import.meta.url).pathname), 'utf8')));
  const { SQ, pickLang, tr, when } = await import('../src/core/i18n.ts');
  assert.equal(tr('sq', 'olmayan metin'), 'olmayan metin'); assert.equal(tr('tr', 'Parola'), 'Parola'); assert.equal(tr('sq', 'Parola'), 'Fjalëkalimi');
  assert.deepEqual([pickLang(null, 'tr-TR'), pickLang(null, 'sq-XK'), pickLang(null, undefined), pickLang('tr', 'sq'), pickLang('xx', 'en-GB'), pickLang('en', 'tr'), pickLang(null, 'de')], ['tr', 'sq', 'sq', 'tr', 'en', 'en', 'sq']);
  const now = new Date(2026, 11, 29, 20, 0); assert.equal(when('tr', new Date(2026, 11, 29, 18, 55).toISOString(), now), 'Bugün 18.55'); assert.equal(when('sq', '2027-01-10', now), '10 janar'); assert.equal(when('sq', 'bozuk', now), '');
  // Ekranlarda t('…') ile geçen her metnin çevirisi var
  for (const f of ['../src/screens/FinanceViews.tsx', '../../app/public/durum.js', '../src/screens/MainScreen.tsx', '../src/screens/CodeScreen.tsx', '../src/screens/SetupScreen.tsx', '../../app/public/m.js']) for (const m of readFileSync(decodeURI(new URL(f, import.meta.url).pathname), 'utf8').matchAll(/\bt\('((?:[^'\\]|\\.)+)'\)/g)) assert.ok(Object.hasOwn(SQ, (m[1] as string).replace(/\\'/g, "'")), `${f}: ${m[1]}`);
});

test('önbellek: yalnız aynı ayın özeti döner; bozuk veri yok sayılır; çıkışta hepsi silinir; bordro anahtarı yok', async () => {
  const { CACHE_KEYS, clearCaches, loadSummary, saveSummary } = await import('../src/core/finance.ts');
  const m = new Map<string, string>(); const st = { getItem: async (k: string) => m.get(k) ?? null, setItem: async (k: string, v: string) => { m.set(k, v); }, removeItem: async (k: string) => { m.delete(k); } };
  const s = { period: '2026-11', asOf: '2026-12-01T10:00:00Z', months: [], income: 5 } as never;
  assert.equal(await loadSummary(st, '2026-11'), null); await saveSummary(st, s);
  assert.deepEqual(await loadSummary(st, '2026-11'), s); assert.equal(await loadSummary(st, '2026-12'), null);
  m.set('cache-summary-v1', '{bozuk'); assert.equal(await loadSummary(st, '2026-11'), null);
  m.set('cache-lists-v1', 'x'); await clearCaches(st); assert.equal(m.size, 0); assert.ok(CACHE_KEYS.every((k) => !/pay|bordro/i.test(k)));
  await saveSummary({ ...st, setItem: async () => { throw new Error('dolu'); } }, s); // depolama dolu: uygulama düşmez
});
test('bordro kâğıdı: satırlar toplama uyar, metin kaçışlanır; ay hesabı', async () => {
  const { slipHtml } = await import('../src/core/finance.ts'); const { slipRows, eur, addMonth, monthLabel, thisMonth } = await import('../src/core/i18n.ts');
  const l = { id: 1, firstName: 'a', lastName: 'b', personalNo: '1', base: 100000, overtime: 0, holiday: 0, night: 0, bonus: 5000, gross: 105000, employeePension: 5250, employerPension: 5250, taxBase: 99750, tax: 7075, deduction: 1000, net: 91675 };
  const r = slipRows(l); const v = (k: string) => r.find((x) => x[0] === k)?.[1] ?? 0; assert.equal(v('Brüt ücret') + v('Emeklilik kesintisi') + v('Ücret vergisi') + v('Avans ve diğer kesinti'), v('Ödenecek net ücret')); assert.ok(!r.some((x) => x[0] === 'Gece zammı'));
  assert.ok(!slipHtml('<script>', 'x', '"&', '', [['<b>', '1', true]], 't').match(/<script>|<b><\/td>/));
  assert.equal(eur(-123456789), '−1.234.567,89 €'); assert.equal(addMonth('2026-01', -1), '2025-12'); assert.equal(addMonth('2026-12', 1), '2027-01'); assert.equal(monthLabel('sq', '2026-12'), 'Dhjetor 2026'); assert.equal(thisMonth(new Date(2026, 0, 5)), '2026-01');
});
test('giriş mesajı: panelin yazdığı mesaj iki dilde de okunur; adres ve kilit süresi', async () => {
  const { message, parseMessage, tr } = await import('../src/core/i18n.ts');
  for (const l of ['tr', 'sq', 'en'] as const) for (const a of ['https://defteri.ornek.com', 'http://192.168.1.20:3000']) {
    const g = parseMessage(message(l, a, 'pellumbi.mutfak', 'ABCD-EFGH-JKMN')); assert.deepEqual(g, { address: a, username: 'pellumbi.mutfak', password: 'ABCD-EFGH-JKMN' }); assert.equal(normalizeServerUrl(g!.address), a); assert.ok(isValidPasswordFormat(g!.password)); assert.ok(isValidUsername(g!.username));
  }
  for (const x of ['', '192.168.1.20:3000', 'Adres: x', message('sq', '', 'a.b.c', 'ABCD-EFGH-JKMN'), 'x'.repeat(9999)]) assert.equal(parseMessage(x), null);
  assert.equal(normalizeServerUrl(parseMessage('Adres: http://x.com/yol\nKullanıcı adı: abc\nParola: ABCD-EFGH-JKMN')!.address), null); // kötü adres yine reddedilir
  assert.equal(tr('sq', 'Çok fazla yanlış deneme. 7 dakika sonra yeniden deneyin.'), 'Shumë përpjekje të gabuara. Provoni përsëri pas 7 minutash.'); assert.equal(tr('sq', 'bilinmeyen 7 şey'), 'bilinmeyen 7 şey');
});
