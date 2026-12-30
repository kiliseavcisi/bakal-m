import { test, after } from 'node:test';
import assert from 'node:assert/strict';
import { createServer } from 'node:http';
import type { Server } from 'node:http';
import { mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { openDb } from '../src/db/db.ts';
import { createUser } from '../src/services/auth.ts';
import { createApp } from '../src/server.ts';
import { jpeg } from './helpers.ts';

const db = openDb(':memory:');
const dataDir = mkdtempSync(join(tmpdir(), 'e2e-'));
createUser(db, 'x@test.example', 'X', 'parola-123456');
const app = createApp(db, { dataDir, secret: Buffer.from('s'.repeat(32)) });
const server: Server = createServer((q, r) => void app(q, r));
await new Promise<void>((r) => server.listen(0, '127.0.0.1', r));
const base = `http://127.0.0.1:${(server.address() as { port: number }).port}`;
after(() => server.close());

async function req(method: string, path: string, token?: string, body?: unknown, raw?: Buffer): Promise<{ status: number; json: any; headers: Headers; buf: Buffer }> {
  const headers: Record<string, string> = {};
  if (token) headers.Authorization = `Bearer ${token}`;
  let payload: BodyInit | undefined;
  if (raw) payload = raw as unknown as BodyInit;
  else if (body !== undefined) { headers['Content-Type'] = 'application/json'; payload = JSON.stringify(body); }
  const r = await fetch(base + path, { method, headers, body: payload });
  const buf = Buffer.from(await r.arrayBuffer());
  let json: any = null;
  if ((r.headers.get('content-type') ?? '').includes('json')) json = JSON.parse(buf.toString('utf-8'));
  return { status: r.status, json, headers: r.headers, buf };
}

const b64 = (s: string): string => Buffer.from(s, 'utf-8').toString('base64');
let ut = '';
let companyA = 0;
let companyB = 0;
let dt = '';

test('kimlik: giriş gerekli, yanlış parola, güvenlik başlıkları', async () => {
  assert.equal((await req('GET', '/api/companies')).status, 401);
  assert.equal((await req('POST', '/api/login', undefined, { email: 'x@test.example', password: 'yanlis-parola-1' })).status, 401);
  const r = await req('POST', '/api/login', undefined, { email: 'x@test.example', password: 'parola-123456' });
  assert.equal(r.status, 200);
  ut = r.json.token;
  const page = await req('GET', '/');
  assert.equal(page.status, 200);
  assert.match(page.headers.get('content-security-policy') ?? '', /default-src 'self'/);
  assert.equal(page.headers.get('x-content-type-options'), 'nosniff');
  assert.equal((await req('GET', '/etc/passwd')).status, 404);
  assert.equal((await req('GET', '/../src/server.ts')).status, 404);
});

test('API: JSON zorunlu, bozuk gövde, büyük gövde', async () => {
  const r = await fetch(base + '/api/login', { method: 'POST', headers: { 'Content-Type': 'text/plain' }, body: 'x' });
  assert.equal(r.status, 415);
  const r2 = await fetch(base + '/api/login', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: '{bozuk' });
  assert.equal(r2.status, 400);
  const big = await req('POST', '/api/m/documents', 'x'.repeat(30), undefined, Buffer.alloc(11 * 1024 * 1024));
  assert.ok([401, 413].includes(big.status));
});

test('uçtan uca: içe aktar → davet → mobil yükleme → inceleme → onay → rapor', async () => {
  const csv = 'Emri;NUI;TVSH\nRestoran Alfa;810000001;po\nRestoran Beta;810000002;po\n';
  const pv = await req('POST', '/api/companies/import/preview', ut, { filename: 'm.csv', contentBase64: b64(csv) });
  assert.equal(pv.status, 200);
  assert.equal(pv.json.preview.summary.new, 2);
  const ap = await req('POST', '/api/companies/import/apply', ut, { filename: 'm.csv', contentBase64: b64(csv), mapping: pv.json.mapping, confirmNewCount: 2 });
  assert.equal(ap.status, 200);
  const list = (await req('GET', '/api/companies', ut)).json.companies as Array<{ id: number; name: string }>;
  companyA = list.find((c) => c.name === 'Restoran Alfa')!.id;
  companyB = list.find((c) => c.name === 'Restoran Beta')!.id;

  // açılış mizanı
  const tb = 'kod;ad;borc;alacak\n1010;Banka;1000,00;\n3010;Sermaye;;1000,00\n';
  const op = await req('POST', `/api/companies/${companyA}/opening/apply`, ut, { filename: 'tb.csv', contentBase64: b64(tb), mapping: { code: 0, name: 1, debit: 2, credit: 3 }, cutoffDate: '2026-01-01', moneyFormat: 'eu', controlTotal: '1.000,00' });
  assert.equal(op.status, 200, JSON.stringify(op.json));

  // davet + mobil
  const inv = await req('POST', `/api/companies/${companyA}/invites`, ut, { label: 'telefon' });
  assert.equal(inv.status, 201);
  const red = await req('POST', '/api/device/redeem', undefined, { code: inv.json.code, label: 'Test' });
  assert.equal(red.status, 200);
  dt = red.json.token;
  assert.equal((await req('POST', '/api/device/redeem', undefined, { code: inv.json.code, label: 'Test' })).status, 401); // tek kullanım
  assert.equal((await req('GET', '/api/m/me', dt)).json.companyName, 'Restoran Alfa');
  // cihaz büro API'sine erişemez; büro kullanıcısı mobil API'ye erişemez
  assert.equal((await req('GET', '/api/companies', dt)).status, 403);
  assert.equal((await req('GET', '/api/m/documents', ut)).status, 403);

  const up = await req('POST', '/api/m/documents', dt, undefined, jpeg(100));
  assert.equal(up.status, 201);
  const docId = up.json.documentId as number;
  assert.equal((await req('POST', '/api/m/documents', dt, undefined, jpeg(100))).json.duplicate, true);
  assert.equal((await req('POST', '/api/m/documents', dt, undefined, Buffer.from('MZ-zararli'))).status, 415);
  const mine = (await req('GET', '/api/m/documents', dt)).json.documents as Array<{ id: number; status: string }>;
  assert.equal(mine.length, 1);
  assert.equal(mine[0]!.status, 'INCELEMEDE');

  // büro: belgeyi gör, onayla
  const file = await req('GET', `/api/companies/${companyA}/documents/${docId}/file`, ut);
  assert.equal(file.status, 200);
  assert.equal(file.buf.equals(jpeg(100)), true);
  assert.match(file.headers.get('content-security-policy') ?? '', /sandbox/);
  const body = { documentId: docId, supplierName: 'Gıda Ltd', supplierTaxId: '810999000', invoiceNo: 'A-1', date: '2026-12-01', moneyFormat: 'eu', lines: [{ description: 'un', net: '100,00', vatPercent: 18 }], vat: '18,00', total: '118,00', expenseAccountCode: '5010' };
  const bad = await req('POST', `/api/companies/${companyA}/invoices`, ut, { ...body, total: '119,00' });
  assert.equal(bad.status, 422);
  const ok = await req('POST', `/api/companies/${companyA}/invoices`, ut, body);
  assert.equal(ok.status, 201, JSON.stringify(ok.json));
  const dup = await req('POST', `/api/companies/${companyA}/invoices`, ut, { ...body, documentId: null, invoiceNo: 'a 1' });
  assert.equal(dup.status, 422);
  assert.match(dup.json.error.message, /Mükerrer/);
  assert.equal((await req('GET', '/api/m/documents', dt)).json.documents[0].status, 'ONAYLANDI');

  const tbr = (await req('GET', `/api/companies/${companyA}/reports/trial-balance`, ut)).json;
  assert.equal(tbr.balanced, true);
  assert.equal(tbr.totalDebit, 100000 + 11800);
  const vat = (await req('GET', `/api/companies/${companyA}/reports/vat-book?period=2026-12`, ut)).json;
  assert.equal(vat.totals.vat18, 1800);
  const csv2 = await req('GET', `/api/companies/${companyA}/reports/vat-book.csv?period=2026-12`, ut);
  assert.match(csv2.headers.get('content-type') ?? '', /text\/csv/);
  assert.equal((await req('GET', `/api/companies/${companyA}/reports/vat-book?period=2026-13`, ut)).status, 400);
  const integ = (await req('GET', `/api/companies/${companyA}/integrity`, ut)).json;
  assert.equal(integ.ledger.ok, true);
  assert.equal(integ.audit.ok, true);
});

test('tenant: Beta cihazı/verisi Alfa belgesine erişemez', async () => {
  const inv = await req('POST', `/api/companies/${companyB}/invites`, ut, { label: 'beta' });
  const red = await req('POST', '/api/device/redeem', undefined, { code: inv.json.code, label: 'Beta tel' });
  const bt = red.json.token as string;
  assert.equal((await req('GET', '/api/m/documents', bt)).json.documents.length, 0);
  // Alfa'nın dosyasını Beta firması altında isteme (id doğru, firma yanlış)
  assert.equal((await req('GET', `/api/companies/${companyB}/documents/1/file`, ut)).status, 404);
  const b = (await req('GET', `/api/companies/${companyB}/reports/trial-balance`, ut)).json;
  assert.equal(b.rows.length, 0);
  // talepler firmaya özel
  await req('POST', `/api/companies/${companyA}/requests`, ut, { title: 'Kasım ekstresi', detail: '' });
  assert.equal((await req('GET', '/api/m/requests', bt)).json.requests.length, 0);
  assert.equal((await req('GET', '/api/m/requests', dt)).json.requests.length, 1);
  // geçersiz id'ler
  assert.equal((await req('GET', '/api/companies/abc/documents', ut)).status, 404);
  assert.equal((await req('GET', `/api/companies/0/documents`, ut)).status, 400);
});

test('çıkış oturumu kapatır; cihaz iptali anında etkili', async () => {
  const devs = (await req('GET', `/api/companies/${companyA}/invites`, ut)).json.devices as Array<{ id: number }>;
  assert.equal((await req('POST', `/api/devices/${devs[0]!.id}/revoke`, ut)).status, 200);
  assert.equal((await req('GET', '/api/m/me', dt)).status, 401);
  assert.equal((await req('POST', '/api/logout', ut)).status, 200);
  assert.equal((await req('GET', '/api/companies', ut)).status, 401);
});

test('sağlık yoklaması kimliksiz çalışır ve veri sızdırmaz', async () => {
  const r = await req('GET', '/api/health');
  assert.equal(r.status, 200);
  assert.deepEqual(r.json, { ok: true, app: 'muhasebe' });
});

test('müşteri hesabı: oluştur → telefonla giriş → sıfırla → pasifleştir; kilit ve sızıntı yok', async () => {
  ut = (await req('POST', '/api/login', undefined, { email: 'x@test.example', password: 'parola-123456' })).json.token;
  const cr = await req('POST', `/api/companies/${companyA}/customer-logins`, ut, { username: ' Pellumbi.Mutfak ' });
  assert.equal(cr.status, 201, JSON.stringify(cr.json));
  assert.equal(cr.json.username, 'pellumbi.mutfak');
  const pw = cr.json.password as string;
  assert.match(pw, /^[0-9A-HJKMNP-TV-Z]{4}-[0-9A-HJKMNP-TV-Z]{4}-[0-9A-HJKMNP-TV-Z]{4}$/);
  // geçersiz / yinelenen ad
  assert.equal((await req('POST', `/api/companies/${companyA}/customer-logins`, ut, { username: 'a b' })).status, 400);
  assert.equal((await req('POST', `/api/companies/${companyA}/customer-logins`, ut, { username: 'PELLUMBI.mutfak' })).status, 409);
  const dtOther = (await req('POST', '/api/device/login', undefined, { username: 'pellumbi.mutfak', password: pw })).json.token as string;
  // yetki: cihaz hesap yönetemez, kimliksiz giriş listeleyemez
  assert.equal((await req('POST', `/api/companies/${companyA}/customer-logins`, dtOther, { username: 'hack.user' })).status, 403);
  assert.equal((await req('GET', `/api/companies/${companyA}/customer-logins`)).status, 401);
  // giriş: küçük harf + boşluk + tire toleransı
  const ok = await req('POST', '/api/device/login', undefined, { username: 'PELLUMBI.mutfak', password: pw.toLowerCase().replace(/-/g, ' '), label: 'Tel' });
  assert.equal(ok.status, 200, JSON.stringify(ok.json));
  const t1 = ok.json.token as string;
  assert.equal((await req('GET', '/api/m/me', t1)).json.companyName, 'Restoran Alfa');
  // listede parola/hash yok
  const lst = await req('GET', `/api/companies/${companyA}/customer-logins`, ut);
  assert.equal(lst.status, 200);
  assert.ok(!JSON.stringify(lst.json).includes('pw_'));
  const loginId = (lst.json.logins as Array<{ id: number }>)[0]!.id;
  // sıfırla → eski oturum ölür, eski parola geçmez, yeni geçer
  const rs = await req('POST', `/api/customer-logins/${loginId}/reset`, ut, {});
  assert.equal(rs.status, 200);
  assert.equal((await req('GET', '/api/m/me', t1)).status, 401);
  assert.equal((await req('POST', '/api/device/login', undefined, { username: 'pellumbi.mutfak', password: pw })).status, 401);
  const ok2 = await req('POST', '/api/device/login', undefined, { username: 'pellumbi.mutfak', password: rs.json.password });
  assert.equal(ok2.status, 200);
  // pasifleştir → oturum ölür, giriş genel hata
  assert.equal((await req('POST', `/api/customer-logins/${loginId}/disable`, ut, { disabled: true })).status, 200);
  assert.equal((await req('GET', '/api/m/me', ok2.json.token)).status, 401);
  const dis = await req('POST', '/api/device/login', undefined, { username: 'pellumbi.mutfak', password: rs.json.password });
  assert.equal(dis.status, 401);
  assert.equal(dis.json.error.message, 'Kullanıcı adı veya parola hatalı');
  // bilinmeyen kullanıcı ile aynı mesaj
  const unk = await req('POST', '/api/device/login', undefined, { username: 'yok.kimse', password: 'ABCD-EFGH-JKMN' });
  assert.equal(unk.json.error.message, dis.json.error.message);
  // kaba kuvvet: kilit
  let last = 0;
  for (let i = 0; i < 6; i++) last = (await req('POST', '/api/device/login', undefined, { username: 'brute.force', password: 'x' + i })).status;
  assert.equal(last, 429);
  // düz parola DB ve audit'te yok
  const dump = JSON.stringify(db.prepare('SELECT payload FROM audit_events').all()) + JSON.stringify(db.prepare('SELECT * FROM customer_logins').all());
  assert.ok(!dump.includes(pw.replace(/-/g, '')) && !dump.includes(rs.json.password.replace(/-/g, '')));
});

test('v2 uçları: yalnız büro oturumu, tekrar anahtarı, doğrulama, panel dosyaları', async () => {
  const co = companyB; const p = (await req('GET', '/api/overview', ut)).json.period as string;
  const gets = ['/api/overview', `/api/companies/${co}/status?period=${p}`, `/api/companies/${co}/sales?period=${p}`, `/api/companies/${co}/invoices?period=${p}`, `/api/companies/${co}/balances`, `/api/companies/${co}/reports/profit-loss?from=2026-01-01&to=2026-12-31`, `/api/companies/${co}/reports/balance-sheet?asOf=2026-12-31`, `/api/companies/${co}/reports/sales-book.csv?period=${p}`, `/api/companies/${co}/reports/profit-loss.csv?from=2026-01-01&to=2026-12-31`, `/api/companies/${co}/supplier-suggestion?name=x&taxId=`];
  const posts = ['documents', 'sales', 'payments', 'entries', 'no-sales', 'update', 'entries/1/void', 'invoices/1/vat-rule'].map((x) => `/api/companies/${co}/${x}`).concat('/api/requests/bulk');
  for (const g of gets) { assert.equal((await req('GET', g, ut)).status, 200, g); assert.equal((await req('GET', g)).status, 401, g); if (dt) assert.ok([401, 403].includes((await req('GET', g, dt)).status), g); }
  for (const x of posts) { assert.equal((await req('POST', x, undefined, {})).status, 401, x); if (dt) assert.ok([401, 403].includes((await req('POST', x, dt, {})).status), x); assert.ok([400, 404, 415].includes((await req('POST', x, ut, {})).status), x); }
  const body = JSON.stringify({ kind: 'daily', docNo: 'Z9', date: '2026-01-05', priceMode: 'gross', moneyFormat: 'auto', paidAccountCode: '1010', lines: [{ amount: '118.00', vatPercent: 18 }] });
  const send = async (b: string) => (await fetch(`${base}/api/companies/${co}/sales`, { method: 'POST', headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${ut}`, 'Idempotency-Key': 'aynianahtar1' }, body: b })).json() as Promise<{ saleId: number }>;
  assert.equal((await send(body)).saleId, (await send(body)).saleId);
  assert.equal((await req('POST', `/api/companies/${co}/sales`, ut, { ...JSON.parse(body), docNo: 'Z10', lines: [{ amount: '1.234', vatPercent: 18 }] })).status, 422); // belirsiz tutar
  for (const f of ['/ui.js', '/inceleme.js', '/isler.js', '/raporlar.js', '/firmalar.js', '/ayarlar.js', '/bordro.js', '/banka.js', '/kasa.js', '/durum.js', '/i18n.js', '/pdf.mjs', '/pdf.worker.mjs', '/fonts/instrument-sans-latin.woff2']) assert.equal((await req('GET', f)).status, 200, f);
});

test('V4 uçları: ekstre önizleme → al → eşle → geri al; yetki; döviz; demirbaş; haber', async () => {
  const B = `/api/companies/${companyA}`; const P = async (p: string, b: unknown) => req('POST', B + p, ut, b);
  const csv = b64('Banka\n\nData;Përshkrimi;Debi;Kredi;Bilanci\n01.12.2026;Komision;3,50;;96,50\n02.12.2026;Provizion;1,00;;95,50\n'); const f = { filename: 'e.csv', contentBase64: csv, account: '1020' };
  const inv = await P('/invites', { label: 't4' }); const phone = (await req('POST', '/api/device/redeem', undefined, { code: inv.json.code, label: 't4' })).json.token as string;
  for (const [m, p] of [['GET', '/bank'], ['POST', '/bank/preview'], ['POST', '/bank/import'], ['POST', '/bank/lines/1/match'], ['POST', '/vat-carry'], ['GET', '/assets'], ['POST', '/depreciation'], ['GET', '/kasa'], ['POST', '/kasa/folder'], ['POST', '/kasa/folder/remove'], ['POST', '/kasa/scan'], ['POST', '/kasa/files/1/preview'], ['POST', '/kasa/files/1/import'], ['POST', '/kasa/files/1/dismiss'], ['POST', '/kasa/files/1/reopen']] as const) { assert.equal((await req(m, B + p)).status, 401, p); assert.equal((await req(m, B + p, phone, m === 'POST' ? {} : undefined)).status, 403, p); }
  const pv = await P('/bank/preview', f); assert.equal(pv.status, 200); assert.equal(pv.json.preview.fresh, 2); assert.equal(pv.json.preview.chain, 'ok');
  assert.equal((await P('/bank/preview', { ...f, contentBase64: b64('A;B\n1;2\n') })).json.preview, null);
  assert.equal((await P('/bank/preview', { ...f, mapping: { date: 99 } })).status, 400);
  assert.equal((await P('/bank/import', { ...f, expectedNew: 5 })).status, 409);
  assert.equal((await P('/bank/import', { ...f, expectedNew: 2 })).status, 201);
  const v = await req('GET', B + '/bank?account=1020', ut); assert.equal(v.json.openCount, 2); const id = v.json.rows[0].id;
  assert.equal((await req('POST', `/api/companies/${companyB}/bank/lines/${id}/match`, ut, { kind: 'account', code: '5040' })).status, 404);
  assert.equal((await P(`/bank/lines/${id}/match`, { kind: 'account', code: '5040' })).status, 201); assert.equal((await P(`/bank/lines/${id}/match`, { kind: 'account', code: '5040' })).status, 409); assert.equal((await P(`/bank/lines/${id}/unmatch`, {})).status, 200);
  assert.equal((await P(`/bank/batches/${v.json.batches[0].id}/undo`, {})).status, 200);
  const body = { supplierName: 'USA Inc', supplierTaxId: '', invoiceNo: 'US-77', date: '2026-12-01', moneyFormat: 'auto', kind: 'invoice', lines: [{ description: 'Lisans', net: '3000,00', vatPercent: 0 }], vat: '0', total: '3000,00', expenseAccountCode: '1540', assetYears: 3, vatTreatment: 'none', currency: 'USD', rate: '1,5' };
  assert.equal((await P('/invoices', { ...body, rate: '1.000,5' })).status, 422); assert.equal((await P('/invoices', body)).status, 201);
  assert.equal((await req('GET', '/api/fx?currency=USD&date=2026-12-05', ut)).json.rate.text, '1,50');
  assert.equal((await P('/invoices', { ...body, invoiceNo: 'US-78', rate: '0,66' })).json.error.code, 'RATE_JUMP');
  const a = await req('GET', B + '/assets', ut); assert.equal(a.json.assets[0].cost, 200000); assert.equal(a.json.assets[0].rateBp, 3334); assert.equal(a.json.next.year, 2026);
  assert.equal((await P('/vat-carry', { kind: 'baska', period: '2026-11', amount: '5' })).status >= 400, true);
  assert.equal((await req('GET', '/api/m/news')).status, 401); assert.equal((await req('GET', '/api/m/news', ut)).status, 403); assert.ok(Array.isArray((await req('GET', '/api/m/news', phone)).json.items));
});
