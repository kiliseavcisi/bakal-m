// docs/ABONELIK_YONETIMI_V10.md §3 hata kataloğunun denemeleri. Anahtar her çalıştırmada yeniden üretilir.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, renameSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { Hata, Kasa } from '../src/kasa.mjs';
import { CAGRI, TRIAL_DAYS, Yonetim, parseMoney } from '../src/is.mjs';
import { LABELS, dateText, licenceMessage, reminderMessage } from '../src/ileti.mjs';
import { newOfficeNo, publicKey, readLicence } from '../src/uretilen/abonelik.mjs';
import { FILES, make, target } from '../scripts/kopyala.mjs';

const root = fileURLToPath(new URL('../..', import.meta.url)); const PW = 'uzun-bir-parola-1';
const kod = (c) => (e) => { assert.ok(e instanceof Hata, String(e?.stack)); assert.equal(e.code, c, e.message); return true; };
function kur(day = '2027-01-10') { const dir = mkdtempSync(join(tmpdir(), 'yon-')); const clock = { day }; const now = () => new Date(`${clock.day}T10:00:00Z`); const ac = () => new Yonetim(new Kasa(join(dir, 'veri'), { n: 16 }), { now }); const y = ac(); const { recovery } = y.kur({ password: PW, again: PW }); return { dir, clock, ac, y, recovery, file: join(dir, 'veri', 'kasa.dfty') }; }
const buro = (y, f = {}) => y.buroEkle({ name: 'Zyra A', no: newOfficeNo(), lang: 'tr', ...f }).id;
const ODE = { paid: true, amount: '600', paidOn: '2027-01-10', method: 'havale' };

test('kurulum: kısa ya da farklı parola, var olan dosya; yarım kurulum yok', () => {
  const dir = mkdtempSync(join(tmpdir(), 'yon-')); const y = new Yonetim(new Kasa(dir, { n: 16 }));
  assert.throws(() => y.kur({ password: 'kisa', again: 'kisa' }), kod('PAROLA')); assert.throws(() => y.kur({ password: PW, again: PW + 'x' }), kod('PAROLA')); assert.equal(y.durum().exists, false);
  y.kur({ password: PW, again: PW }); const once = readFileSync(join(dir, 'kasa.dfty')); assert.throws(() => new Yonetim(new Kasa(dir, { n: 16 })).kur({ password: PW, again: PW }), kod('VAR')); assert.deepEqual(readFileSync(join(dir, 'kasa.dfty')), once);
});
test('parola: yanlışta açılmaz, kilitliyken hiçbir işlem olmaz, değişince eskisi açmaz', () => {
  const { y, ac } = kur(); const id = buro(y); y.kilitle(); for (const f of ['liste', 'ayarlar', 'yedekle']) assert.throws(() => y[f]({}), kod('KILITLI')); assert.throws(() => y.kodUret({ id, kind: 'yil' }), kod('KILITLI'));
  assert.throws(() => y.ac({ password: 'baska-bir-parola' }), kod('YANLIS')); assert.equal(y.durum().open, false); y.ac({ password: PW }); assert.equal(y.liste().offices.length, 1);
  assert.throws(() => y.parolaDegis({ old: 'x', password: 'yeni-uzun-parola', again: 'yeni-uzun-parola' }), kod('YANLIS')); y.parolaDegis({ old: PW, password: 'yeni-uzun-parola', again: 'yeni-uzun-parola' }); const z = ac(); assert.throws(() => z.ac({ password: PW }), kod('YANLIS')); z.ac({ password: 'yeni-uzun-parola' }); assert.equal(z.liste().offices.length, 1);
});
test('kurtarma: son grup doğrulanır; kod parolayı yeniler, küçük harf ve boşluk kabul; yeni kod eskisini geçersiz kılar', () => {
  const { y, ac, recovery } = kur(); assert.equal(y.liste().warn.recovery, true); assert.throws(() => y.kurtarmaSaklandi({ group: '----' }), kod('GRUP')); y.kurtarmaSaklandi({ group: recovery.slice(-4).toLowerCase() }); assert.equal(y.liste().warn.recovery, false); y.kilitle();
  const z = ac(); assert.throws(() => z.kurtar({ code: 'AAAA', password: PW, again: PW }), kod('YANLIS')); z.kurtar({ code: ` ${recovery.toLowerCase().replace(/-/g, ' ')} `, password: 'parola-yenilendi', again: 'parola-yenilendi' }); z.kilitle(); z.ac({ password: 'parola-yenilendi' });
  const yeni = z.yeniKurtarma({ password: 'parola-yenilendi' }).recovery; assert.equal(z.liste().warn.recovery, true); const q = ac(); assert.throws(() => q.kurtar({ code: recovery, password: PW, again: PW }), kod('YANLIS')); q.kurtar({ code: yeni, password: PW, again: PW }); assert.equal(q.durum().open, true);
});
test('büro: numara sağlaması, düzeltme, benzersizlik, zorunlu ad, ileri deneme günü', () => {
  const { y } = kur(); const n = newOfficeNo(); const id = buro(y, { no: n.toLowerCase().replace(/-/g, ' ') }); assert.equal(y.buro({ id }).no, n);
  assert.throws(() => buro(y, { no: n }), kod('NUMARA')); const bozuk = n.slice(0, -1) + (n.endsWith('A') ? 'B' : 'A'); assert.throws(() => buro(y, { no: bozuk }), kod('NUMARA')); assert.throws(() => buro(y, { name: '  ' }), kod('EKSIK')); assert.throws(() => buro(y, { trialStart: '2027-01-11' }), kod('TARIH')); assert.throws(() => buro(y, { trialStart: '2027-02-30' }), kod('TARIH'));
  const b = buro(y, { no: '' }); assert.equal(y.buro({ id: b }).state, 'numara_yok'); assert.throws(() => y.oner({ id: b, kind: 'yil' }), kod('NUMARA')); y.arsiv({ id: b, on: true }); assert.equal(y.liste().offices.find((o) => o.id === b).archived, true);
  y.kodUret({ id, kind: 'yil', years: 1 }); assert.throws(() => y.buroDuzelt({ id, name: 'A', no: newOfficeNo() }), kod('NUMARA')); y.buroDuzelt({ id, name: 'Yeni ad', no: n }); assert.equal(y.buro({ id }).periods.length, 1);
});
test('dönem önerisi: deneme ve abonelik ertesi günü, bitmişse bugün, 29 Şubat, ek deneme, sınırlar', () => {
  const { y, clock } = kur(); const id = buro(y, { trialStart: '2027-01-08' }); let p = y.oner({ id, kind: 'yil' }); assert.deepEqual([p.from, p.until, p.lostDays, p.gapDays], ['2027-01-15', '2028-01-14', 0, 0]);
  p = y.oner({ id, kind: 'yil', from: '2027-01-10' }); assert.equal(p.lostDays, 5); p = y.oner({ id, kind: 'yil', from: '2027-01-20' }); assert.equal(p.gapDays, 5);
  y.kodUret({ id, kind: 'yil', years: 1 }); assert.equal(y.oner({ id, kind: 'yil' }).from, '2028-01-15'); assert.equal(y.buro({ id }).state, 'aktif'); clock.day = '2028-02-29'; p = y.oner({ id, kind: 'yil' }); assert.deepEqual([p.from, p.until], ['2028-02-29', '2029-02-28']);
  p = y.oner({ id, kind: 'deneme', days: 7 }); assert.equal(p.until, '2028-03-06'); for (const x of [{ kind: 'yil', years: 4 }, { kind: 'deneme', days: 0 }, { kind: 'deneme', days: 61 }, { kind: 'deneme', days: 1.5 }, { kind: 'x' }]) assert.throws(() => y.oner({ id, ...x }), kod('SURE')); for (const from of ['2027-02-30', '2027-12-01', '2029-01-01']) assert.throws(() => y.oner({ id, kind: 'yil', from }), kod('TARIH'));
});
test('durumlar: deneme, bitiyor, bitti, başlayacak; liste sayıları', () => {
  const { y, clock } = kur(); const id = buro(y, { trialStart: '2027-01-10' }); const s = () => { const o = y.buro({ id }); return [o.state, o.left]; };
  assert.deepEqual(s(), ['deneme', 6]); clock.day = '2027-01-16'; assert.deepEqual(s(), ['deneme', 0]); clock.day = '2027-01-17'; assert.deepEqual(s(), ['deneme_bitti', -1]);
  y.kodUret({ id, kind: 'deneme', days: 3 }); assert.deepEqual(s(), ['deneme', 2]); clock.day = '2027-01-20'; y.kodUret({ id, kind: 'yil', years: 1, from: '2027-01-25' }); assert.deepEqual(s(), ['baslayacak', 5]); clock.day = '2027-01-25'; assert.deepEqual(s(), ['aktif', 364]); clock.day = '2027-12-25'; assert.deepEqual(s(), ['bitiyor', 30]); clock.day = '2028-01-24'; assert.deepEqual(s(), ['bitiyor', 0]); clock.day = '2028-01-25'; assert.deepEqual(s(), ['bitti', -1]);
});
test('çift basma: aynı dönem ikinci kez verilmez', () => { const { y } = kur(); const id = buro(y); const f = { id, kind: 'yil', years: 1, from: '2027-01-10', ...ODE }; y.kodUret(f); assert.throws(() => y.kodUret(f), kod('CAKISMA')); assert.equal(y.buro({ id }).periods.length, 1); });
test('saat: geri ya da 90 günden çok ileri tarihte onaysız kod yok', () => {
  const { y, clock } = kur(); const id = buro(y); y.kodUret({ id, kind: 'deneme', days: 1 }); const b = buro(y); clock.day = '2027-01-09'; assert.match(y.oner({ id: b, kind: 'yil' }).clock, /geride/); assert.throws(() => y.kodUret({ id: b, kind: 'yil' }), kod('SAAT')); assert.throws(() => y.numaraDegisti({ id, no: newOfficeNo() }), kod('SAAT')); assert.equal(y.buro({ id: b }).periods.length, 0);
  clock.day = '2027-04-11'; assert.throws(() => y.kodUret({ id: b, kind: 'yil' }), kod('SAAT')); y.kodUret({ id: b, kind: 'yil', clockOk: true }); assert.equal(y.oner({ id: b, kind: 'yil' }).clock, null);
});
test('tutar', () => { for (const [s, v] of [['600', 60000], ['600,5', 60050], ['1.200,50', 120050], ['1200.50', 120050], ['1.200', 120000], ['600 €', 60000], ['0,01', 1]]) assert.equal(parseMoney(s), v, s); for (const s of ['', 'abc', '-5', '1,234.50', '6.00,0', '12.3456', '99999999', '1e3', '600,123']) assert.equal(parseMoney(s), null, s); });
test('ödeme: sonra yazılır, düzeltilir, iade tahsilattan düşer; geçersizi kod da üretmez', () => {
  const { y } = kur(); const id = buro(y); for (const [x, c] of [[{ amount: '0' }, 'TUTAR'], [{ paidOn: '2027-01-11' }, 'TARIH'], [{ paidOn: '' }, 'TARIH'], [{ method: 'x' }, 'YOL']]) assert.throws(() => y.kodUret({ id, kind: 'yil', ...ODE, ...x }), kod(c)); assert.equal(y.buro({ id }).periods.length, 0);
  const { periodId } = y.kodUret({ id, kind: 'yil' }); assert.equal(y.liste().offices[0].owes, 1); y.odeme({ id, periodId, ...ODE }); y.odeme({ id, periodId, ...ODE, amount: '550,00' }); assert.deepEqual([y.liste().offices[0].owes, y.liste().yearPaid], [0, 55000]); y.iade({ id, periodId }); assert.deepEqual([y.liste().offices[0].owes, y.liste().yearPaid], [0, 0]); assert.equal(y.buro({ id }).state, 'aktif');
  const d = y.kodUret({ id, kind: 'deneme', days: 5 }).periodId; assert.throws(() => y.odeme({ id, periodId: d, ...ODE }), kod('YOK'));
});
test('numara değişti: kalan dönemlere yeni kod, ücret yazılmaz, eskisi durur', () => {
  const { y, clock } = kur(); const id = buro(y); y.kodUret({ id, kind: 'yil', ...ODE }); y.kodUret({ id, kind: 'yil', years: 3 }); clock.day = '2027-03-01'; const n = newOfficeNo(); assert.equal(y.numaraDegisti({ id, no: n }).count, 2); const o = y.buro({ id }); assert.deepEqual([o.no, o.state, o.until, o.owes, o.periods.length], [n, 'aktif', '2031-01-09', undefined, 4]);
  const keys = [publicKey(y.ayarlar().publicKey)]; assert.deepEqual(o.periods.slice(2).map((p) => { const l = readLicence(keys, p.code); return [l.office, l.from, l.until, p.cents]; }), [[n, '2027-03-01', '2028-01-09', null], [n, '2028-01-10', '2031-01-09', null]]); assert.equal(y.liste().yearPaid, 60000); assert.equal(y.liste().offices[0].owes, 1); assert.throws(() => y.numaraDegisti({ id, no: n }), kod('NUMARA'));
});
test('kayıt yazılamazsa: kod verilmez, bellek ve dosya eski hâlinde', () => {
  const { y, file } = kur(); const id = buro(y); const once = readFileSync(file); const s = y.kasa.save; y.kasa.save = () => { throw new Hata('YAZILAMADI', 'disk dolu'); }; assert.throws(() => y.kodUret({ id, kind: 'yil' }), kod('YAZILAMADI')); y.kasa.save = s; assert.equal(y.buro({ id }).periods.length, 0); assert.deepEqual(readFileSync(file), once);
  mkdirSync(file + '.yeni'); assert.throws(() => y.kodUret({ id, kind: 'yil' }), kod('YAZILAMADI')); assert.equal(y.buro({ id }).periods.length, 0); assert.deepEqual(readFileSync(file), once); y.kodUret({ id, kind: 'yil' }); assert.equal(y.buro({ id }).periods.length, 1);
});
test('başka yerde değişmiş: üzerine yazılmaz', () => { const { y, ac } = kur(); const z = ac(); z.ac({ password: PW }); buro(z); assert.throws(() => buro(y), kod('DEGISMIS')); y.kilitle(); y.ac({ password: PW }); assert.equal(y.liste().offices.length, 1); });
test('bozuk dosya, yarım yazma: açılmaz, dokunulmaz, kurulum açılmaz; son 30 kopya', () => {
  const { y, ac, file, dir } = kur(); for (let i = 0; i < 35; i++) y.ucret({ amount: String(i + 1) }); assert.ok(readdirSync(join(dir, 'veri', 'kopyalar')).length <= 30); y.kilitle(); const iyi = readFileSync(file); const z = ac();
  for (const x of [iyi.subarray(0, iyi.length / 2), Buffer.from('{}'), Buffer.alloc(0), (() => { const j = JSON.parse(iyi); j.body.ct = j.body.ct.replace(/^..../, 'AAAA'); return Buffer.from(JSON.stringify(j)); })()]) { writeFileSync(file, x); assert.throws(() => z.ac({ password: PW }), kod('BOZUK')); assert.throws(() => z.kur({ password: PW, again: PW }), kod('VAR')); assert.deepEqual(readFileSync(file), x); }
  writeFileSync(file + '.yeni', 'yarım'); writeFileSync(file, iyi); z.ac({ password: PW }); assert.equal(z.ayarlar().priceCents, 3500);
});
test('yedek klasörü: kendi klasörü ve git deposu olmaz; yoksa kayıt geçerli, uyarı çıkar', () => {
  const { y, dir } = kur(); assert.equal(y.liste().warn.backupDir, true); assert.throws(() => y.yedekKlasoru({ dir: join(dir, 'veri') }), kod('YEDEK')); assert.throws(() => y.yedekKlasoru({ dir: join(root, 'docs') }), kod('YEDEK')); assert.throws(() => y.yedekKlasoru({ dir: join(dir, 'yok') }), kod('YEDEK'));
  const usb = join(dir, 'usb'); mkdirSync(usb); y.yedekKlasoru({ dir: usb }); buro(y); assert.equal(y.liste().warn.backup, null); assert.deepEqual(readFileSync(join(usb, 'defteri-yonetim-2027-01-10.dfty')), readFileSync(join(dir, 'veri', 'kasa.dfty'))); renameSync(usb, usb + '2'); buro(y, { name: 'B' }); assert.match(y.liste().warn.backup, /bulunamadı/); assert.equal(y.liste().offices.length, 2); assert.throws(() => y.yedekle(), kod('YEDEK')); renameSync(usb + '2', usb); y.yedekle(); assert.equal(y.liste().warn.backup, null);
});
test('yedekten açma: başka bilgisayarda aynı anahtar; yanlış parola var olana dokunmaz', () => {
  const { y, dir, recovery } = kur(); const usb = join(dir, 'usb'); mkdirSync(usb); y.yedekKlasoru({ dir: usb }); const id = buro(y); y.kodUret({ id, kind: 'yil' }); const path = join(usb, readdirSync(usb)[0]); const pub = y.ayarlar().publicKey;
  const z = new Yonetim(new Kasa(join(dir, 'baska'), { n: 16 })); assert.throws(() => z.yedektenAc({ path, secret: 'yanlis' }), kod('YANLIS')); assert.equal(z.durum().exists, false); z.yedektenAc({ path, secret: PW }); assert.equal(z.ayarlar().publicKey, pub); assert.equal(z.buro({ id }).periods.length, 1); buro(z, { name: 'C' });
  const once = readFileSync(join(dir, 'baska', 'kasa.dfty')); assert.throws(() => z.yedektenAc({ path, secret: 'yanlis' }), kod('YANLIS')); assert.deepEqual(readFileSync(join(dir, 'baska', 'kasa.dfty')), once); z.yedektenAc({ path, secret: recovery, how: 'rc' }); assert.equal(z.liste().offices.length, 1); assert.ok(readdirSync(join(dir, 'baska', 'kopyalar')).some((f) => readFileSync(join(dir, 'baska', 'kopyalar', f)).equals(once)));
});
test('gizli anahtar sızmaz; dosyada açık metin yok', () => {
  const { y, file, recovery } = kur(); const id = buro(y, { name: 'GörünürAd' }); const { periodId } = y.kodUret({ id, kind: 'yil', ...ODE }); const priv = y.data.key.priv; const seed = Buffer.from(priv, 'base64').subarray(-32); const izler = [priv, seed.toString('hex'), seed.toString('base64').slice(0, 40), seed.toString('base64url').slice(0, 40)];
  const cikti = [y.durum(), y.liste(), y.buro({ id }), y.ayarlar(), y.oner({ id, kind: 'yil' }), y.ileti({ id }), y.ileti({ id, periodId }), y.csv()].map((x) => JSON.stringify(x)).join(''); for (const i of izler) assert.ok(!cikti.includes(i)); assert.doesNotMatch(cikti, /"priv/);
  const ham = readFileSync(file, 'utf8'); for (const i of [...izler, 'GörünürAd', 'DFT1.', PW, recovery, recovery.replace(/-/g, '')]) assert.ok(!ham.includes(i), i); for (const f of CAGRI) assert.equal(typeof y[f], 'function', f); for (const f of ['csv', 'yedekKlasoru', 'yedektenAc']) assert.ok(!CAGRI.includes(f));
});
test('dışa aktarma: formül çalışmaz, kod ve anahtar yok', () => { const { y } = kur(); const id = buro(y, { name: '=HYPERLINK("x";"y")' }); y.kodUret({ id, kind: 'yil', ...ODE }); const c = y.csv(); assert.match(c, /"'=HYPERLINK\(""x"";""y""\)"/); assert.match(c, /;600,00;2027-01-10;havale;/); assert.doesNotMatch(c, /DFT1\./); });
test('iletiler: üç dilde, sayfa ve düğme adları büro programındakiyle aynı', async () => {
  const oku = (f) => readFileSync(join(root, 'app', 'public', f), 'utf8'); const kaynak = oku('ayarlar.js') + oku('abonelik.js') + oku('ozet.js'); for (const l of LABELS.tr) assert.ok(kaynak.includes(l), l); for (const [d, f] of [['sq', 'dil-sq.js'], ['en', 'dil-en.js']]) { const s = oku(f); LABELS.tr.forEach((t, i) => assert.ok(s.includes(`${JSON.stringify(t)}: ${JSON.stringify(LABELS[d][i])}`), `${d}: ${LABELS[d][i]}`)); }
  assert.equal(dateText('sq', '2027-01-09'), '9 janar 2027'); for (const l of ['tr', 'sq', 'en']) { const m = licenceMessage(l, { from: '2027-01-10', until: '2028-01-09', code: 'DFT1.x' }); assert.match(m, /2028/); assert.match(m, /DFT1\.x/); for (const left of [5, -3]) for (const state of ['bitiyor', 'deneme']) { const r = reminderMessage(l, { state, left, until: '2028-01-09', no: 'N', priceCents: 60000 }); assert.match(r, /600 €/); assert.doesNotMatch(r, /undefined|null/); } }
});
test('kopya güncel: kod biçimi ve deneme süresi büro programıyla aynı', () => { for (const n of FILES) assert.equal(readFileSync(target(n), 'utf8'), make(n), `${n}: node yonetim/scripts/kopyala.mjs çalıştırın`); assert.match(readFileSync(join(root, 'app/src/core/abonelik-ayar.ts'), 'utf8'), new RegExp(`TRIAL_DAYS = ${TRIAL_DAYS};`)); });
test('uçtan uca: üretilen kod gerçek büro programında çalışır, başka büroda çalışmaz', async () => {
  const { openDb } = await import('../../app/src/db/db.ts'); const { Subscription } = await import('../../app/src/services/abonelik.ts'); const { createUser } = await import('../../app/src/services/auth.ts'); const { y, clock, dir } = kur(); const keys = [y.ayarlar().publicKey]; const now = () => new Date(`${clock.day}T10:00:00Z`);
  const ofis = (n) => { const db = openDb(join(dir, n)); const u = createUser(db, 'a@test.example', 'A', 'parola-123456'); return { s: new Subscription(db, { keys, now }), u: typeof u === 'number' ? u : u.id ?? 1 }; }; const a = ofis('a.db'); const b = ofis('b.db'); const st = a.s.status(); assert.equal(st.state, 'trial');
  const id = buro(y, { no: st.officeNo, trialStart: '2027-01-10' }); assert.equal(y.buro({ id }).until, st.until); const { periodId } = y.kodUret({ id, kind: 'yil', ...ODE }); const { code, text } = y.ileti({ id, periodId }); assert.ok(text.includes(code)); assert.throws(() => b.s.install(b.u, code), /başka bir müşteri numarası/); const r = a.s.install(a.u, code); assert.equal(r.until, y.buro({ id }).until); clock.day = r.until; assert.equal(a.s.status().state, 'active');
});
test('ağ yok ve müşteri paketi: yönetim kodu ve kod üreten betik müşteriye gitmez', () => {
  for (const f of ['src/kasa.mjs', 'src/is.mjs', 'src/ileti.mjs', 'src/main.cjs', 'ekran/ekran.js', 'ekran/index.html']) assert.doesNotMatch(readFileSync(join(root, 'yonetim', f), 'utf8'), /https?:\/\/|node:https?|node:net|node:dns|WebSocket|XMLHttpRequest/, f);
  assert.ok(!existsSync(join(root, 'app/scripts/abonelik-uret.mjs'))); assert.ok(!existsSync(join(root, 'app/scripts/abonelik-anahtar.mjs'))); assert.match(readFileSync(join(root, 'desktop/scripts/paketle.mjs'), 'utf8'), /yonetim\|kasa\\\.mjs/); assert.match(readFileSync(join(root, '.gitignore'), 'utf8'), /^\*\.dfty$/m);
});
