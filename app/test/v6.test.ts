// Panel dili (docs/PANEL_DILI_V6.md). Çevrilmeyecek metinler aşağıda gerekçesiyle tek tek yazılıdır.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { registerHooks } from 'node:module';
import { readFileSync, readdirSync } from 'node:fs';
import { DEMO_PLAN } from '../src/core/ledger.ts';
import { RULE_LABEL } from '../src/services/reports.ts';
registerHooks({ resolve: (s, c, next) => (/^\/[a-z0-9-]+\.js$/.test(s) && c.parentURL?.includes('/public/') ? next(new URL(`../public${s}`, import.meta.url).href, c) : next(s, c)) });
const load = async (p: string): Promise<Record<string, never>> => (await import(p)) as Record<string, never>;
type Tr = (s: string) => string;
const dil = (await load('../public/dil.js')) as unknown as { translator: (d: Record<string, string>) => Tr; firstLang: (...a: unknown[]) => string; csvText: Tr; setLang: (l: string) => void; t: Tr; lang: () => string };
const { SQ, EN } = (await load('../public/i18n.js')) as unknown as { SQ: Record<string, string>; EN: Record<string, string> };
const { PANEL_EN } = (await load('../public/dil-en.js')) as unknown as { PANEL_EN: Record<string, string> };
const { PANEL } = (await load('../public/dil-sq.js')) as unknown as { PANEL: Record<string, string> };
const { SOURCES, extract } = (await load('../scripts/metin-cikar.mjs')) as unknown as { SOURCES: Record<string, string[]>; extract: (p: string) => string[] };
const ALL = { ...SQ, ...PANEL }; const sq = dil.translator(ALL); const ALL_EN = { ...EN, ...PANEL_EN }; const en = dil.translator(ALL_EN);

/** Ekrana çıkmayanlar: günlük, komut satırı, tohum verisi, arşiv paketi (zaten iki dilli), sayfaya gönderilen betik, OCR alfabesi, API sözleşmesi iletileri, iki dilli bordro kâğıdı. */
const FILES_OUT = /\/(seed|zip|ocr\/goruntu)\.ts$|\/atk-prova\.cjs$|\/fatura-kagit\.js$/; // prova sayfası ve basılan fatura iki dili birden yazar
const OUT: RegExp[] = [/^[A-Z][A-Z_]+$|^KS-BORDRO/, / \/ [A-ZÇËa-zë ]/, /^\{0\} \{1\}, \{2\} geldi$/, /^(use strict|num mut|sr mut)$/, /bekleniyor$|^Geçersiz JSON$|contentBase64|^period=|TRUST_PROXY/, /^\[/, /^\(\(\) => |^const norm/, /^!"#|^karakter listesi/, /^Demo(:| Muhasebeci)|^muhasebeci@|^Defteri$|^Europe\//, / \/ (Bordro|İşveren|Çalışan)$/, /ortam değişkeni|^(Fiş no|Satıcı no|Alıcı NUI|İndirilen KDV|şüpheli$)|^Türkçe$|^ve$|\/ (Furnitori|e dyshimtë)$|^TAMAM|^BELGE YOK|^BOZUK|^EKSİK|^Bu paket EKSİK|^Fatura #\{0\} \(\{1\} \{2\}\)|^(Fatura#|Belge#)/, /oran harften/, /^(Kategori e veçantë|Zbritja e veçantë 10%|Brüt, kesilen vergi|gelir eksi olamaz|Numri fiskal\/personal)$/, /default-src|Bearer|\.exe$|^https?:|^\//];
// Aşağıdaki sözcük süzgeci dil başına kurulur: yalnız Türkçe tarafta geçen sözcük çeviride kalmışsa eksiktir.
const words = (s: string): string[] => s.toLocaleLowerCase('tr').match(/\p{L}{3,}/gu) ?? []; const onlyTr = (d: Record<string, string>): Set<string> => { const said = new Set(Object.values(d).flatMap(words)); return new Set(Object.keys(d).flatMap(words).filter((w) => !said.has(w))); }; const ONLY = onlyTr(ALL), ONLY_EN = onlyTr(ALL_EN);
/** Türkçe harf ya da yalnız Türkçe tarafta geçen sözcük ("tutar", "kasa"). Küçük harfli tek sözcük kod adıdır (yol, sınıf). */
const inCsv = (s: string, l: string): boolean => { dil.setLang(l); const v = dil.csvText(s) !== s; dil.setLang('tr'); return v; };
const turkish = (s: string, O = ONLY): boolean => /[ğışİĞŞöÖüÜ]|\b(ve|bir|için|yok|bu)\b/.test(s.replace(/"[^"]*"/g, '')) || (/[A-ZÇ ']/.test(s) && !/[=/{]\w*[=.]|[a-z][A-Z]|filename|\.csv|\.zip/.test(s) && words(s).some((w) => O.has(w)));

for (const [L, D, F, O] of [['sq', ALL, sq, ONLY], ['en', ALL_EN, en, ONLY_EN]] as const) test(`dil: eksik çeviri yok (${L}): panel, sunucu ve masaüstünde görünen her Türkçe metnin karşılığı var`, () => {
  const miss: string[] = [];
  for (const fs of Object.values(SOURCES)) for (const f of fs) { if (FILES_OUT.test(f)) continue; for (const raw of extract(f)) { const s = raw.replace(/^>/, ''); if (!turkish(s, O) || OUT.some((r) => r.test(s)) || inCsv(s, L)) continue; const a = s.replace(/\{(\d)\}/g, '$1'), b = F(a); if ((b === a && D[s] !== s) || words(b.replace(/"[^"]*"|\S*[/.]\S*/g, '')).some((w) => O.has(w)) || /[ğışĞİŞ]/.test(b.replace(/Ünvan\/[^.]*\.|BURO_DISI\S*|\(ë, ç, ş\)/g, ''))) miss.push(`${f}: ${s}`); } }
  for (const a of DEMO_PLAN) if (!Object.hasOwn(D, a.name)) miss.push(`hesap: ${a.name}`);
  assert.deepEqual(miss, []);
});
test('dil: yer tutucular iki dilde aynı, boş karşılık ve Türkçe harf kalmamış', () => {
  const ph = (s: string): string => (s.match(/\{\d\}/g) ?? []).sort().join();
  for (const [k, v] of [...Object.entries(PANEL), ...Object.entries(ALL_EN)]) { assert.equal(ph(v), ph(k), k); assert.ok(v.trim(), k); assert.doesNotMatch(v.replace(/Ünvan\/[^.]*\.|data-yedek|\(ë, ç, ş\)/g, ''), /[ğışİĞŞ]/, k); }
});
test('dil: rakam ve ad aynen geçer; birleşik iletiler çevrilir', () => {
  assert.equal(sq('Pagat e paprekura 12'), 'Pagat e paprekura 12');
  assert.equal(sq('Vergi no 810123457, son gün 20 janar 2027, 21 gün kaldı'), 'Nr. fiskal 810123457, afati 20 janar 2027, edhe 21 ditë'); assert.equal(sq('son gün 20 janar, 3 gün geçti'), 'afati 20 janar, kanë kaluar 3 ditë');
  assert.equal(sq('Satış kaydedildi. Fiş no 2026/14.'), 'Shitja u ruajt. Regjistrimi nr. 2026/14.');
  assert.equal(sq('Borç 1.234,56, alacak 1.234,56, fark 0,00. Hatalı satır: 0.'), 'Debi 1.234,56, kredi 1.234,56, diferenca 0,00. Rreshta me gabim: 0.');
  assert.equal(sq('Önce şunları düzeltin: Ay henüz bitmedi; sonradan girilecek kayıtlar dosyada olmaz'), 'Korrigjoni së pari këto: Muaji nuk ka mbaruar; regjistrimet e mëvonshme nuk do të jenë në skedar');
  assert.equal(sq('Satır 4: tutar okunamadı'), 'Rreshti 4: shuma nuk u lexua');
  assert.equal(sq('1010 Kasa'), '1010 Arka'); assert.equal(sq('Brüt ücret 2.150,00 €'), 'Paga bruto 2.150,00 €'); assert.equal(sq('2026/12 Ödeme - Dritan Sh.p.k. (TR-1212)'), '2026/12 Pagesa - Dritan Sh.p.k. (TR-1212)'); assert.equal(sq('3 satır, Brüt ücret 2.150,00 €'), '3 rreshta, Paga bruto 2.150,00 €'); assert.equal(sq('1520 Taşıt, bilgisayar, mobilya, alet'), '1520 Automjete, kompjuterë, mobilie, vegla'); assert.equal(sq('Ücret vergisi ve emeklilik 2026-11'), 'Tatimi në paga dhe kontributet 2026-11');
  assert.equal(sq('‹ Belgeler'), '‹ Dokumentet');
  assert.equal(sq('Pëllumbi Sh.p.k., son gün 20 janar 2027, 21 gün kaldı.'), 'Pëllumbi Sh.p.k., afati 20 janar 2027, edhe 21 ditë.');
  assert.equal(sq('Kasa satışı girilmeyen günler: 13 dhjetor. Kapalı günler olabilir; eksikse müşteriden isteyin.'), 'Ditët pa shitje të arkës: 13 dhjetor. Mund të jenë ditë të mbyllura; nëse mungojnë, kërkojini nga klienti.');
  assert.equal(sq('Alış faturası 77/26 - Dritan Market'), 'Faturë blerjeje 77/26 - Dritan Market');
});
test('dil: kullanıcı metni bozulmaz', () => {
  for (const s of ['Ofis için masa', 'Ali: duvar boyası', 'Prishtina Tedarik, Gjilan', 'KEK 2026/12', 'Zeqir Hoxha', 'ad@ornek.com', '1.234,56 €', '{0}', '']) assert.equal(sq(s), s);
});
test('dil: tehlike uyarıları açık', () => {
  assert.match(sq('GÖNDERMEYİN. 2 kutu onayladığınızla aynı değil. [30]: onaylı 10,00, sitede 11,00. Site hesabı bekliyorsa hesaplatın; düzelince burası yeşile döner.'), /^MOS E DËRGONI\. 2 kuti.*10,00.*11,00/);
  assert.match(sq('GÖNDERMEYİN. Yazarken sayfa değişti. Rakamların bir kısmı yazıldı; sayfayı yenileyip baştan başlayın.'), /^MOS E DËRGONI\. Faqja ndryshoi/);
});
test('dil: dil seçimi: bozuk değer atlanır, Arnavutça ve İngilizce bilgisayar dışında Türkçe', () => {
  assert.equal(dil.firstLang('sq', 'tr', null, 'tr-TR'), 'sq'); assert.equal(dil.firstLang('xx', undefined, 'sq', 'tr'), 'sq'); assert.equal(dil.firstLang(null, null, null, 'sq-XK'), 'sq'); assert.equal(dil.firstLang(null, null, null, 'en-US'), 'en'); assert.equal(dil.firstLang(null, null, null, 'de-DE'), 'tr'); assert.equal(dil.firstLang(null, undefined, null, undefined), 'tr');
  dil.setLang('sq'); assert.equal(dil.t('Kaydet'), 'Ruaj'); dil.setLang('de'); assert.equal(dil.lang(), 'sq'); dil.setLang('en'); assert.equal(dil.t('Kaydet'), 'Save'); dil.setLang('tr'); assert.equal(dil.t('Kaydet'), 'Kaydet'); // depo olmayan yerde de çalışır
});
test('dil: önbellek sınırı aşılınca da doğru çevirir', () => { const f = dil.translator({ 'Fiş no {0}': 'Nr. {0}' }); for (let i = 0; i < 12_000; i++) assert.equal(f(`Fiş no ${i}`), `Nr. ${i}`); });
test('dil: CSV: başlık ve hesap adı çevrilir, satıcı adı ve tırnaklı hücre aynen kalır', () => {
  dil.setLang('sq'); const r = dil.csvText('Hesap;Ad;Borç\r\n1010;Kasa;1,00\r\n"Kasa; Ad";Dritan;TOPLAM\r\n'); dil.setLang('tr');
  assert.equal(r, 'Llogaria;Emri;Debi\r\n1010;Arka;1,00\r\n"Kasa; Ad";Dritan;TOPLAM\r\n'); for (const l of Object.values(RULE_LABEL)) assert.equal(dil.csvText(String(l)), l);
});
test('dil: seçenek değeri ve bordro kâğıdı süzgeçten geçmez; alan değeri çevrilmez', () => {
  const dom = readFileSync(new URL('../public/dom.js', import.meta.url), 'utf8'), b = readFileSync(new URL('../public/bordro.js', import.meta.url), 'utf8');
  assert.match(dom, /tag === 'option' && attrs\?\.value === undefined/); assert.match(dom, /k === 'value'\) el\.value = v;/); assert.match(b, /plain\(tr\('sq', t\)\)/); assert.match(b, /plain\(`  \$\{tr\(lang\(\) === 'en' \? 'en' : 'tr', t\)\}`\)/);
});
test('dil: masaüstü kopyası güncel', async () => {
  const { toDesktop } = (await load('../scripts/dil-kopyala.mjs')) as unknown as { toDesktop: (...a: string[]) => string }; const rd = (p: string): string => readFileSync(new URL(p, import.meta.url), 'utf8');
  assert.equal(rd('../../desktop/src/dil-kopya.js'), toDesktop(rd('../public/i18n.js'), rd('../public/dil-sq.js'), rd('../public/dil-en.js'), rd('../public/dil.js')), 'node app/scripts/dil-kopyala.mjs çalıştırın');
});

test('defterdeki her fiş türünün Türkçe, Arnavutça ve İngilizce adı var', () => {
  const dir = new URL('../src/services/', import.meta.url); const kinds = new Set<string>();
  for (const f of readdirSync(dir)) for (const m of readFileSync(new URL(f, dir), 'utf8').matchAll(/sourceType: '(\w+)'/g)) kinds.add(m[1]!);
  const src = /const SRC = \{(.*)\};/.exec(readFileSync(new URL('../public/raporlar.js', import.meta.url), 'utf8'))![1]!; 
  assert.ok(kinds.size >= 11);
  for (const k of kinds) { const m = new RegExp(`${k}: '([^']+)'`).exec(src); assert.ok(m, `${k} adı yok`); assert.ok(ALL[m[1]!] && ALL_EN[m[1]!], `${m[1]} çevrilmemiş`); }
});

test('yalın yüzde Arnavutça biçimde yazılır, tutar ve metin değişmez', () => {
  const f = dil.translator({});
  assert.deepEqual(['%18', '%0', '%12,5', '18', '%abc def'].map(f), ['18%', '0%', '12,5%', '18', '%abc def']);
});

test('İngilizce: sözlükler aynı anahtarları taşır; fazlası yalnız birleşmeyi bekleyen dallardandır', () => {
  assert.deepEqual(Object.keys(SQ).filter((k) => !Object.hasOwn(EN, k)), []); assert.deepEqual(Object.keys(PANEL).filter((k) => !Object.hasOwn(PANEL_EN, k)), []);
});
test('İngilizce: birleşik iletiler, rakam aynen geçer, tehlike uyarıları', () => {
  const T: [string, string][] = [['Vergi no 810123457, son gün 20 January 2027, 21 gün kaldı', 'Tax no. 810123457, due 20 January 2027, 21 days left'], ['Satış kaydedildi. Fiş no 2026/14.', 'Sale saved. Entry no. 2026/14.'], ['Borç 1.234,56, alacak 1.234,56, fark 0,00. Hatalı satır: 0.', 'Debit 1.234,56, credit 1.234,56, difference 0,00. Rows with errors: 0.'],
    ['1010 Kasa', '1010 Cash'], ['Brüt ücret 2.150,00 €', 'Gross pay 2.150,00 €'], ['%18', '18%'], ['Pëllumbi Sh.p.k., son gün 20 January 2027, 21 gün kaldı.', 'Pëllumbi Sh.p.k., due 20 January 2027, 21 days left.'], ['Alış faturası 77/26 - Dritan Market', 'Purchase invoice 77/26 - Dritan Market'],
    ['Aboneliğiniz 20 January günü bitti.', 'Your subscription ended on 20 January.'], ['Ücretsiz denemeniz 6 January günü bitiyor, 7 gün kaldı.', 'Your free trial ends on 6 January, 7 days left.']];
  for (const [a, b] of [['1 firma', '1 company'], ['21 firma', '21 companies'], ['1 belge onay bekliyor', '1 document awaiting approval'], ['2 belge onay bekliyor', '2 documents awaiting approval']]) assert.equal(en(a!), b);
  for (const [a, b] of T) assert.equal(en(a), b); for (const s of ['Ofis için masa', 'Ali: duvar boyası', 'KEK 2026/12', 'ad@ornek.com', '1.234,56 €', '']) assert.equal(en(s), s);
  assert.match(en('GÖNDERMEYİN. 2 kutu onayladığınızla aynı değil. [30]: onaylı 10,00, sitede 11,00. Site hesabı bekliyorsa hesaplatın; düzelince burası yeşile döner.'), /^DO NOT SUBMIT\. 2 boxes.*10,00.*11,00/); assert.match(en('GÖNDERMEYİN. Yazarken sayfa değişti. Rakamların bir kısmı yazıldı; sayfayı yenileyip baştan başlayın.'), /^DO NOT SUBMIT\. The page changed/);
  assert.match(en('Abonelik etkin değil: kayıtlarınızı görüp indirebilirsiniz, yeni kayıt giremezsiniz. Abonelik için Ayarlar ve yedek sayfasını açın.'), /^The subscription is not active: you can view/);
});
test('İngilizce: CSV başlığı, hesap adı; satıcı adı aynen', () => {
  dil.setLang('en'); const r = dil.csvText('Hesap;Ad;Borç\r\n1010;Kasa;1,00\r\n"Kasa; Ad";Dritan;TOPLAM\r\n'), d = dil.csvText('şüpheli %18'); dil.setLang('tr');
  assert.equal(r, 'Account;Name;Debit\r\n1010;Cash;1,00\r\n"Kasa; Ad";Dritan;TOPLAM\r\n'); assert.equal(d, 'doubtful %18');
});
test('İngilizce: ATK dosyası dilden bağımsız: sunucu kodu dil sözlüğü kullanmaz, dosya isteği dil taşımaz', () => {
  const src = new URL('../src/', import.meta.url); for (const f of readdirSync(src, { recursive: true }) as string[]) if (f.endsWith('.ts')) { const s = readFileSync(new URL(f.replaceAll('\\', '/'), src), 'utf8'); assert.doesNotMatch(s, /from '[^']*(i18n|dil(-sq|-en)?)\.js'|accept-language/i, f); }
});
