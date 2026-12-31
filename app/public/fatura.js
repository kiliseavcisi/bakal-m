// Fatura kesme, iade belgesi ve teklif (docs/FATURA_TEKLIF_STOK_V8.md §3A-3C). Tutarı ve uyarıları sunucu hesaplar; ekran yalnız gösterir.
import { h, clear, call, keyed, state, company, go, reload, day, today, monthName, num, euro, fmt, msg, pill, empty, field, inp, sel, amount, table, td, n, btn, toast, dialog, monthPicker, head, plain, lang, only } from '/ui.js';
import { ZERO } from '/satis.js';
import { dec, paper } from '/fatura-kagit.js';

const TABS = [['', 'Faturalar'], ['teklifler', 'Teklifler'], ['bilgiler', 'Satıcı bilgileri']];
const at = (c, x) => `#/f/${c.id}/${x}`, api = (c, x) => `/api/companies/${c.id}/${x}`;
export const tabs = (c, page, list, tab) => h('nav', { class: 'tabs', 'aria-label': 'Bölüm' }, list.map(([k, t]) => h('a', { href: at(c, page + (k ? '/' + k : '')), 'aria-current': tab === k ? 'page' : false }, t)));
export async function invoicesView(body, tab = '') {
  const c = company(); const acts = tab === 'teklifler' ? only('entry', btn('Teklif hazırla', async () => go(at(c, 'teklif-yeni')))) : tab === '' ? only('entry', btn('Fatura kes', async () => go(at(c, 'fatura-yeni')))) : null;
  body.append(head('Fatura ve teklif', c.name, tab === '' ? monthPicker(reload) : null, acts), tabs(c, 'fatura', TABS, tab));
  if (tab === 'bilgiler') return settingsForm(body, c);
  if (tab === 'teklifler') return quotes(body, c);
  const p = state.period, { docs, settings } = await call('GET', api(c, `issued?period=${p}`));
  if (settings.missing.length) body.append(needInfo(c, settings.missing));
  if (!docs.length) return body.append(empty(`${monthName(p)} için kesilmiş fatura yok`, 'Fatura kesince satış, KDV ve alacak kendiliğinden deftere yazılır.'));
  body.append(table(['Numara', 'Müşteri', 'Tarih', 'Vade', '>KDV\'siz', '>KDV', '>Toplam', ''], docs.map((d) => h('tr', { class: 'go', onclick: () => go(at(c, `fatura-kagit/${d.id}`)) }, h('td', {}, h('a', { href: at(c, `fatura-kagit/${d.id}`) }, plain(d.number)), d.kind === 'credit_note' ? h('div', { class: 'small' }, `İade, asıl fatura ${d.original}`) : null), h('td', {}, plain(d.customer)), td(day(d.date), 'mut'), td(day(d.dueDate), 'mut'), ...[d.net, d.vat, d.total].map((x) => n(d.kind === 'credit_note' ? -x : x)),
    h('td', { class: 'act' }, d.coupon ? pill('', 'Kasadan geçti') : null, d.kind === 'invoice' && d.credited ? pill('warn', d.credited >= d.total ? 'İade edildi' : 'Bir kısmı iade') : null)))),
    h('p', { class: 'small' }, 'Kesilen fatura değişmez ve silinmez. Yanlışlık varsa faturayı açıp iade belgesi kesin.'));
}
const needInfo = (c, missing) => msg('warn', `Fatura kesmek için eksik bilgi: ${missing.join(', ')}. `, h('a', { href: at(c, 'fatura/bilgiler') }, 'Satıcı bilgilerini tamamlayın'));
async function quotes(body, c) {
  const { quotes: list } = await call('GET', api(c, 'quotes')); if (!list.length) return body.append(empty('Teklif yok', 'Teklif deftere yazılmaz; kabul edilince tek düğmeyle faturaya döner.'));
  const S = (q) => (q.status === 'invoiced' ? pill('ok', `Faturalandı: ${q.invoice}`) : q.status === 'rejected' ? pill('err', 'Kabul edilmedi') : q.expired ? pill('warn', 'Süresi geçti') : pill('', 'Açık'));
  body.append(table(['Numara', 'Müşteri', 'Tarih', 'Geçerlilik', '>Toplam', 'Durum'], list.map((q) => h('tr', { class: 'go', onclick: () => go(at(c, `teklif-kagit/${q.id}`)) }, h('td', {}, h('a', { href: at(c, `teklif-kagit/${q.id}`) }, plain(q.number))), h('td', {}, plain(q.customer)), td(day(q.date), 'mut'), td(day(q.validUntil), 'mut'), n(q.total), h('td', {}, S(q))))));
}
async function settingsForm(body, c) {
  const s = await call('GET', api(c, 'invoice-settings')); const f = { vatNo: inp({ value: s.vatNo, maxlength: 20 }), bankName: inp({ value: s.bankName, maxlength: 80 }), iban: inp({ value: s.iban, maxlength: 40 }), dueDays: inp({ value: s.dueDays, inputmode: 'numeric', maxlength: 3 }), prefix: inp({ value: s.prefix, maxlength: 7, disabled: !s.canSetFirst }), firstNo: inp({ value: s.firstNo, inputmode: 'numeric', maxlength: 6, disabled: !s.canSetFirst }), note: h('textarea', { rows: 2, maxlength: 300 }) }; f.note.value = s.note; const out = h('div');
  const own = s.missing.filter((x) => x !== 'KDV numarası');
  if (own.length) body.append(msg('warn', `Firma kartında eksik: ${own.join(', ')}. Firma özetindeki "Firma bilgileri" düğmesinden ekleyin.`));
  body.append(h('div', { class: 'desk solo' }, h('div', {}, h('div', { class: 'g2' }, c.vat ? field('KDV numarası', f.vatNo) : null, field('Ödeme süresi (gün)', f.dueDays), field('Banka', f.bankName), field('IBAN', f.iban), field('Numaranın önüne gelecek harfler (isteğe bağlı)', f.prefix), field(`${s.year} yılının ilk fatura numarası`, f.firstNo), field('Her faturanın altına yazılacak not', f.note, 'full')),
    h('p', { class: 'small' }, s.canSetFirst ? `Sıradaki numara ${s.next}. Yıl içinde başka programda fatura kestiyseniz ilk numarayı oradan sürdürün.` : `Sıradaki numara ${s.next}. Bu yıl fatura kesildiği için ön ek ve ilk numara değişmez.`), out,
    only('accounting', btn('Kaydet', async () => { await call('POST', api(c, 'invoice-settings'), { vatNo: f.vatNo.value, bankName: f.bankName.value, iban: f.iban.value, dueDays: Number(f.dueDays.value), prefix: f.prefix.value, firstNo: Number(f.firstNo.value), note: f.note.value }); toast('Kaydedildi.'); reload(); }, '', out)))));
}

// ---- Form ----
const plus = (iso, k) => { const d = new Date(`${iso}T12:00:00`); d.setDate(d.getDate() + k); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; };
export const newInvoiceView = (body, from, id) => editor(body, false, from === 'teklif' ? Number(id) : null);
export const quoteView = (body, id) => editor(body, true, id ? Number(id) : null);
async function editor(body, isQuote, quoteId) {
  const c = company(); const [set, { customers }, { items }, q] = await Promise.all([call('GET', api(c, 'invoice-settings')), call('GET', api(c, 'invoice-customers')), call('GET', api(c, 'items')), quoteId ? call('GET', api(c, `quotes/${quoteId}`)) : null]);
  const back = isQuote || q ? 'fatura/teklifler' : 'fatura'; body.append(head(isQuote ? (q ? `Teklifi düzelt: ${q.number}` : 'Teklif hazırla') : 'Fatura kes', c.name, btn('‹ Geri', async () => go(at(c, back)), 'sec')));
  if (!isQuote && set.missing.length) return body.append(needInfo(c, set.missing));
  const names = new Map(customers.map((x) => [x.name, x])); const cu = q?.customer ?? { kind: 'business', name: '', taxId: '', vatNo: '', address: '' };
  const f = { kind: sel([['business', 'İşletme'], ['person', 'Tüketici']], cu.kind), name: inp({ value: cu.name, list: 'musteriler', maxlength: 200 }), taxId: inp({ value: cu.taxId, maxlength: 40 }), vatNo: inp({ value: cu.vatNo, maxlength: 20 }), address: inp({ value: cu.address, maxlength: 300 }), date: inp({ type: 'date', value: isQuote && q ? q.date : today(), max: today() }), supply: inp({ type: 'date', value: today(), max: today() }), due: inp({ type: 'date', value: plus(today(), set.dueDays) }), valid: inp({ type: 'date', value: isQuote && q ? q.validUntil : plus(today(), 30) }), mode: sel([['net', 'KDV\'siz yazıyorum'], ['gross', 'KDV dahil yazıyorum']], q?.priceMode ?? 'net'), pay: sel([['', 'Tahsil edilmedi'], ['1010', 'Kasaya girdi'], ['1020', 'Bankaya girdi']], ''), coupon: inp({ maxlength: 40 }), note: inp({ value: q?.note ?? '', maxlength: 500 }) };
  f.name.addEventListener('input', () => { const x = names.get(f.name.value); if (!x) return; f.kind.value = x.kind; f.taxId.value = x.taxId; f.vatNo.value = x.vatNo; if (x.address) f.address.value = x.address; });
  const twice = new Set(items.map((x) => x.name).filter((x, i, a) => a.indexOf(x) !== i)); const label = (x) => (twice.has(x.name) ? `${x.name} (${x.unit})` : x.name); const byLabel = new Map(items.map((x) => [label(x), x])); const byId = new Map(items.map((x) => [x.id, x]));
  const L = [], tb = h('tbody'), sum = h('div'), warn = h('div'), out = h('div'), acks = new Set(); let last = null, lastSig = '', timer = 0, seq = 0;
  const add = (v) => {
    const l = { item: v?.itemId ?? null, d: inp({ value: v?.description ?? '', list: 'urunler', maxlength: 200, placeholder: 'Ürün ya da hizmet', 'aria-label': 'Açıklama' }), q: inp({ value: v ? dec(v.qtyMilli, 3).replaceAll('.', '') : '1', inputmode: 'decimal', 'aria-label': 'Miktar' }), u: inp({ value: v?.unit ?? 'copë', maxlength: 12, 'aria-label': 'Birim' }), a: amount({ value: v ? dec(v.priceE4, 4, 2).replaceAll('.', '') : '', 'aria-label': 'Birim fiyat' }), k: inp({ value: v?.discountBp ? dec(v.discountBp, 2) : '', inputmode: 'decimal', placeholder: '0', 'aria-label': 'İndirim %' }), p: sel(c.vat ? [[18, '%18'], [8, '%8'], [0, '%0']] : [[0, '%0']], v?.vatPercent ?? (c.vat ? 18 : 0), { 'aria-label': 'KDV oranı' }), z: sel(ZERO, v?.zeroBox ?? '', { 'aria-label': '%0 nedeni' }), zn: inp({ value: v?.zeroNote ?? '', maxlength: 200, placeholder: 'Kanun maddesi (boşsa kendiliğinden yazılır)', 'aria-label': 'Kanun maddesi' }), s: h('div', { class: 'small' }) };
    const show = () => { const it = byId.get(l.item); l.u.disabled = Boolean(it); clear(l.s); if (it?.track) l.s.append(isQuote ? 'Stok takipli ürün' : 'Stoktan düşer'); const zero = c.vat && Number(l.p.value) === 0; l.z.hidden = !zero; l.zn.hidden = !zero; };
    l.d.addEventListener('input', () => { const it = byLabel.get(l.d.value); l.item = it?.id ?? null; if (it) { l.d.value = it.name; l.u.value = it.unit; if (!l.a.value && it.priceE4 && f.mode.value === 'net') l.a.value = dec(it.priceE4, 4, 2).replaceAll('.', ''); if (c.vat) l.p.value = String(it.vatPercent); } show(); }); l.p.addEventListener('change', show);
    const tr = h('tr', {}, h('td', {}, l.d, l.s, l.z, l.zn), h('td', { class: 'p' }, l.q), h('td', { class: 'p' }, l.u), h('td', { class: 'n' }, l.a), h('td', { class: 'p' }, l.k), h('td', { class: 'p' }, l.p), h('td', { class: 'x' }, h('button', { type: 'button', class: 'sec', 'aria-label': 'Kalemi çıkar', onclick: () => { if (L.length < 2) return; L.splice(L.indexOf(l), 1); tr.remove(); changed(); } }, '×')));
    L.push(l); tb.append(tr); show();
  };
  const data = () => ({ date: f.date.value, customer: { kind: f.kind.value, name: f.name.value, taxId: f.taxId.value, vatNo: f.vatNo.value, address: f.address.value }, priceMode: f.mode.value, note: f.note.value, lines: L.map((l) => ({ itemId: l.item, description: l.d.value, unit: l.u.value, qty: l.q.value, price: l.a.value, discount: l.k.value, vatPercent: Number(l.p.value), zeroBox: l.z.value, zeroNote: l.zn.value })),
    ...(isQuote ? { validUntil: f.valid.value } : { supplyDate: f.supply.value, dueDate: f.due.value, paidAccountCode: f.pay.value, couponNo: f.coupon.value, quoteId: q?.id ?? null, quoteRev: q?.rev ?? null }) });
  const show = (r) => {
    clear(sum); clear(warn); sum.append(h('div', { class: 'sum', role: 'status' }, h('div', {}, h('span', {}, 'Numara'), h('b', {}, plain(q && isQuote ? q.number : r.number))), h('div', {}, h('span', {}, 'KDV\'siz'), num(r.net)), r.rates.filter((x) => x.pct).map((x) => h('div', {}, h('span', {}, `KDV %${x.pct}`), num(x.vat))), h('div', {}, h('span', {}, 'Toplam'), h('b', {}, euro(r.total)))));
    for (const w of r.warnings ?? []) { const b = h('input', { type: 'checkbox', checked: acks.has(w.code), onchange: () => (b.checked ? acks.add(w.code) : acks.delete(w.code)) }); b.checked = acks.has(w.code); warn.append(h('div', { class: 'msg warn' }, w.message, h('label', { class: 'opt' }, b, 'Okudum, devam edilsin'))); }
  };
  const preview = async (loud) => {
    clearTimeout(timer); const d = data(), sig = JSON.stringify(d), my = ++seq; if (sig === lastSig && last) return last;
    try { const r = await call('POST', api(c, isQuote ? 'quotes/preview' : 'issued/preview'), d); if (my !== seq) return loud ? preview(true) : null; last = r; lastSig = sig; show(r); return r; }
    catch (e) { if (my === seq) { last = null; lastSig = ''; clear(warn); clear(sum); if (loud) throw e; if (e.network || L.some((l) => l.d.value && l.a.value)) sum.append(h('p', { class: 'mut', role: 'status' }, e.message)); } return null; }
  };
  const changed = () => { clearTimeout(timer); timer = setTimeout(() => void preview(false), 350); };
  const post = keyed(); const submit = async () => {
    const r = await preview(true); if (!r) return; if ((r.warnings ?? []).some((w) => !acks.has(w.code))) throw new Error('Önce sarı uyarıları okuyup işaretleyin.');
    const d = data(); if (isQuote) { const x = await post('POST', api(c, q ? `quotes/${q.id}` : 'quotes'), { ...d, rev: q?.rev ?? null }); toast(`Teklif kaydedildi: ${x.number}.`); return go(at(c, `teklif-kagit/${x.id}`)); }
    dialog('Fatura kesilsin mi?', (close) => ({ body: h('div', {}, h('p', {}, h('b', {}, plain(`${r.number} · ${d.customer.name}`))), h('p', {}, `Toplam ${euro(r.total)}, KDV ${euro(r.vat)}`), h('p', { class: 'small' }, d.couponNo.trim() ? 'Bu satış kasadan geçtiği için deftere yazılmaz; tutarı Z raporuyla girer.' : 'Kesilen fatura değişmez. Yanlış çıkarsa iade belgesi kesilir.')), ok: 'Faturayı kes',
      onOk: async () => { const x = await post('POST', api(c, 'issued'), { ...d, expectedTotal: r.total, acks: [...acks] }); close(); toast(`Fatura kesildi: ${x.number}.`); go(at(c, `fatura-kagit/${x.id}`)); } }));
  };
  if (q) q.lines.forEach((l) => add(l)); else add();
  const box = h('div', { oninput: changed, onchange: changed }, h('div', { class: 'g2' }, field('Müşteri', f.name), field('Alıcı türü', f.kind), field('Müşterinin vergi/NUI numarası', f.taxId), field('Müşterinin KDV numarası (varsa)', f.vatNo), field('Adres', f.address, 'full'), field(isQuote ? 'Teklif tarihi' : 'Fatura tarihi', f.date), isQuote ? field('Geçerlilik', f.valid) : field('Teslim tarihi', f.supply), isQuote ? null : field('Son ödeme', f.due), field('Fiyatlar', f.mode), isQuote ? null : field('Tahsilat', f.pay), isQuote ? null : field('Fiskal kupon numarası (satış kasadan geçtiyse)', f.coupon), field('Not', f.note, 'full')),
    h('h3', {}, 'Kalemler'), h('table', { class: 'lines kalem' }, h('thead', {}, h('tr', {}, ['Ürün ya da hizmet', 'Miktar', 'Birim', 'Birim fiyat', 'İndirim %', 'KDV', ''].map((x) => h('th', {}, x)))), tb), btn('Kalem ekle', async () => { add(); changed(); }, 'link'));
  body.append(h('div', { class: 'faturaform' }, h('datalist', { id: 'musteriler' }, customers.map((x) => h('option', { value: x.name }))), h('datalist', { id: 'urunler' }, items.map((x) => h('option', { value: label(x) }))), box, sum, warn, out, h('div', { class: 'row' }, btn(isQuote ? 'Teklifi kaydet' : 'Faturayı kes', submit, '', out))));
  if (q) void preview(false);
}

// ---- Kâğıt ----
let second = null;
const langPick = (draw) => { second ??= lang() === 'sq' ? '' : lang(); return sel([['', 'Yalnız Arnavutça'], ['en', 'Arnavutça ve İngilizce'], ['tr', 'Arnavutça ve Türkçe']], second, { 'aria-label': 'Kâğıdın dili', onchange: (e) => { second = e.target.value; draw(); } }); };
const sheet = (body, d, kind) => { const box = h('div'); const draw = () => { clear(box); box.append(paper(d, kind, second)); }; body.append(h('div', { class: 'row noprint' }, h('div', { class: 'dilsec' }, langPick(draw)), btn('Yazdır ya da PDF kaydet', async () => print())), box); draw(); };
export async function invoicePaper(body, id) {
  const c = company(), d = await call('GET', api(c, `issued/${Number(id)}`)); const inv = d.kind === 'invoice', open = inv && d.lines.some((l) => l.creditedNet < l.net);
  body.append(h('div', { class: 'noprint' }, head(inv ? `Fatura ${d.number}` : `İade belgesi ${d.number}`, d.coupon ? 'Kasadan geçti; deftere Z raporuyla girer.' : 'Deftere yazıldı.', btn('‹ Geri', async () => go(at(c, 'fatura')), 'sec'), open ? only('accounting', btn('İade belgesi kes', async () => creditDialog(c, d), 'sec')) : null),
    d.credits.map((x) => msg('warn', h('a', { href: at(c, `fatura-kagit/${x.id}`) }, `${x.number}: ${euro(x.total)} iade edildi`))), d.original ? h('p', {}, h('a', { href: at(c, `fatura-kagit/${d.original.id}`) }, `Asıl fatura ${d.original.number}`)) : null)); sheet(body, d, d.kind);
}
export async function quotePaper(body, id) {
  const c = company(), q = await call('GET', api(c, `quotes/${Number(id)}`)); const set = (status) => async () => { await call('POST', api(c, `quotes/${q.id}/status`), { status }); reload(); };
  body.append(h('div', { class: 'noprint' }, head(`Teklif ${q.number}`, null, btn('‹ Geri', async () => go(at(c, 'fatura/teklifler')), 'sec'), ...(q.status === 'open' ? [only('entry', btn('Kabul edilmedi', set('rejected'), 'sec')), only('entry', btn('Düzelt', async () => go(at(c, `teklif-yeni/${q.id}`)), 'sec')), only('entry', btn('Faturaya çevir', async () => go(at(c, `fatura-yeni/teklif/${q.id}`))))] : q.status === 'rejected' ? [only('entry', btn('Yeniden aç', set('open'), 'sec'))] : [])),
    q.invoice ? msg('ok', h('a', { href: at(c, `fatura-kagit/${q.invoice.id}`) }, `Faturalandı: ${q.invoice.number}`)) : null)); sheet(body, q, 'quote');
}
function creditDialog(c, d) {
  dialog('İade belgesi', (close) => {
    const post = keyed(), sum = h('div'), warn = h('div'), acks = new Set(); let timer = 0, seq = 0, last = null, sig = ''; const mode = sel([['return', 'Mal geri geldi (miktar)'], ['price', 'Fiyat indirimi (tutar)']], 'return'), date = inp({ type: 'date', value: today(), min: d.date, max: today() }), reason = inp({ maxlength: 200 }), stock = h('input', { type: 'checkbox', checked: true }); stock.checked = true;
    const pay = sel([['', 'Alacaktan düş'], ['1010', 'Kasadan geri ödendi'], ['1020', 'Bankadan geri ödendi']], ''), coupon = inp({ maxlength: 40 }); const rows = d.lines.filter((l) => l.creditedNet < l.net).map((l) => ({ l, i: inp({ inputmode: 'decimal', 'aria-label': l.description }), left: h('span', { class: 'small' }) }));
    const label = () => { for (const r of rows) { clear(r.left); r.left.append(mode.value === 'return' ? `en çok ${dec(r.l.qtyMilli - r.l.creditedQty, 3)} ${r.l.unit}` : `en çok ${euro(r.l.net - r.l.creditedNet)}`); } }; mode.addEventListener('change', () => { for (const r of rows) r.i.value = ''; label(); }); label();
    const data = () => ({ mode: mode.value, date: date.value, reason: reason.value, restock: stock.checked, paidAccountCode: pay.value, couponNo: coupon.value, lines: rows.filter((r) => r.i.value.trim()).map((r) => ({ lineId: r.l.id, [mode.value === 'return' ? 'qty' : 'net']: r.i.value })) });
    const preview = async (loud) => { clearTimeout(timer); const b = data(), s = JSON.stringify(b), my = ++seq; if (last && s === sig) return last;
      try { const r = await call('POST', api(c, `issued/${d.id}/credit/preview`), b); if (my !== seq) return loud ? preview(true) : null; last = r; sig = s; clear(sum); clear(warn); sum.append(h('div', { class: 'sum', role: 'status' }, h('div', {}, h('span', {}, 'Numara'), h('b', {}, plain(r.number))), h('div', {}, h('span', {}, 'KDV\'siz'), num(r.net)), h('div', {}, h('span', {}, 'KDV'), num(r.vat)), h('div', {}, h('span', {}, 'Toplam'), h('b', {}, euro(r.total)))));
        for (const w of r.warnings) { const x = h('input', { type: 'checkbox', onchange: () => (x.checked ? acks.add(w.code) : acks.delete(w.code)) }); x.checked = acks.has(w.code); warn.append(h('div', { class: 'msg warn' }, w.message, h('label', { class: 'opt' }, x, 'Okudum, devam edilsin'))); } return r; }
      catch (e) { if (my === seq) { last = null; clear(sum); clear(warn); if (loud) throw e; if (b.lines.length && b.reason.trim()) sum.append(h('p', { class: 'mut', role: 'status' }, e.message)); } return null; } };
    const changed = () => { clearTimeout(timer); timer = setTimeout(() => void preview(false), 350); };
    return { body: h('div', { oninput: changed, onchange: changed }, h('div', { class: 'g2' }, field('İade türü', mode), field('Tarih', date), field('Neden', reason, 'full'), d.coupon ? field('İade kuponunun numarası', coupon) : field('Para', pay)), table(['Kalem', '>İade'], rows.map((r) => h('tr', {}, h('td', {}, plain(r.l.description), h('div', {}, r.left)), h('td', { class: 'num', style: 'width:150px' }, r.i)))),
      btn('Tamamını iade et', async () => { for (const r of rows) r.i.value = mode.value === 'return' ? dec(r.l.qtyMilli - r.l.creditedQty, 3).replaceAll('.', '') : fmt(r.l.net - r.l.creditedNet).replaceAll('.', ''); changed(); }, 'link'), d.lines.some((l) => l.itemId) ? h('label', { class: 'opt' }, stock, 'Geri gelen mal stoğa girsin') : null, sum, warn), ok: 'İade belgesini kes', noEnter: true,
      onOk: async () => { const r = await preview(true); if (!r) return; if (r.warnings.some((w) => !acks.has(w.code))) throw new Error('Önce sarı uyarıları okuyup işaretleyin.'); const x = await post('POST', api(c, `issued/${d.id}/credit`), { ...data(), expectedTotal: r.total, acks: [...acks] }); close(); toast(`İade belgesi kesildi: ${x.number}.`); go(at(c, `fatura-kagit/${x.id}`)); } };
  }, 'big');
}
