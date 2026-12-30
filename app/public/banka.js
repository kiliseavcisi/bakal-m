// Banka ekstresi eşleme ve demirbaş ekranları (docs/KALAN_KONULAR_V4.md §2A, §2C). Hiçbir öneri kendiliğinden kaydedilmez.
import { h, clear, call, keyed, company, go, reload, day, today, num, euro, money, fmt, msg, pill, empty, field, inp, sel, amount, table, td, n, btn, toast, dialog, voidDialog, head, t as tt, only, can } from '/ui.js';
import { mapping } from '/firmalar.js';
import { fileToBase64 } from '/dom.js';

let account = '1020';
/** append + null ve dizi güvenliği */
const put = (el, ...kids) => { for (const k of kids.flat(Infinity)) if (k !== null && k !== undefined && k !== false) el.append(k); };
const NOTMONEY = /^(1200|1310|18\d\d|15\d\d)$/;
const accounts = async (c) => (await call('GET', `/api/companies/${c.id}/accounts`)).accounts;

export async function bankPage(body, tab = '') {
  const c = company(); const accs = await accounts(c); const mine = accs.filter((a) => a.type === 'asset' && !NOTMONEY.test(a.code));
  if (!mine.some((a) => a.code === account)) account = '1020';
  const opts = mine.map((a) => [a.code, `${a.code} ${a.name}`]); if (!opts.some((o) => o[0] === '1020')) opts.unshift(['1020', '1020 Banka']);
  const pick = sel(opts, account, { 'aria-label': 'Ekstrenin hesabı', style: 'width:auto', onchange: (e) => { account = e.target.value; reload(); } });
  const v = await call('GET', `/api/companies/${c.id}/bank?account=${account}&filter=${tab === 'hepsi' ? 'all' : 'open'}`);
  put(body, head('Banka', `${c.name}, ekstredeki hareketleri deftere bağlayın`, opts.length > 1 ? pick : null),
    h('nav', { class: 'tabs', 'aria-label': 'Bölüm' }, [['', `Eşlenecek${v.openCount ? ` (${v.openCount})` : ''}`], ['hepsi', 'Bütün hareketler'], ['mutabakat', 'Mutabakat'], ['dosyalar', 'Ekstre dosyaları']].map(([k, t]) => h('a', { href: `#/f/${c.id}/banka${k ? '/' + k : ''}`, 'aria-current': tab === k ? 'page' : false }, t))));
  if (tab === 'mutabakat') return reconcile(body, c, v);
  if (tab === 'dosyalar') return files(body, c, v);
  if (tab === '' && can('entry')) put(body, importBox(c));
  if (!v.total) return put(body, empty('Henüz ekstre yok', 'E-bankacılıktan indirdiğiniz Excel ya da CSV dosyasını yukarıdan seçin. PDF ekstre okunmaz.'));
  if (!v.rows.length) return put(body, empty('Eşlenecek hareket kalmadı', 'Mutabakat bölümünde banka ile defterin tutup tutmadığına bakın.'));
  const sure = v.rows.filter((r) => !r.matched && r.choices[0]?.strong);
  if (tab === '' && sure.length > 1) put(body, h('div', { class: 'row' }, only('entry', btn(`Kesin görünen ${sure.length} hareketi birlikte onayla`, async () => bulk(c, sure), 'sec'))));
  put(body, table(['Tarih', 'Açıklama', '>Tutar', tab === '' ? 'Öneri' : 'Durum', ''], v.rows.map((r) => h('tr', {}, td(day(r.date), 'mut'), h('td', {}, h('b', { class: 'wrap' }, r.description || r.reference || 'Açıklama yok'), r.description && r.reference ? h('div', { class: 'small' }, r.reference) : ''), n(r.amount),
    h('td', {}, r.matched ? h('span', {}, pill('ok', 'Eşlendi'), h('div', { class: 'small' }, r.done.map((d) => `${d.no} ${d.description}`).join(', '))) : r.choices[0] ? h('span', {}, r.choices[0].label, r.choices[0].strong ? '' : h('div', { class: 'small' }, 'Emin değil, kontrol edin')) : h('span', { class: 'mut' }, 'Öneri yok')),
    h('td', { class: 'act' }, r.matched ? only('accounting', btn('Geri al', async () => undo(c, r), 'link')) : [r.choices[0]?.strong ? only('entry', btn('Onayla', async () => { await match(c, r, r.choices[0]); done(c, r); })) : null, only('entry', btn(r.choices[0]?.strong ? 'Değiştir' : 'Seç', async () => matchDialog(c, r, accs, v), r.choices[0]?.strong ? 'link' : 'sec'))])))));
  if (v.rows.length === 300) put(body, h('p', { class: 'small' }, 'İlk 300 hareket gösteriliyor; eşledikçe sıradakiler gelir.'));
}
const post1 = new Map(); // hareket → anahtar: çift tıklama ya da kopan yanıt ikinci fiş yazmaz
const match = (c, r, ch, extra = {}) => { if (!post1.has(r.id)) post1.set(r.id, keyed()); const { kind, entryIds, payrollId, payKind, partyKey, code } = ch; return post1.get(r.id)('POST', `/api/companies/${c.id}/bank/lines/${r.id}/match`, { kind, entryIds, payrollId, payKind, partyKey, code, ...extra }); };
const done = (c, r) => { post1.delete(r.id); toast('Hareket eşlendi.', async () => { await call('POST', `/api/companies/${c.id}/bank/lines/${r.id}/unmatch`, {}); reload(); }); reload(); };
const undo = (c, r) => dialog('Eşleme geri alınsın mı?', (close) => ({ body: h('p', {}, 'Bu eşlemeyle yazılan fiş ters çevrilir. Defterde zaten var olan bir kayda bağlandıysa o kayıt durur, yalnız bağ kalkar.'), ok: 'Geri al', danger: true, onOk: async () => { await call('POST', `/api/companies/${c.id}/bank/lines/${r.id}/unmatch`, {}); post1.delete(r.id); close(); reload(); } }));

function bulk(c, list) {
  dialog(`${list.length} hareket birlikte onaylansın mı?`, (close) => {
    const cb = list.map((r) => h('input', { type: 'checkbox', checked: true, 'aria-label': r.description }));
    return { body: h('div', {}, h('p', {}, 'Her satırı kontrol edin; şüpheli olanın işaretini kaldırın.'), h('div', { style: 'max-height:52vh;overflow:auto' }, table(['', 'Tarih', 'Açıklama', 'Nereye', '>Tutar'], list.map((r, i) => h('tr', {}, h('td', {}, cb[i]), td(day(r.date), 'mut'), td(r.description), td(r.choices[0].label), n(r.amount)))))), ok: 'İşaretlileri onayla',
      onOk: async () => { let ok = 0; const errs = []; for (const [i, r] of list.entries()) { if (!cb[i].checked) continue; try { await match(c, r, r.choices[0]); post1.delete(r.id); ok++; } catch (e) { errs.push(`${r.description.slice(0, 40)}: ${e.message}`); if (e.network || e.status === 401) break; } } close(); toast(errs.length ? `${ok} hareket eşlendi, ${errs.length} hareket eşlenemedi. ${errs[0]}` : `${ok} hareket eşlendi.`); reload(); } };
  }, 'big');
}
function matchDialog(c, r, accs, v) {
  dialog('Bu hareket nedir?', (close) => {
    const dir = r.amount < 0 ? 'out' : 'in'; const radios = []; const opt = (label, val, extra = null) => { const i = h('input', { type: 'radio', name: 'es', checked: radios.length === 0 }); radios.push([i, val]); const pick = () => { i.checked = true; }; extra?.addEventListener('change', pick); return h('div', {}, h('label', { class: 'opt' }, i, label), extra ? h('div', { class: 'sub' }, extra) : null); };
    const party = sel([['', 'Yükleniyor…']], ''), code = sel([['', 'Hesap seçin'], ...accs.filter((a) => a.type !== 'unclassified' && a.code !== account && !/^(1200|2010|1810|1820|1590|23[123]0|15\d\d)$/.test(a.code)).map((a) => [a.code, `${a.code} ${a.name}`])], '');
    party.setAttribute('aria-label', tt(dir === 'out' ? 'Satıcı' : 'Müşteri')); code.setAttribute('aria-label', tt('Hesap')); let P = [];
    call('GET', `/api/companies/${c.id}/balances`).then((b) => { P = (dir === 'out' ? b.suppliers : b.customers).filter((p) => p.balance > 0).concat((dir === 'out' ? b.suppliers : b.customers).filter((p) => p.balance <= 0)); clear(party); party.append(...[['', P.length ? 'Seçin' : 'Kayıtlı taraf yok'], ...P.map((p) => [p.key, `${p.name}, bakiye ${euro(p.balance)}`])].map(([x, t]) => h('option', { value: x }, t))); fxShow(); }).catch(() => { clear(party); party.append(h('option', { value: '' }, 'Liste alınamadı, kutuyu yeniden açın')); });
    const free = (v.reconciliation?.missing ?? []).filter((e) => Math.sign(e.amount) === Math.sign(r.amount)); const checks = free.map((e) => [h('input', { type: 'checkbox' }), e]); const s = h('p', { class: 'small', 'aria-live': 'polite' }); const total = () => checks.filter(([i]) => i.checked).reduce((t, [, e]) => t + e.amount, 0);
    const many = free.length ? h('div', { class: 'pickbox', onchange: () => { const sum = total(); s.textContent = tt(sum === r.amount ? `Seçilen ${euro(sum)}, hareketle tutuyor.` : `Seçilen ${euro(sum)}, hareket ${euro(r.amount)}.`); } }, checks.map(([i, e]) => h('label', { class: 'opt' }, i, `${day(e.date)}, ${e.no} ${e.description}, ${euro(e.amount)}`)), s) : null;
    const note = inp({ maxlength: 80 }); const flag = (t) => { const i = h('input', { type: 'checkbox' }); return [i, h('label', { class: 'opt', hidden: true }, i, t)]; };
    const [dup, dupB] = flag('Kontrol ettim, bu ayrı bir işlem'), [adv, advB] = flag('Fazlası avans olarak kalsın'), [fx, fxB] = flag('Kalan fark kur farkıdır, bakiyeyi kapat');
    const box = h('div', {}, h('p', {}, h('b', {}, r.description || r.reference), h('br'), h('span', { class: 'mut' }, `${day(r.date)}, ${euro(r.amount)}`)), h('div', { role: 'radiogroup', 'aria-label': 'Hareketin karşılığı' }, r.choices.map((x) => opt(x.label, () => x)),
      opt(dir === 'out' ? 'Satıcıya ödeme' : 'Müşteriden tahsilat', () => { if (!party.value) throw new Error(dir === 'out' ? 'Satıcıyı seçin' : 'Müşteriyi seçin'); return { kind: 'party', partyKey: party.value }; }, party), opt('Başka bir hesap (masraf, vergi, kasa, ortak…)', () => { if (!code.value) throw new Error('Hesabı seçin'); return { kind: 'account', code: code.value }; }, code),
      many ? opt('Defterdeki bir ya da birkaç kayıt', () => ({ kind: 'existing', entryIds: checks.filter(([i]) => i.checked).map(([, e]) => e.id) }), many) : null), field('Not (isteğe bağlı)', note), dupB, advB, fxB);
    const cur = () => radios.find(([i]) => i.checked); const fxShow = () => { let k = ''; try { k = cur()?.[1]().partyKey ?? ''; } catch { /* henüz seçilmedi */ } fxB.hidden = !P.find((p) => p.key === k)?.fx; if (fxB.hidden) fx.checked = false; }; box.addEventListener('change', fxShow);
    return { body: box, ok: 'Kaydet', noEnter: true, onOk: async () => { try { await match(c, r, cur()[1](), { note: note.value, acknowledgeDuplicate: dup.checked, acknowledgeAdvance: adv.checked, closeFx: fx.checked }); close(); done(c, r); } catch (e) { if (e.detail?.code === 'MAYBE_RECORDED') dupB.hidden = false; if (e.detail?.code === 'ADVANCE') advB.hidden = false; throw e; } } };
  }, 'big');
}

function importBox(c) {
  const out = h('div'); const file = h('input', { type: 'file', accept: '.csv,.xlsx,.txt', hidden: true, 'aria-label': 'Ekstre dosyası' }); const post = keyed(); let f = null;
  const run = async (map, fmtv = 'auto') => {
    clear(out); if (!f) throw new Error('Dosya seçin'); const cur = { filename: f.name, contentBase64: await fileToBase64(f), account, moneyFormat: fmtv, ...(map ? { mapping: map } : {}) }; const r = await call('POST', `/api/companies/${c.id}/bank/preview`, cur);
    if (!r.preview) { put(out, mapping(r, (m) => run(m, fmtv))); return; }
    const p = r.preview; const used = r.mapping;
    if (p.needFormat) { put(out, msg('warn', p.errors[0]), h('div', { class: 'row' }, btn('1.234 bin iki yüz otuz dört', async () => run(used, 'eu'), 'sec'), btn('1,234 bin iki yüz otuz dört', async () => run(used, 'us'), 'sec'))); return; }
    if (p.errors.length) { put(out, msg('err', 'Dosya alınmadı, hiçbir hareket kaydedilmedi.'), h('ul', { class: 'fix' }, p.errors.map((e) => h('li', {}, e))), h('details', {}, h('summary', {}, 'Sütunları elle seç'), mapping(r, (m) => run(m, fmtv)))); return; }
    const gap = h('input', { type: 'checkbox' });
    put(out, h('div', { class: 'strip' }, [['Dönem', `${day(p.from)} – ${day(p.to)}`], ['Yeni hareket', String(p.fresh)], ['Daha önce alınmış', String(p.known)], ['Kapanış bakiyesi', p.closing === null ? 'yok' : euro(p.closing)]].map(([l, x]) => h('div', {}, h('span', {}, l), h('b', { style: 'font-size:19px' }, x)))),
      p.chain === 'ok' ? msg('ok', 'Bakiyeler hareketlerle tutuyor.') : null, p.warnings.map((w) => msg('warn', w)), p.chain === 'broken' ? h('label', { class: 'opt' }, gap, 'Eksik satır olabileceğini biliyorum, yine de al') : null,
      p.fresh ? h('div', { class: 'row' }, btn(`${p.fresh} hareketi al`, async () => { const x = await post('POST', `/api/companies/${c.id}/bank/import`, { ...cur, mapping: used, expectedNew: p.fresh, acknowledgeGap: gap.checked }); toast(`${x.added} hareket alındı. Şimdi eşleyin.`); reload(); }, '', out), btn('Vazgeç', async () => clear(out), 'sec')) : msg('ok', 'Bu dosyadaki bütün hareketler zaten alınmış.'),
      h('details', {}, h('summary', {}, 'Hareketleri göster'), table(['Tarih', 'Açıklama', '>Tutar', '>Bakiye', ''], p.sample.map((m) => h('tr', {}, td(day(m.date), 'mut'), td(m.description), n(m.amount), td(m.balance === null ? '' : num(m.balance), 'num'), td(m.known ? 'Zaten var' : '', 'mut'))))), h('details', {}, h('summary', {}, 'Sütunlar yanlış mı?'), mapping(r, (m) => run(m, fmtv))));
  };
  const go1 = async (x) => { f = x; if (f) try { await run(null); } catch (e) { clear(out); put(out, msg('err', e.message)); } }; file.addEventListener('change', () => { const x = file.files[0]; file.value = ''; void go1(x); });
  const drop = h('div', { class: 'drop', ondragover: (e) => { e.preventDefault(); drop.classList.add('over'); }, ondragleave: () => drop.classList.remove('over'), ondrop: (e) => { e.preventDefault(); drop.classList.remove('over'); void go1(e.dataTransfer.files[0]); } }, h('span', {}, h('b', {}, 'Banka ekstresi yükle'), h('span', { class: 'small', style: 'display:block' }, 'Excel (.xlsx) ya da CSV. Dosyayı buraya sürükleyebilirsiniz.')), file, btn('Dosya seç', async () => file.click(), 'sec'));
  return h('div', {}, drop, out);
}
function files(body, c, v) {
  if (!v.batches.length) return put(body, empty('Alınmış ekstre yok'));
  put(body, table(['Dosya', 'Dönem', '>Hareket', '>Kapanış bakiyesi', ''], v.batches.map((b) => h('tr', {}, h('td', {}, h('b', {}, b.filename)), td(`${day(b.from)} – ${day(b.to)}`, 'mut'), td(b.count, 'num'), td(b.closing === null ? '' : num(b.closing), 'num'), h('td', { class: 'act' }, only('accounting', btn('Dosyayı geri al', async () => dialog('Ekstre geri alınsın mı?', (close) => ({ body: h('p', {}, 'Bu dosyadan gelen hareketler listeden çıkar. Eşlenmiş hareket varsa önce onların eşlemesini geri almanız gerekir.'), ok: 'Geri al', danger: true, onOk: async () => { await call('POST', `/api/companies/${c.id}/bank/batches/${b.id}/undo`, {}); close(); toast('Ekstre geri alındı.'); reload(); } })), 'link')))))));
}
function reconcile(body, c, v) {
  const r = v.reconciliation; if (!r) return put(body, empty('Mutabakat için önce ekstre yükleyin'));
  const ok = r.rest === 0 && r.openSum === 0 && r.missingSum === 0;
  put(body, r.bank === null ? msg('warn', 'Ekstrede kapanış bakiyesi yok ya da bakiyeler tutmuyor; yalnız farklar listelenir.') : msg(ok ? 'ok' : r.rest === 0 ? 'warn' : 'err', ok ? `Banka ve defter ${day(r.to)} itibarıyla tutuyor.` : r.rest === 0 ? 'Fark, aşağıdaki eşlenmemiş kayıtlardan geliyor. Onlar bitince bakiye tutacak.' : `Açıklanamayan ${euro(r.rest)} fark var. En sık nedeni açılış bakiyesinin girilmemesi ya da önceki ekstrenin yüklenmemesidir.`), r.rest ? h('p', {}, h('a', { href: `#/f/${c.id}/defter/acilis` }, 'Açılış bakiyelerine git')) : null,
    h('div', { class: 'cols' }, h('section', {}, h('h2', {}, `${day(r.to)} durumu`), table(['Kalem', '>Tutar'], [['Defterdeki bakiye', r.ledger], ['Ekstrede olup deftere işlenmemiş', r.openSum], ['Defterde olup ekstrede görünmeyen', -r.missingSum], ...(r.rest === null ? [] : [['Açıklanamayan fark', r.rest]])].map(([l, x]) => h('tr', {}, td(l), n(x))).concat(r.bank === null ? [] : [h('tr', { class: 'total' }, td('Ekstredeki kapanış bakiyesi'), n(r.bank))])), v.openCount ? h('p', {}, h('a', { href: `#/f/${c.id}/banka` }, `Eşlenecek ${v.openCount} hareket var`)) : ''),
      h('section', {}, h('h2', {}, 'Defterde olup ekstrede görünmeyen'), r.missing.length ? table(['Tarih', 'Kayıt', '>Tutar'], r.missing.map((e) => h('tr', {}, td(day(e.date), 'mut'), td(`${e.no} ${e.description}`), n(e.amount)))) : empty('Böyle bir kayıt yok'))));
}

// ---- Demirbaş ----
export const ASSET_KINDS = [['1520', 'Taşıt, bilgisayar, mobilya, alet (yılda %20)'], ['1530', 'Makine, tesis ve diğer (yılda %10)'], ['1510', 'Bina (yılda %5)'], ['1500', 'Arsa ve arazi (amortisman yok)'], ['1540', 'Yazılım, lisans, hak (süreyi siz yazın)']];
const KIND = Object.fromEntries(ASSET_KINDS.map(([k, t]) => [k, t.replace(/ \(.*/, '')]));
export async function assetsPage(body) {
  const c = company(); const { assets, runs, next } = await call('GET', `/api/companies/${c.id}/assets`); const live = assets.filter((a) => !a.disposedOn), gone = assets.filter((a) => a.disposedOn); const sum = (k) => live.reduce((s, a) => s + a[k], 0);
  put(body, head('Demirbaşlar', c.name, only('accounting', btn('Eski demirbaş ekle', async () => openingDialog(c), 'sec')), only('entry', btn('Alış gir', async () => go(`#/f/${c.id}/alis-yeni`)))));
  if (!assets.length) return put(body, empty('Henüz demirbaş yok', 'Yeni alınan demirbaşı alış faturasıyla girin: gider hesabı yerine demirbaş türünü seçmeniz yeter. Programdan önce alınmış olanları "Eski demirbaş ekle" ile yazın.'));
  put(body, h('div', { class: 'strip' }, [['Maliyet', sum('cost')], ['Birikmiş amortisman', sum('accum')], ['Kalan değer', sum('book')]].map(([l, x]) => h('div', {}, h('span', {}, l), h('b', {}, euro(x))))),
    live.length ? table(['Demirbaş', 'Kullanıma alındı', '>Oran', '>Maliyet', '>Birikmiş', '>Kalan', ''], live.map((a) => h('tr', {}, h('td', {}, h('b', {}, a.name), h('div', { class: 'small' }, KIND[a.code] ?? a.code)), td(day(a.inUse), 'mut'), td(a.rateBp ? '%' + String(a.rateBp / 100).replace('.', ',') : 'yok', 'num'), n(a.cost), n(a.accum), n(a.book), h('td', { class: 'act' }, a.invoiceId === null ? only('accounting', btn('Kartı sil', async () => dialog('Kart silinsin mi?', (close) => ({ body: h('p', {}, 'Yanlış girilen kart listeden kalkar. Amortismanı yazılmışsa silinemez.'), ok: 'Sil', danger: true, onOk: async () => { await call('POST', `/api/companies/${c.id}/assets/${a.id}/cancel`, {}); close(); reload(); } })), 'link')) : null, only('accounting', btn('Satıldı ya da atıldı', async () => disposeDialog(c, a), 'sec')))))) : empty('Kullanımda demirbaş yok'),
    h('h2', {}, 'Yıllık amortisman'));
  if (next && next.lines.length) {
    const post = keyed(); const out = h('div'); put(body, h('p', {}, h('b', {}, `${next.year} için ${euro(next.total)}`), next.blocked ? h('span', { class: 'mut' }, `  ${next.blocked}`) : ''), table(['Demirbaş', '>Oran', '>Bu yıl', '>Yıl sonunda birikmiş', ''], next.lines.map((l) => h('tr', {}, td(l.name), td('%' + String(l.rateBp / 100).replace('.', ','), 'num'), n(l.amount), n(l.accumAfter), td(l.half ? 'Yarım yıl' : '', 'mut')))),
      h('p', { class: 'small' }, 'Yılın ilk altı ayında alınana tam yıl, sonraki altı ayında alınana yarım yıl amortisman yazılır. Bu kural ATK rehberinden alındı; ilk kullanımda muhasebecinize teyit ettirin.'), next.blocked ? null : h('div', { class: 'row' }, only('accounting', btn(`${next.year} amortismanını yaz`, async () => { const r = await post('POST', `/api/companies/${c.id}/depreciation`, { year: next.year, expectedTotal: next.total }); toast(`Amortisman yazıldı. Fiş no ${r.entryNo}.`); reload(); }, '', out))), out);
  } else put(body, h('p', { class: 'mut' }, 'Yazılacak amortisman yok.'));
  if (runs.length) put(body, table(['Yıl', '>Demirbaş', '>Tutar', ''], runs.map((r, i) => h('tr', {}, td(r.year), td(r.count, 'num'), n(r.total), h('td', { class: 'act' }, i === 0 ? only('accounting', btn('İptal et', async () => voidDialog(c.id, r.entryId, `${r.year} amortismanı`, reload), 'link')) : '')))));
  if (gone.length) put(body, h('h2', {}, 'Elden çıkarılanlar'), table(['Demirbaş', 'Çıkış', '>Maliyet', '>Kalan değer', ''], gone.map((a) => h('tr', {}, td(a.name), td(day(a.disposedOn), 'mut'), n(a.cost), n(a.book), h('td', { class: 'act' }, only('accounting', btn('Çıkışı iptal et', async () => voidDialog(c.id, a.disposalEntryId, 'Demirbaş çıkışı', reload), 'link')))))));
}
function openingDialog(c) {
  dialog('Eski demirbaş ekle', (close) => {
    const post = keyed(); const y = Number(today().slice(0, 4)); const kind = sel(ASSET_KINDS, '1520'), name = inp({ maxlength: 200 }), use = inp({ type: 'date', max: today() }), cost = amount(), acc = amount(), first = sel([y - 1, y, y + 1].map((x) => [x, x]), y), years = inp({ inputmode: 'numeric', placeholder: '5' }); const yf = field('Kaç yılda biter (1-20)', years); yf.hidden = true; kind.addEventListener('change', () => { yf.hidden = kind.value !== '1540'; });
    return { noEnter: true, body: h('div', {}, h('p', { class: 'small' }, 'Programı kullanmaya başlamadan önce alınmış demirbaş içindir. Fiş yazılmaz; tutarların açılış mizanında olması gerekir.'), h('div', { class: 'g2' }, field('Ad', name, 'full'), field('Tür', kind, 'full'), yf, field('Kullanıma alındığı gün', use), field('Maliyet', cost), field('Bugüne kadar yazılmış amortisman', acc), field('Programda ilk amortisman yılı', first))), ok: 'Ekle',
      onOk: async () => { await post('POST', `/api/companies/${c.id}/assets`, { code: kind.value, name: name.value, inUse: use.value, cost: cost.value, accum: acc.value, firstYear: Number(first.value), years: kind.value === '1540' ? years.value : '' }); close(); toast('Demirbaş eklendi.'); reload(); } };
  });
}
function disposeDialog(c, a) {
  dialog(`${a.name} elden çıkarılsın mı?`, (close) => {
    const post = keyed(); const how = sel([['1', 'Satıldı'], ['0', 'Atıldı ya da kullanılamaz oldu']], '1'), date = inp({ type: 'date', value: today(), max: today() }), who = inp({ maxlength: 200 }), tax = inp({ maxlength: 40 }), no = inp({ maxlength: 40 }), net = amount(), vat = sel(c.vat ? [[18, '%18'], [8, '%8'], [0, '%0']] : [[0, '%0']], c.vat ? 18 : 0), zero = sel([['', 'Neden %0? Seçin'], ['9', 'İndirim hakkı olmayan muaf satış'], ['11', 'İhracat']], c.vat ? '' : '9'), pay = sel([['', 'Tahsil edilmedi'], ['1020', 'Bankaya girdi'], ['1010', 'Kasaya girdi']], '');
    const zf = field('%0 nedeni', zero); const S = h('div', { class: 'g2', style: 'margin-top:10px' }, field('Alıcı', who, 'full'), field('Alıcının vergi/NUI numarası', tax), field('Fatura numarası', no), field('KDV\'siz satış tutarı', net), field('KDV', vat), zf, field('Tahsilat', pay)); const res = h('p', { 'aria-live': 'polite' });
    const show = () => { S.hidden = how.value === '0'; zf.hidden = vat.value !== '0' || !c.vat; const x = how.value === '0' ? 0 : money(net.value); clear(res); if (x !== null) { const d = x - a.book; res.append(d === 0 ? 'Kazanç ya da zarar yok.' : `${d > 0 ? 'Kazanç' : 'Zarar'} ${fmt(Math.abs(d))} € (satış ${fmt(x)}, kalan değer ${fmt(a.book)}).`); } }; show();
    return { noEnter: true, body: h('div', { oninput: show, onchange: show }, h('div', { class: 'g2' }, field('Ne oldu?', how), field('Tarih', date)), S, res), ok: 'Kaydet', danger: true,
      onOk: async () => { const sold = how.value === '1'; const r = await post('POST', `/api/companies/${c.id}/assets/${a.id}/dispose`, { date: date.value, sold, ...(sold ? { customerName: who.value, customerTaxId: tax.value, docNo: no.value, net: net.value, vatPercent: Number(vat.value), zeroBox: vat.value === '0' ? zero.value : '', paidAccountCode: pay.value } : {}) }); close(); toast(`Çıkış kaydedildi. Fiş no ${r.entryNo}.`); reload(); } };
  });
}

// ---- Döviz alanı (alış ve satış formları) ----
export const CUR = [['EUR', 'Avro (€)'], ['USD', 'ABD doları (USD)'], ['CHF', 'İsviçre frangı (CHF)'], ['GBP', 'İngiliz sterlini (GBP)'], ['TRY', 'Türk lirası (TRY)'], ['ALL', 'Arnavut leki (ALL)'], ['MKD', 'Makedon dinarı (MKD)'], ['RSD', 'Sırp dinarı (RSD)'], ...['SEK', 'NOK', 'DKK', 'PLN', 'HUF', 'CZK', 'RON', 'CNY', 'JPY', 'AUD', 'CAD'].map((x) => [x, x])];
/** 1 € = X kur alanı. dateOf(): belge tarihi. Kur internetten gelmez; son yazılan kur yalnız öneridir. */
export function fxFields(dateOf, onChange) {
  const cur = sel(CUR, 'EUR'), rate = inp({ inputmode: 'decimal', maxlength: 20 }), ack = h('input', { type: 'checkbox' }), last = h('div', { class: 'hint small' }); const rf = field('1 € kaç birim', rate, '', last); const ab = h('label', { class: 'opt', hidden: true }, ack, 'Kuru kontrol ettim, doğru'); let typed = false, seq = 0;
  const show = () => { rf.hidden = cur.value === 'EUR'; if (rf.hidden) ab.hidden = true; };
  const load = async () => { show(); if (cur.value === 'EUR' || !dateOf()) return; const my = ++seq; try { const { rate: r } = await call('GET', `/api/fx?currency=${cur.value}&date=${dateOf()}`); if (my !== seq) return; clear(last); last.append(r ? `Son yazılan: ${r.text} (${day(r.date)}). Merkez Bankası'nın o günkü kurunu yazın.` : 'Kosova Merkez Bankası\'nın (bqk-kos.org) belge tarihindeki kurunu yazın.'); if (r && !typed) rate.value = r.text; onChange?.(); } catch { /* öneri gelmezse elle yazılır */ } };
  rate.addEventListener('input', () => { typed = true; }); cur.addEventListener('change', () => { typed = false; rate.value = ''; ack.checked = false; void load(); }); show();
  return { nodes: [field('Para birimi', cur), rf], ackBox: ab, load, value: () => (cur.value === 'EUR' ? {} : { currency: cur.value, rate: rate.value, acknowledgeRate: ack.checked }), foreign: () => cur.value !== 'EUR', name: () => cur.value,
    eur: (c) => { const m = Number(rate.value.replace(',', '.')); return cur.value !== 'EUR' && m > 0 && /^\d+([.,]\d{1,6})?$/.test(rate.value.trim()) ? Math.round(c / m) : null; }, failed: (e) => { if (e.detail?.code === 'RATE_JUMP') ab.hidden = false; },
    get: () => ({ cur: cur.value, rate: rate.value }), set: (v) => { if (!v?.cur) return; cur.value = v.cur; rate.value = v.rate ?? ''; typed = !!v.rate; show(); if (v.cur !== 'EUR') void load(); } };
}
