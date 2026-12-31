'use strict';
const { test } = require('node:test'); const assert = require('node:assert/strict'); const fs = require('node:fs'); const path = require('node:path');
const R = require('../src/atk-kural.cjs');
const SRC = path.join(__dirname, '..', 'src'); const read = (n) => fs.readFileSync(path.join(SRC, n), 'utf8');
const J = { companyId: 1, filingId: 2, kind: 'payroll', period: '2026-12', taxId: '810 123 456', company: 'Demo', title: 'Ücret listesi', periodName: 'Aralık 2026', correction: false, lines: [{ label: 'Brüt', value: '1,00' }] };
const zip = Buffer.concat([Buffer.from('PK'), Buffer.alloc(200)]); const { job } = R.cleanJob(J, zip); const URL_OK = 'https://edeklarimi.atk-ks.org/Pagat';
const F = { password: false, files: 1, kinds: ['payroll'], taxId: true, period: [], fileName: '' };

test('atk: adres: yalnız https ve atk-ks.org', () => {
  for (const u of ['https://edeklarimi.atk-ks.org/x', 'https://atk-ks.org/', 'https://www.atk-ks.org/a?b=1']) assert.equal(R.allowed(u), true, u);
  for (const u of ['http://edeklarimi.atk-ks.org/', 'https://atk-ks.org.kotu.com/', 'https://kotuatk-ks.org/', 'https://a@b.com/', 'https://x:y@atk-ks.org/', 'https://atk-ks.org:8443/', 'file:///c/x', 'javascript:1', '', 'http://127.0.0.1:1/']) assert.equal(R.allowed(u), false, u);
  assert.equal(R.decide('https://atk-ks.org.kotu.com/', F, job) !== '', true);
});
test('atk: beş koşul tutunca izin', () => assert.equal(R.decide(URL_OK, F, job), ''));
test('atk: giriş sayfası: parola alanı görünürken dokunmaz', () => assert.match(R.decide(URL_OK, { ...F, password: true }, job), /giriş yapın/));
test('atk: tanınmayan sayfa: alan yok, birden çok, tür belirsiz ya da başka', () => {
  for (const x of [{ files: 0 }, { files: 2 }, { kinds: [] }, { kinds: ['payroll', 'sales'] }, { kinds: ['sales'] }]) assert.notEqual(R.decide(URL_OK, { ...F, ...x }, job), '', JSON.stringify(x));
  assert.notEqual(R.decide(URL_OK, null, job), ''); assert.notEqual(R.decide(URL_OK, {}, job), '');
});
test('atk: yanlış firma: vergi numarası sayfada yoksa dokunmaz', () => assert.match(R.decide(URL_OK, { ...F, taxId: false }, job), /810123456/));
test('atk: iş denetimi: eksik vergi no, bozuk dosya, yanlış dönem ve tür reddedilir', () => {
  for (const [x, b] of [[{ taxId: '' }, zip], [{ taxId: 'AB1' }, zip], [{ period: '2026-13' }, zip], [{ period: '../x' }, zip], [{ kind: 'x' }, zip], [{ filingId: null }, zip], [{}, null], [{}, Buffer.from('MZ' + 'x'.repeat(200))]]) assert.throws(() => R.cleanJob({ ...J, ...x }, b));
  assert.equal(R.cleanJob({ ...J, kind: 'vat' }, null).data, null); assert.equal(R.cleanJob(J, zip).fileName, 'payroll-2026-12.xlsx');
});
test('atk: dönem yazılışları', () => { const p = R.periodForms('2026-03'); for (const x of ['03/2026', '3/2026', '2026-03', 'mars 2026']) assert.ok(p.includes(x), x); assert.ok(!p.includes('3')); });
test('atk: gönderme yok: kodda düğmeye basan, form gönderen, tuş yollayan ya da parola okuyan bölüm bulunmaz', () => {
  const s = ['atk.cjs', 'atk-kural.cjs', 'atk-panel.js', 'atk-panel-preload.cjs', 'preload.cjs'].map(read).join('\n');
  for (const re of [/\.click\s*\(/, /\.submit\s*\(/, /requestSubmit/, /sendInputEvent/, /Input\.(dispatch|insert)/, /insertText/, /new (Mouse|Keyboard|Pointer|Submit)Event/, /dërgo|dergo|deklaro\b/i, /setUserAgent/, /captcha/i]) assert.doesNotMatch(s, re);
  // Sayfaya yalnız "değişti" bildirimi gider: dönem listesi ve kutular
  assert.equal((s.match(/dispatchEvent/g) || []).length, 2); assert.deepEqual([...s.matchAll(/new Event\(([^,)]+)/g)].map((m) => m[1]), ["'change'", 'n']); assert.match(s, /for \(const n of \['input', 'change', 'blur'\]\)/);
  assert.doesNotMatch(R.inspect.toString(), /password[^\n]{0,80}\.value/);
});
test('atk: oturum: çerez diske yazılmaz, kapanınca oturum ve geçici dosya silinir', () => { const s = read('atk.cjs'); assert.doesNotMatch(s.replace(/\/\/.*/g, ''), /persist:/); assert.match(s, /clearStorageData/); assert.match(s, /rmSync\(dir/); assert.doesNotMatch(s, /certificate-error|setCertificateVerifyProc|ignore-certificate/); });

test('atk: tutar biçimi: yazma ve geri okuma cent olarak birebir; belirsiz yazı fark sayılır', () => {
  for (const c of [0, 1, 99, 100, 123456, 100000000, -9520, 41600]) for (const [d, t] of [[',', 'text'], ['.', 'text'], [',', 'number']]) assert.equal(R.fromSite(R.toSite(c, d, t), d, t), c, `${c} ${d} ${t}`);
  assert.equal(R.fromSite('1.234,56', ',', 'text'), 123456); assert.equal(R.fromSite('1,234.56 €', '.', 'text'), 123456); assert.equal(R.fromSite('', ',', 'text'), 0); assert.equal(R.fromSite('1234', ',', 'text'), 123400);
  for (const [v, d] of [['1234.56', ','], ['1234,56', '.'], ['123.456,00', '.'], ['1.23.4', ','], ['abc', ','], ['12,345', ','], ['NaN', '.'], ['1e5', '.']]) assert.equal(R.fromSite(v, d, 'text'), null, v);
});
test('atk: kutu numarası yanındaki yazıda aranır', () => { assert.ok(R.showsBox('Shitjet [9]', 'shitjet [9] vlera')); assert.ok(R.showsBox('Shitjet [10a]', '10a eksporti')); assert.ok(!R.showsBox('Shitjet [9]', 'kutia 19')); assert.ok(!R.showsBox('Shitjet [10]', '[10a] eksporti')); });
const MAP = { page: 'edeklarimi.atk-ks.org/tvsh', dec: ',', fields: { 'Shitjet [9]': { id: 'a', name: '', ro: false, type: 'text', ctx: '[9]' }, 'Shitjet [K1]': { none: true } } };
test('atk: kayıt: bozuk kayıt yok sayılır, sağlam olan korunur', () => {
  for (const x of [null, 1, {}, { v: 2, vat: MAP }, { v: 1, vat: { ...MAP, dec: ';' } }, { v: 1, vat: { ...MAP, fields: { a: { id: 'x' } } } }, { v: 1, vat: { ...MAP, fields: { a: { id: 'p', name: '', ro: false, type: 'password', ctx: '' } } } }]) assert.equal(R.cleanMap(x).vat, null, JSON.stringify(x));
  assert.deepEqual(R.cleanMap(JSON.parse(JSON.stringify({ v: 1, vat: MAP, files: { payroll: { page: 'p', key: 'k' }, vat: {} } }))), { v: 1, vat: MAP, forms: {}, files: { payroll: { page: 'p', key: 'k' } } });
});
test('atk: doldurma ön denetimi: tek koşul eksikse yazılmaz', () => {
  const V = R.cleanJob({ ...J, kind: 'vat', lines: [{ label: 'Shitjet [9]', value: '1,00', cents: 100 }, { label: 'Shitjet [K1]', value: '2,00', cents: 200 }, { label: 'Rezultati 30 - 67', value: '1,00', cents: 100 }] }, null).job; assert.deepEqual(V.lines.map((l) => l.box), [true, true, false]);
  const u = 'https://edeklarimi.atk-ks.org/Tvsh'; const go = (o = {}) => R.preFill(o.u ?? u, { password: false, taxId: true, ...o.f }, o.v ?? V, 'm' in o ? o.m : MAP, ['Shitjet [9]'], o.raw ?? [''], o.p ?? true); assert.equal(go(), '');
  assert.match(go({ m: null }), /öğretilmedi/); assert.match(go({ f: { password: true } }), /giriş/); assert.match(go({ f: { taxId: false } }), /vergi numarası/); assert.match(go({ u: 'https://edeklarimi.atk-ks.org/baska' }), /öğrettiğiniz sayfa değil/); assert.match(go({ u: 'https://kotu.com/tvsh' }), /ATK'nın/); assert.match(go({ raw: [null] }), /Sayfa değişmiş/); assert.match(go({ p: false }), /Dönemi/);
  assert.match(go({ v: { ...V, lines: [...V.lines, { label: 'Blerjet [43]', value: '5,00', cents: 500, box: true }] } }), /Blerjet \[43\]/); assert.equal(R.pageKey('https://edeklarimi.atk-ks.org/Tvsh/123?x=1'), R.pageKey('https://edeklarimi.atk-ks.org/tvsh/987'));
});
test('atk: dosya sayfası hatırlanır, ama başka türün sayfası ve vergi no şartı gevşemez', () => { const known = { page: R.pageKey(URL_OK), key: 'dosya' }; const g = { ...F, kinds: [], key: 'dosya' }; assert.equal(R.decide(URL_OK, g, job, '', known), ''); assert.notEqual(R.decide(URL_OK, { ...g, kinds: ['sales'] }, job, '', known), ''); assert.notEqual(R.decide(URL_OK, { ...g, taxId: false }, job, '', known), ''); assert.notEqual(R.decide(URL_OK, { ...g, key: 'x' }, job, '', known), ''); });

// ---- Prova (docs/GIRIS_VE_PROVA_V7.md §2D) ----
const PR = require('../src/atk-prova.cjs'); const http = require('node:http');
const ask = (o, p, h = {}, method = 'GET') => new Promise((ok, no) => { const q = http.request(o + p, { method, headers: h }, (r) => { let b = ''; r.on('data', (d) => { b += d; }); r.on('end', () => ok({ s: r.statusCode, b, l: r.headers.location })); }); q.on('error', no); q.end(); });
test('prova: izinli tek adres yerel sayfa; o pencerede ATK da kapalı', () => { const o = 'http://127.0.0.1:5000'; assert.equal(R.allowed(`${o}/pagat`, o), true); for (const u of ['https://edeklarimi.atk-ks.org/', 'http://127.0.0.1:5001/', 'http://localhost:5000/']) assert.equal(R.allowed(u, o), false, u); });
test('prova: sayfalar PROVA yazar, anahtarsız açılmaz, kapanınca erişilmez', async () => {
  const f = await PR.start(job); const h = { [f.header]: f.key }; assert.equal((await ask(f.origin, '/')).s, 403); assert.equal((await ask(f.origin, '/', { [f.header]: 'x' })).s, 403);
  for (const p of ['/', '/menu', '/pagat', '/blerjet', '/shitjet', '/tvsh']) { const r = await ask(f.origin, p, h); assert.equal(r.s, 200, p); assert.match(r.b, /PROVA[^]*ATK sitesi değildir/); assert.doesNotMatch(r.b, /atk-ks\.org/); if (p !== '/') assert.match(r.b, /810123456/); }
  assert.equal((await ask(f.origin, '/kycu', h, 'POST')).l, '/menu'); const done = await ask(f.origin, '/dergo', h, 'POST'); assert.match(done.b, /përfundoi me sukses/); assert.doesNotMatch(done.b, /UNIREF[^<]{0,40}\d{4}/i); assert.equal((await ask(f.origin, '/yok', h)).s, 404);
  f.close(); await assert.rejects(ask(f.origin, '/', h));
});
test('prova: firma bilgisi sayfada kaçışlı yazılır; ocak ayında önceki yıl', () => { const p = PR.pages({ ...job, taxId: '<b>1', period: '2027-01' }); assert.doesNotMatch(p['/menu'], /<b>1/); assert.match(p['/pagat'], /12\/2026[^]*01\/2027/); });
test('prova: öğretilenler ayrı dosyada, numara kaydı ve tarayıcı kapalı, gerçek siteye geçiş yolu yok', () => { const s = read('atk.cjs'); assert.match(s, /atk-prova-alanlar\.json/); assert.match(s, /'atk:kaydet': async \(\) => \{ if \(fake\) return;/); assert.match(s, /'atk:tarayici': \(\) => fake \|\|/); assert.match(s, /cancel: !d\.url\.startsWith/); assert.match(s, /Gerçek siteye geçilmedi/); assert.doesNotMatch(read('atk-prova.cjs'), /writeFile|appendFile|console\./); });

// ---- Diğer beyanlar (docs/DIGER_BEYANLAR.md) ----
const Q = { ...J, kind: 'quarter', form: 'QS', period: '2026-Q4', periodName: '4. çeyrek 2026', title: 'Üç aylık vergi', lines: [{ label: 'İşletme vergisi', value: '90,00', cents: 9000, box: true }, { label: 'Not', value: 'x' }] };
test('atk: form haritası: her form ayrı öğretilir; çeyreğin yeri yıllıkta ve KDV\'de kullanılmaz', () => {
  const q = R.cleanJob(Q, null).job; assert.deepEqual(q.lines.map((l) => l.box), [true, false]); assert.match(q.page, /QS/); const m = R.cleanMap(null); const v = { page: 'edeklarimi.atk-ks.org/qs', dec: ',', fields: { 'İşletme vergisi': { id: 'a', name: '', ro: false, type: 'text', ctx: 'x' } } }; R.putMap(m, q, v); assert.deepEqual(R.mapFor(R.cleanMap(JSON.parse(JSON.stringify(m))), q), v); assert.equal(m.vat, null);
  const y = R.cleanJob({ ...Q, kind: 'annual', form: 'CD', period: '2026' }, null).job; assert.equal(R.mapFor(m, y), null); assert.equal(R.mapFor(m, R.cleanJob({ ...J, kind: 'vat' }, null).job), null);
  assert.match(R.preFill('https://edeklarimi.atk-ks.org/cd', { password: false, taxId: true }, q, v, ['İşletme vergisi'], ['0'], true), /Deklarata tremujore \(QS\)/); assert.equal(R.preFill('https://edeklarimi.atk-ks.org/qs', { password: false, taxId: true }, q, v, ['İşletme vergisi'], ['0'], true), ''); assert.equal(R.showsBox('İşletme vergisi', 'tatimi'), true);
});
test('atk: diğer beyanlar: yanlış dönem, form ve dosyasız stopaj reddedilir; dönem aylıkla karışmaz', () => {
  for (const x of [{ period: '2026-12' }, { period: '2026-Q5' }, { form: '' }, { form: 'XX' }, { kind: 'annual', form: 'CD', period: '2026-Q1' }]) assert.throws(() => R.cleanJob({ ...Q, ...x }, null), JSON.stringify(x)); assert.throws(() => R.cleanJob({ ...J, kind: 'wht' }, null)); const w = R.cleanJob({ ...J, kind: 'wht' }, zip); assert.equal(w.fileName, 'wht-2026-12.xlsx'); assert.equal(R.decide(URL_OK, { ...F, kinds: ['wht'] }, w.job), ''); assert.notEqual(R.decide(URL_OK, F, w.job), '');
  assert.ok(R.periodForms('2026-Q1').includes('tm1 2026')); assert.ok(!R.periodForms('2026-Q1').includes('1/2026')); assert.deepEqual(R.periodForms('2026'), ['2026']);
});
test('prova: diğer beyan sayfaları: çeyrek ve yıl listesi, yalnız kendi formunun kutuları', () => {
  const P = PR.pages(R.cleanJob(Q, null).job); assert.match(P['/tremujori'], /TM3 2026[^]*TM4 2026[^]*kutia0/); assert.doesNotMatch(P['/vjetore'], /kutia0/); assert.match(PR.pages(R.cleanJob({ ...Q, kind: 'annual', form: 'CD', period: '2026' }, null).job)['/vjetore'], /<option>2025<[^]*<option>2026<[^]*kutia0/); assert.match(PR.pages(R.cleanJob({ ...Q, period: '2027-Q1' }, null).job)['/tremujori'], /TM4 2026[^]*TM1 2027/); assert.match(PR.pages(R.cleanJob({ ...J, kind: 'wht' }, zip).job)['/burimi'], /Tatimi në burim[^]*type="file"/); for (const h of Object.values(P)) assert.doesNotMatch(h, /NaN|undefined/);
});
