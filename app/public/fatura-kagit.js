// Basılan fatura, iade belgesi ve teklif (docs/FATURA_TEKLIF_STOK_V8.md §3A/9). Arnavutça esastır, istenirse yanına ikinci dil yazılır; panel sözlüğünden geçmez.
import { h, plain, fmt } from '/dom.js';

const L = {
  invoice: ['Faturë', 'Invoice', 'Fatura'], credit_note: ['Notë kreditore', 'Credit note', 'İade belgesi'], quote: ['Ofertë', 'Quote', 'Teklif'],
  no: ['Numri', 'Number', 'Numara'], date: ['Data e lëshimit', 'Issue date', 'Düzenleme tarihi'], supply: ['Data e furnizimit', 'Supply date', 'Teslim tarihi'], due: ['Afati i pagesës', 'Payment due', 'Son ödeme'], valid: ['E vlefshme deri më', 'Valid until', 'Geçerlilik'],
  seller: ['Shitësi', 'Seller', 'Satıcı'], buyer: ['Blerësi', 'Buyer', 'Alıcı'], tax: ['Nr. fiskal', 'Tax no.', 'Vergi no'], vatno: ['Nr. i TVSH-së', 'VAT no.', 'KDV no'],
  desc: ['Përshkrimi', 'Description', 'Açıklama'], qty: ['Sasia', 'Qty', 'Miktar'], price: ['Çmimi pa TVSH', 'Unit price excl. VAT', 'KDV\'siz birim fiyat'], disc: ['Zbritja', 'Discount', 'İndirim'], net: ['Vlera pa TVSH', 'Net', 'KDV\'siz'], vat: ['TVSH', 'VAT', 'KDV'], total: ['Totali', 'Total', 'Toplam'],
  base: ['Baza e tatueshme', 'Taxable amount', 'Matrah'], sum: ['Totali për pagesë', 'Total payable', 'Ödenecek toplam'], sumCredit: ['Totali i kredituar', 'Total credited', 'İade toplamı'], sumQuote: ['Totali i ofertës', 'Quote total', 'Teklif toplamı'],
  orig: ['Për faturën', 'For invoice', 'Asıl fatura'], reason: ['Arsyeja', 'Reason', 'Neden'], bank: ['Pagesa në llogarinë', 'Pay to account', 'Ödeme hesabı'], paidCash: ['Paguar me para në dorë', 'Paid in cash', 'Nakit ödendi'], paidBank: ['Paguar përmes bankës', 'Paid by bank', 'Bankadan ödendi'], coupon: ['Nr. i kuponit fiskal', 'Fiscal coupon no.', 'Fiskal kupon no'],
  notFiscal: ['Ky dokument nuk është kupon fiskal.', 'This document is not a fiscal coupon.', 'Bu belge fiskal kupon değildir.'], notInvoice: ['Kjo ofertë nuk është faturë.', 'This quote is not an invoice.', 'Bu teklif fatura değildir.'], signS: ['Lëshoi', 'Issued by', 'Düzenleyen'], signB: ['Pranoi', 'Received by', 'Teslim alan'],
};
export const dec = (n, d, min = 0) => { const a = Math.abs(n), p = 10 ** d; let f = String(a % p).padStart(d, '0'); while (f.length > min && f.endsWith('0')) f = f.slice(0, -1); return `${n < 0 ? '−' : ''}${String(Math.floor(a / p)).replace(/\B(?=(\d{3})+(?!\d))/g, '.')}${f ? ',' + f : ''}`; };
const dmy = (d) => d.split('-').reverse().join('.');
/** second: '' | 'en' | 'tr' */
export function paper(d, kind, second) {
  const k = second === 'en' ? 1 : second === 'tr' ? 2 : 0; const T = (key) => [plain(L[key][0]), k ? h('span', { class: 'iki' }, plain(` / ${L[key][k]}`)) : null]; const p = (x, cls = '') => h('td', { class: cls }, plain(x)); const row = (key, v) => (v ? h('div', {}, h('span', { class: 'mut' }, T(key), plain(': ')), plain(v)) : null);
  const s = d.seller, c = d.customer, credit = kind === 'credit_note', quote = kind === 'quote'; const disc = d.creditMode !== 'price' && d.lines.some((l) => l.discountBp), num = (key) => h('th', { class: 'num' }, T(key));
  const notes = [...new Set(d.lines.map((l) => l.zeroNote).filter(Boolean))];
  return h('section', { class: 'slip kagit', lang: 'sq' },
    h('div', { class: 'sliphead' }, h('div', {}, h('b', { class: 'ad' }, plain(s.name)), h('div', {}, plain(s.address)), row('tax', s.taxId), row('vatno', s.vatNo), s.phone || s.email ? h('div', {}, plain([s.phone, s.email].filter(Boolean).join(' · '))) : null),
      h('div', {}, h('b', { class: 'tur' }, T(kind)), row('no', d.number), row('date', dmy(d.date)), quote ? row('valid', dmy(d.validUntil)) : row('supply', dmy(d.supplyDate)), d.dueDate ? row('due', dmy(d.dueDate)) : null)),
    h('div', { class: 'alici' }, h('span', { class: 'mut' }, T('buyer')), h('div', {}, h('b', {}, plain(c.name))), h('div', {}, plain(c.address)), row('tax', c.taxId), row('vatno', c.vatNo)),
    credit ? h('div', { class: 'alici' }, row('orig', `${d.original.number}, ${dmy(d.original.date)}`), row('reason', d.reason)) : null,
    h('table', {}, h('thead', {}, h('tr', {}, h('th', {}, plain('#')), h('th', {}, T('desc')), num('qty'), num('price'), disc ? num('disc') : null, num('net'), num('vat'), num('total'))),
      h('tbody', {}, d.lines.map((l, i) => h('tr', {}, p(i + 1), p(l.description), p(l.qtyMilli ? `${dec(l.qtyMilli, 3)} ${l.unit}` : '–', 'num'), p(dec(l.unitNetE4, 4, 2), 'num'), disc ? p(l.discountBp ? `${dec(l.discountBp, 2)}%` : '', 'num') : null, p(fmt(l.net), 'num'), p(`${fmt(l.vat)} (${l.vatPercent}%)`, 'num'), p(fmt(l.net + l.vat), 'num'))))),
    h('table', { class: 'toplam' }, h('tbody', {}, d.rates.map((r) => h('tr', {}, h('td', {}, T('base'), plain(` ${r.pct}%`)), p(fmt(r.net), 'num'), h('td', {}, T('vat')), p(fmt(r.vat), 'num'))), h('tr', { class: 'total' }, h('td', { colspan: 3 }, T(credit ? 'sumCredit' : quote ? 'sumQuote' : 'sum')), p(`${fmt(d.total)} EUR`, 'num')))),
    notes.map((x) => h('p', { class: 'small' }, plain(x))), d.note ? h('p', {}, plain(d.note)) : null, !credit && s.note ? h('p', {}, plain(s.note)) : null,
    d.paid ? h('p', {}, T(d.paid === '1010' ? 'paidCash' : 'paidBank')) : !credit && s.iban ? row('bank', [s.bankName, s.iban.replace(/(.{4})(?=.)/g, '$1 ')].filter(Boolean).join(', ')) : null, d.coupon ? row('coupon', d.coupon) : null,
    quote ? null : h('div', { class: 'sign' }, h('span', {}, T('signS')), h('span', {}, T('signB'))), h('p', { class: 'small dip' }, T(quote ? 'notInvoice' : 'notFiscal')));
}
