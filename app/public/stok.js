// Stok durumu, ürünler, alıştan stoğa ve stok değerinin deftere yazılması (docs/FATURA_TEKLIF_STOK_V8.md §3D-3E)
import { h, clear, call, keyed, state, company, go, reload, day, today, monthName, lastDay, addMonth, euro, fmt, msg, pill, empty, field, inp, sel, amount, table, td, n, btn, toast, dialog, monthPicker, head, plain, save, only, can } from '/ui.js';
import { tabs } from '/fatura.js';
import { dec } from '/fatura-kagit.js';

const TABS = [['', 'Stok durumu'], ['urunler', 'Ürünler'], ['alis', 'Alıştan stoğa'], ['deger', 'Değeri deftere yaz']];
const at = (c, x) => `#/f/${c.id}/${x}`, api = (c, x) => `/api/companies/${c.id}/${x}`; let asOf = null;
const KIND = { opening: 'Açılış', purchase: 'Alış', purchase_return: 'Alış iadesi', sale: 'Satış', sale_return: 'Satıştan iade', waste: 'Fire', count: 'Sayım' };
const qty = (q, u) => h('td', { class: 'num' }, plain(`${dec(q, 3)} ${u}`));
export async function stockView(body, tab = '', id) {
  const c = company(); if (tab === 'urun') return itemView(body, c, Number(id));
  body.append(head('Stok', c.name, tab === 'alis' || tab === 'deger' ? monthPicker(reload) : null, ...(tab === '' ? [only('entry', btn('Sayım gir', async () => moveDialog(c, 'count'))), only('entry', btn('Fire gir', async () => moveDialog(c, 'waste'), 'sec'))] : tab === 'urunler' ? [only('entry', btn('Ürün ekle', async () => itemDialog(c)))] : [])), tabs(c, 'stok', TABS, tab));
  await ({ '': stock, urunler: items, alis: purchases, deger: valuation }[tab] ?? stock)(body, c);
}
async function stock(body, c) {
  const d = asOf ?? today(); const r = await call('GET', api(c, `stock?date=${d}`)); const pick = inp({ type: 'date', value: d, max: today(), onchange: () => { asOf = pick.value && pick.value !== today() ? pick.value : null; reload(); } });
  body.append(h('div', { class: 'row' }, h('div', { class: 'f s' }, h('label', {}, 'Hangi gün', pick)), btn('Listeyi indir (CSV)', async () => save(api(c, `stock.csv?date=${d}`), `stok-${d}.csv`), 'sec')));
  if (!r.items.length) return body.append(empty('Stok takipli ürün yok', 'Önce "Ürünler" sekmesinden ürün ekleyin, sonra açılış stoğunu ya da alışını girin.'));
  const bad = r.items.filter((x) => x.negative || x.noCost); if (bad.length) body.append(msg('warn', `${bad.length} üründe stok eksi ya da maliyet yok; eksik alışı, açılışı ya da sayımı girin.`));
  body.append(table(['Ürün', '>Miktar', '>Ortalama maliyet', '>Değer', ''], [...r.items.map((x) => h('tr', { class: 'go', onclick: () => go(at(c, `stok/urun/${x.id}`)) }, h('td', {}, h('a', { href: at(c, `stok/urun/${x.id}`) }, plain(x.name)), x.code ? h('div', { class: 'small' }, plain(x.code)) : null), qty(x.qty, x.unit), td(x.avgE4 === null ? '' : `${dec(x.avgE4, 4, 2)} €`, 'num'), n(x.value), h('td', { class: 'act' }, x.negative ? pill('err', 'Eksi') : x.noCost ? pill('warn', 'Maliyet yok') : null))), h('tr', { class: 'total' }, td('Toplam'), td(''), td(''), n(r.total), td(''))]),
    h('p', { class: 'small' }, 'Kestiğiniz fatura stoktan kendiliğinden düşer. Kasa satışları ürün ürün düşmez; ay sonunda sayım girince fark kapanır.'));
}
async function items(body, c) {
  const { items: l } = await call('GET', api(c, 'items?all=1')); if (!l.length) return body.append(empty('Ürün yok', 'Eklediğiniz ürün ve hizmetler fatura keserken listeden seçilir.'));
  const live = l.filter((x) => !x.archived), old = l.filter((x) => x.archived); const row = (x) => h('tr', { class: x.archived ? 'void' : '' }, h('td', {}, x.track ? h('a', { href: at(c, `stok/urun/${x.id}`) }, plain(x.name)) : h('b', {}, plain(x.name)), x.code ? h('div', { class: 'small' }, plain(x.code)) : null), h('td', {}, plain(x.unit)), td(`%${x.vatPercent}`), td(x.priceE4 ? `${dec(x.priceE4, 4, 2)} €` : '', 'num'), td(x.track ? 'Takipli' : 'Takip yok', 'mut'),
    h('td', { class: 'act' }, x.archived ? only('entry', btn('Geri al', async () => { await call('POST', api(c, `items/${x.id}/archive`), { archived: false }); reload(); }, 'link')) : [only('entry', btn('Düzelt', async () => itemDialog(c, x), 'link')), only('entry', btn('Kaldır', async () => { await call('POST', api(c, `items/${x.id}/archive`), { archived: true }); toast('Ürün kaldırıldı.', async () => { await call('POST', api(c, `items/${x.id}/archive`), { archived: false }); reload(); }); reload(); }, 'link'))]));
  const T = ['Ürün', 'Birim', 'KDV', '>KDV\'siz fiyat', 'Stok', '']; if (live.length) body.append(table(T, live.map(row))); if (old.length) body.append(h('details', {}, h('summary', {}, `Kaldırılan ürünler (${old.length})`), table(T, old.map(row))));
}
function itemDialog(c, x = null, after = reload) {
  dialog(x ? 'Ürünü düzelt' : 'Ürün ekle', (close) => {
    const post = keyed(); const f = { name: inp({ value: x?.name ?? '', maxlength: 200 }), code: inp({ value: x?.code ?? '', maxlength: 40 }), unit: inp({ value: x?.unit ?? 'copë', maxlength: 12, list: 'birimler' }), vat: sel(c.vat ? [[18, '%18'], [8, '%8'], [0, '%0']] : [[0, '%0']], x?.vatPercent ?? (c.vat ? 18 : 0)), price: amount({ value: x?.priceE4 ? dec(x.priceE4, 4, 2).replaceAll('.', '') : '' }), track: h('input', { type: 'checkbox' }) }; f.track.checked = x ? x.track : true; if (x?.moves) { f.unit.disabled = true; f.track.disabled = true; }
    return { body: h('div', {}, h('div', { class: 'g2' }, field('Ad', f.name, 'full'), field('Birim', f.unit), field('Kod ya da barkod (isteğe bağlı)', f.code), field('KDV oranı', f.vat), field('KDV\'siz satış fiyatı (isteğe bağlı)', f.price)), h('datalist', { id: 'birimler' }, ['copë', 'kg', 'litër', 'm', 'm²', 'orë', 'pako'].map((u) => h('option', { value: u }))), h('label', { class: 'opt' }, f.track, h('span', {}, 'Stoğu izlensin', h('span', { class: 'small' }, 'Hizmet ve danışmanlık gibi kalemlerde kapatın.')))), ok: 'Kaydet',
      onOk: async () => { const r = await post('POST', api(c, x ? `items/${x.id}` : 'items'), { name: f.name.value, code: f.code.value, unit: f.unit.value, vatPercent: Number(f.vat.value), price: f.price.value, track: f.track.checked }); close(); toast('Ürün kaydedildi.'); after(r.id); } };
  });
}
async function moveDialog(c, kind, itemId = null) {
  const { items: all } = await call('GET', api(c, 'items')); const l = all.filter((x) => x.track); if (!l.length) throw new Error('Önce stoğu izlenen bir ürün ekleyin.');
  dialog({ count: 'Sayım', waste: 'Fire', opening: 'Açılış stoğu' }[kind], (close) => {
    const post = keyed(); const it = h('select', {}, l.map((x) => h('option', { value: x.id, selected: x.id === itemId }, plain(`${x.name} (${x.unit})`)))), q = inp({ inputmode: 'decimal' }), d = inp({ type: 'date', value: today(), max: today() }), cost = amount(), note = inp({ maxlength: 200 });
    return { body: h('div', {}, h('p', { class: 'mut' }, { count: 'O gün sonunda elde kaç tane varsa onu yazın; fark kendiliğinden bulunur.', waste: 'Bozulan, kırılan ya da kaybolan mal.', opening: 'Programa başlarken elde olan mal ve maliyeti.' }[kind]), h('div', { class: 'g2' }, field('Ürün', it, 'full'), field(kind === 'count' ? 'Sayılan miktar' : 'Miktar', q), field('Tarih', d), kind === 'opening' ? field('Toplam maliyet, KDV\'siz', cost) : null, field(kind === 'waste' ? 'Neden' : 'Not', note, 'full'))), ok: 'Kaydet',
      onOk: async () => { const r = await post('POST', api(c, 'stock/moves'), { itemId: Number(it.value), kind, date: d.value, qty: q.value, cost: kind === 'opening' ? cost.value : '', note: note.value }); close(); toast(`Kaydedildi. Eldeki miktar ${dec(r.qty, 3)}.`); reload(); } };
  });
}
async function itemView(body, c, id) {
  const { item: x, state: s, moves } = await call('GET', api(c, `stock/${id}`)); const has = moves.some((m) => m.kind === 'opening' && !m.void);
  body.append(head('Ürün hareketleri', null, btn('‹ Stok', async () => go(at(c, 'stok')), 'sec'), has ? null : only('entry', btn('Açılış stoğu gir', async () => moveDialog(c, 'opening', id), 'sec')), only('entry', btn('Fire gir', async () => moveDialog(c, 'waste', id), 'sec')), only('entry', btn('Sayım gir', async () => moveDialog(c, 'count', id)))), h('p', {}, h('b', {}, plain(x.name))), h('div', { class: 'strip' }, h('div', {}, h('span', {}, 'Elde'), h('b', {}, plain(`${dec(s.qty, 3)} ${x.unit}`))), h('div', {}, h('span', {}, 'Değer'), h('b', {}, euro(s.value)))));
  if (s.negative) body.append(msg('err', 'Stok eksi: eksik alışı, açılışı ya da sayımı girin.')); else if (s.noCost) body.append(msg('warn', 'Maliyeti yok: açılış stoğunu ya da alışını girin.'));
  if (!moves.length) return body.append(empty('Hareket yok', 'Açılış stoğunu girin ya da alış faturasını stoğa alın.'));
  body.append(table(['Tarih', 'Tür', 'Kaynak', '>Değişim', '>Kalan', '>Değer', ''], moves.map((m) => h('tr', { class: m.void ? 'void' : '' }, td(day(m.date), 'mut'), td(KIND[m.kind]), h('td', { class: 'mut' }, m.docId ? h('a', { href: at(c, `fatura-kagit/${m.docId}`) }, plain(m.ref)) : plain(m.ref || m.note)), td(m.void ? '' : (m.delta > 0 ? '+' : '') + dec(m.delta, 3), 'num'), td(m.void ? '' : dec(m.qty, 3), 'num'), m.void ? td('') : n(m.value),
    h('td', { class: 'act' }, m.void ? pill('', 'İptal') : m.docId ? null : only('accounting', btn('İptal et', async () => dialog('Stok hareketi iptal edilsin mi?', (close) => ({ body: h('p', {}, 'Hareket silinmez, iptal edilmiş olarak görünür. Sonraki miktarlar yeniden hesaplanır.'), ok: 'İptal et', danger: true, onOk: async () => { await call('POST', api(c, `stock/moves/${m.id}/cancel`)); close(); reload(); } })), 'link')))))));
}
async function purchases(body, c) {
  const p = state.period, { purchases: l } = await call('GET', api(c, `stock/purchases?period=${p}`)); body.append(h('p', { class: 'small' }, 'Kaydedilmiş alış faturasındaki malı ürünlere dağıtın. Deftere ikinci kez yazılmaz, yalnız stok artar.')); if (!l.length) return body.append(empty(`${monthName(p)} için alış yok`, 'Onaylanan faturalar burada listelenir.'));
  body.append(table(['Satıcı', 'Tarih', 'No', '>Tutar', '>Stoğa alınan', ''], l.map((x) => h('tr', {}, h('td', {}, h('b', {}, plain(x.party)), x.kind === 'credit_note' ? h('div', { class: 'small' }, 'Alış iadesi') : null), td(day(x.date), 'mut'), h('td', { class: 'mut' }, plain(x.no)), n(x.expense), n(x.stocked), h('td', { class: 'act' }, x.stocked >= x.expense ? pill('ok', 'Tamamı stokta') : only('entry', btn(x.kind === 'credit_note' ? 'Stoktan çıkar' : 'Stoğa al', async () => intake(c, x), 'sec')))))));
}
async function intake(c, x) {
  const { items: all } = await call('GET', api(c, 'items')); const l = all.filter((i) => i.track); if (!l.length) throw new Error('Önce stoğu izlenen bir ürün ekleyin.'); const left = x.expense - x.stocked;
  dialog(x.kind === 'credit_note' ? 'Stoktan çıkar' : 'Stoğa al', (close) => {
    const post = keyed(), R = [], tb = h('tbody'); const add = (v) => { const r = { i: h('select', { 'aria-label': 'Ürün' }, h('option', { value: '' }, 'Stoğa alma'), l.map((i) => h('option', { value: i.id }, plain(`${i.name} (${i.unit})`)))), q: inp({ inputmode: 'decimal', placeholder: 'Miktar', 'aria-label': 'Miktar' }), a: amount({ value: v ? fmt(v.net).replaceAll('.', '') : '', 'aria-label': 'Maliyet' }) }; const hit = v && l.find((i) => i.name.toLowerCase() === v.description.trim().toLowerCase()); if (hit) r.i.value = String(hit.id); R.push(r); tb.append(h('tr', {}, h('td', {}, r.i, v?.description ? h('div', { class: 'small' }, plain(v.description)) : null), h('td', { class: 'n' }, r.q), h('td', { class: 'n' }, r.a))); };
    if (x.lines.length && !x.stocked) x.lines.forEach(add); else add();
    return { body: h('div', {}, h('p', { class: 'mut' }, plain(`${x.party} ${x.no}`)), h('p', {}, `Bu faturadan stoğa yazılabilecek tutar ${euro(left)}.`), x.code !== '5010' ? msg('warn', `Bu alış ${x.code} hesabına yazılmış, mal alımı (5010) değil. Kâr değişmez ama gider iki hesapta farklı görünür.`) : null, h('table', { class: 'lines' }, h('thead', {}, h('tr', {}, ['Ürün', 'Miktar', 'Maliyet'].map((t) => h('th', {}, t)))), tb), btn('Satır ekle', async () => add(), 'link')), ok: 'Kaydet', noEnter: true,
      onOk: async () => { const lines = R.filter((r) => r.i.value).map((r) => ({ itemId: Number(r.i.value), qty: r.q.value, cost: r.a.value })); if (!lines.length) throw new Error('En az bir ürün seçin.'); await post('POST', api(c, `stock/from-invoice/${x.id}`), { lines }); close(); toast('Stok güncellendi.'); reload(); } };
  }, 'big');
}
async function valuation(body, c) {
  const p = state.period, v = await call('GET', api(c, `stock/valuation?date=${lastDay(p)}`)); const out = h('div'), post = keyed();
  body.append(h('p', { class: 'mut' }, 'Alışlar gider hesabına yazılır. Ay sonunda elde kalan malın değeri giderden stok hesabına aktarılır; yalnız aradaki fark yazılır.'), h('div', { class: 'strip' }, [[`${day(v.asOf)} günü eldeki stok`, v.value], ['Defterdeki stok', v.ledger], ['Yazılacak fark', v.diff]].map(([l, x]) => h('div', {}, h('span', {}, l), h('b', {}, euro(x))))));
  if (!v.fixed && can('accounting')) { const s = sel(v.accounts.map((a) => [a.code, `${a.code} ${a.name}`]), v.account, { onchange: async () => { try { await call('POST', api(c, 'stock/setup'), { accountCode: s.value }); } catch (e) { toast(e.message); } reload(); } }); body.append(h('div', { class: 'row' }, field('Stok hesabı', s, 'w'))); }
  if (v.blocked.length) return body.append(msg('warn', 'Önce şunları düzeltin:', h('ul', {}, v.blocked.map((x) => h('li', {}, x)))));
  if (!v.diff) return body.append(msg('ok', 'Defterdeki stok zaten bu değerde; yazılacak bir şey yok.'));
  const opts = v.needsChoice ? [['equity', 'Program öncesinden kalan mal; özkaynağa yazılsın'], ['goods', 'Bu yıl gider yazılmıştı; giderden düşülsün']].map(([k, t]) => { const i = h('input', { type: 'radio', name: 'acilis', value: k }); return [i, h('label', { class: 'opt' }, i, t)]; }) : [];
  body.append(opts.length ? h('div', {}, h('h3', {}, `Açılış stoğu (${euro(v.opening)}) nereden geldi?`), opts.map((x) => x[1])) : '', out, h('div', { class: 'row' }, only('accounting', btn('Deftere yaz', async () => { const to = opts.find(([i]) => i.checked)?.[0].value ?? ''; if (opts.length && !to) throw new Error('Bir seçenek işaretleyin'); const r = await post('POST', api(c, 'stock/valuation'), { date: v.asOf, expectedDiff: v.diff, openingTo: to }); toast(`Stok değeri yazıldı. Fiş no ${r.entryNo}.`); reload(); }, '', out))), h('p', { class: 'small' }, 'Yanlış yazılırsa fişi Defter bölümünden iptal edin.'));
}
