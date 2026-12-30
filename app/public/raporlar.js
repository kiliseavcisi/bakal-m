// Defter, hesap planı, mizan, ekstre, kâr/zarar, bilanço, arşiv.
import { h, clear, call, keyed, state, company, go, reload, day, today, monthName, lastDay, num, euro, money, fmt, msg, pill, empty, field, inp, sel, amount, table, td, n, btn, toast, dialog, voidDialog, head, save } from '/ui.js';
import { viewer } from '/inceleme.js';
import { mapping } from '/firmalar.js';
import { fileToBase64 } from '/dom.js';

const TYPES = { asset: 'Varlık', liability: 'Borç (yükümlülük)', equity: 'Özkaynak', income: 'Gelir', expense: 'Gider' };
const SRC = { purchase_invoice: 'Alış', sale: 'Satış', payment: 'Ödeme', manual: 'Elle fiş', opening: 'Açılış', reversal: 'İptal', payroll: 'Bordro', payroll_payment: 'Bordro ödemesi', depreciation: 'Amortisman', asset_disposal: 'Demirbaş çıkışı', bank: 'Banka' };
const tabs = (c, base, cur, list) => h('nav', { class: 'tabs', 'aria-label': 'Bölüm' }, list.map(([k, t]) => h('a', { href: `#/f/${c.id}/${base}${k ? '/' + k : ''}`, 'aria-current': cur === k ? 'page' : false }, t)));

export async function ledgerView(body, tab = '', arg) {
  const c = company(); const accs = async () => (await call('GET', `/api/companies/${c.id}/accounts`)).accounts;
  body.append(head('Defter', c.name, tab === 'mizan' ? [btn('Yazdır', async () => print(), 'sec'), btn('CSV indir', async () => save(`/api/companies/${c.id}/reports/trial-balance.csv`, 'mizan.csv'), 'sec')] : tab === '' ? btn('Elle fiş gir', async () => manualDialog(c, await accs())) : null), tabs(c, 'defter', tab === 'ekstre' ? 'mizan' : tab, [['', 'Fişler'], ['mizan', 'Mizan'], ['hesaplar', 'Hesap planı'], ['acilis', 'Açılış']]));
  if (tab === 'mizan') {
    const [tb, integ, list] = await Promise.all([call('GET', `/api/companies/${c.id}/reports/trial-balance`), call('GET', `/api/companies/${c.id}/integrity`), accs()]); const id = Object.fromEntries(list.map((a) => [a.code, a.id])); const good = integ.ledger.ok && integ.audit.ok && tb.balanced;
    body.append(msg(good ? 'ok' : 'err', good ? 'Defter dengeli ve kayıt zinciri sağlam.' : 'Defterde sorun var. ' + [...integ.ledger.problems, integ.audit.ok ? null : `kayıt zinciri ${integ.audit.brokenAt}. olayda bozuk`, tb.balanced ? null : 'borç ve alacak eşit değil'].filter(Boolean).join('; ') + '. Yeni kayıt girmeyin, yedekten geri yükleyin.'),
      tb.rows.length ? table(['Hesap', 'Ad', '>Borç', '>Alacak', '>Bakiye'], [...tb.rows.map((r) => h('tr', { class: 'go', onclick: () => go(`#/f/${c.id}/defter/ekstre/${id[r.code]}`) }, td(r.code), h('td', {}, h('a', { href: `#/f/${c.id}/defter/ekstre/${id[r.code]}` }, r.name)), n(r.debit), n(r.credit), n(r.balance))), h('tr', { class: 'total' }, td(''), td('Toplam'), n(tb.totalDebit), n(tb.totalCredit), td(''))]) : empty('Henüz kayıt yok')); return;
  }
  if (tab === 'ekstre') {
    const from = inp({ type: 'date', value: today().slice(0, 4) + '-01-01' }), to = inp({ type: 'date', value: today() }); const box = h('div');
    const draw = async () => { const r = await call('GET', `/api/companies/${c.id}/accounts/${arg}/statement?from=${from.value}&to=${to.value}`); clear(box); box.append(h('h2', {}, `${r.account.code} ${r.account.name}`), table(['Tarih', 'Fiş', 'Açıklama', '>Borç', '>Alacak', '>Bakiye'], [h('tr', {}, td(''), td(''), td('Devir', 'mut'), td(''), td(''), n(r.opening)), ...r.rows.map((x) => h('tr', {}, td(day(x.date)), td(x.no), td(x.description), td(x.debit ? num(x.debit) : '', 'num'), td(x.credit ? num(x.credit) : '', 'num'), n(x.balance))), h('tr', { class: 'total' }, td(''), td(''), td('Kapanış'), td(''), td(''), n(r.closing))]), r.truncated ? msg('warn', 'İlk 2.000 satır gösteriliyor; tarih aralığını daraltın. Kapanış tutarı bu satırlara göredir.') : ''); };
    body.append(h('div', { class: 'row noprint' }, field('Başlangıç', from, 's'), field('Bitiş', to, 's'), btn('Göster', draw), btn('Yazdır', async () => print(), 'sec')), box); return draw();
  }
  if (tab === 'hesaplar') return accountsTab(body, c, await accs());
  if (tab === 'acilis') return openingTab(body, c);
  const box = h('div'); let off = 0; const more = btn('Daha eski fişler', async () => load(), 'sec');
  const load = async () => {
    const { entries } = await call('GET', `/api/companies/${c.id}/entries?offset=${off}`); if (!off && !entries.length) { box.append(empty('Henüz fiş yok', 'Onayladığınız her fatura burada fişe dönüşür.')); more.hidden = true; return; } off += entries.length; more.hidden = entries.length < 50;
    box.append(...entries.map((e) => h('details', { class: 'fis', style: 'border-bottom:1px solid var(--line);padding:9px 2px' }, h('summary', { style: 'cursor:pointer;display:flex;gap:14px;align-items:center' }, h('span', { class: 'mut', style: 'width:74px' }, `${e.fiscalYear}/${e.entryNo}`), h('span', { class: 'mut', style: 'width:104px' }, day(e.date)), h('b', { style: 'flex:1;font-weight:560' + (e.reversedBy ? ';text-decoration:line-through' : '') }, e.description), pill(e.reversedBy ? 'err' : '', e.reversedBy ? 'İptal edildi' : SRC[e.sourceType] ?? e.sourceType), h('span', { style: 'width:110px;text-align:right;font-variant-numeric:tabular-nums' }, num(e.total))),
      table(['Hesap', '>Borç', '>Alacak'], e.lines.map((l) => h('tr', {}, td(`${l.code} ${l.name}`), td(l.debit ? num(l.debit) : '', 'num'), td(l.credit ? num(l.credit) : '', 'num')))), !e.reversedBy && !e.reverses ? btn('Bu fişi iptal et', async () => voidDialog(c.id, e.id, 'Fiş', reload), 'link') : '')));
  };
  body.append(box, h('div', { class: 'row' }, more)); return load();
}
function manualDialog(c, accounts) {
  dialog('Elle fiş', (close) => {
    const post = keyed(); const date = inp({ type: 'date', value: today(), max: today() }), desc = inp({ maxlength: 200, placeholder: 'ör. Aralık maaş ödemesi' }); const L = []; const tb = h('tbody'); const s = h('div', { class: 'sum' }); const opts = [['', 'Hesap seçin'], ...accounts.filter((a) => a.type !== 'unclassified').map((a) => [a.code, `${a.code} ${a.name}`])];
    const calc = () => { let d = 0, k = 0; for (const l of L) { d += money(l.d.value || '0') ?? 0; k += money(l.k.value || '0') ?? 0; } clear(s); s.append(h('div', {}, h('span', {}, 'Borç'), fmt(d)), h('div', {}, h('span', {}, 'Alacak'), fmt(k)), d === k && d > 0 ? pill('ok', 'Eşit') : pill('warn', `Fark ${fmt(Math.abs(d - k))}`)); };
    const add = () => { const l = { a: sel(opts, '', { 'aria-label': 'Hesap' }), d: amount({ 'aria-label': 'Borç' }), k: amount({ 'aria-label': 'Alacak' }) }; L.push(l); tb.append(h('tr', {}, h('td', {}, l.a), h('td', { class: 'n' }, l.d), h('td', { class: 'n' }, l.k))); }; add(); add(); calc();
    return { noEnter: true, body: h('div', { oninput: calc }, h('p', { class: 'small' }, 'Maaş, banka masrafı, KDV ödemesi gibi faturası olmayan işler için.'), h('div', { class: 'g2' }, field('Tarih', date), field('Açıklama', desc)), h('table', { class: 'lines', style: 'margin-top:12px' }, h('thead', {}, h('tr', {}, h('th', {}, 'Hesap'), h('th', {}, 'Borç'), h('th', {}, 'Alacak'))), tb), btn('Satır ekle', async () => add(), 'link'), s), ok: 'Kaydet',
      onOk: async () => { const r = await post('POST', `/api/companies/${c.id}/entries`, { date: date.value, description: desc.value, lines: L.filter((l) => l.a.value || l.d.value || l.k.value).map((l) => ({ code: l.a.value, debit: l.d.value, credit: l.k.value })) }); close(); toast(`Fiş kaydedildi. No ${r.entryNo}.`); reload(); } };
  }, 'big');
}
function accountsTab(body, c, accounts) {
  const code = inp({ inputmode: 'numeric', maxlength: 20 }), name = inp({ maxlength: 200 }), type = sel(Object.entries(TYPES), 'expense'); const out = h('div'); const open = accounts.filter((a) => a.type === 'unclassified').length;
  body.append(h('p', { class: 'small' }, 'Kosova\'da zorunlu tek bir hesap planı yoktur; büronuzun kullandığı hesapları ekleyebilirsiniz.'), open ? msg('warn', `${open} hesabın türü belli değil. Türü seçilmeden kâr/zarar ve bilanço eksik kalır.`) : '',
    table(['Kod', 'Ad', 'Tür'], accounts.map((a) => { if (a.type !== 'unclassified') return h('tr', {}, td(a.code), td(a.name), td(TYPES[a.type], 'mut')); const s = sel(Object.entries(TYPES), 'asset', { 'aria-label': `${a.code} türü`, style: 'width:150px' }); return h('tr', {}, td(a.code), td(a.name), h('td', {}, s, ' ', btn('Kaydet', async () => { await call('POST', `/api/companies/${c.id}/accounts/${a.id}/classify`, { type: s.value }); reload(); }, 'sec'))); })),
    h('h2', {}, 'Hesap ekle'), h('div', { class: 'row' }, field('Kod', code, 's'), field('Ad', name, 'w'), field('Tür', type), btn('Ekle', async () => { await call('POST', `/api/companies/${c.id}/accounts`, { code: code.value, name: name.value, type: type.value }); toast('Hesap eklendi.'); reload(); }, '', out)), out);
}
function openingTab(body, c) {
  const out = h('div'); const file = h('input', { type: 'file', accept: '.csv,.xlsx,.txt' }), date = inp({ type: 'date', value: today().slice(0, 4) + '-01-01' }), ctl = amount({ placeholder: 'isteğe bağlı' }), f2 = sel([['eu', '1.234,56'], ['us', '1,234.56'], ['auto', 'Kendiliğinden anla']], 'eu');
  const run = async (map, apply) => {
    clear(out); const f = file.files[0]; if (!f) throw new Error('Dosya seçin'); const cur = { filename: f.name, contentBase64: await fileToBase64(f), cutoffDate: date.value, moneyFormat: f2.value, controlTotal: ctl.value || null };
    if (apply) { const a = await call('POST', `/api/companies/${c.id}/opening/apply`, { ...cur, mapping: map }); toast(`Açılış fişi yazıldı. ${a.accountsCreated} yeni hesap açıldı.`); go(`#/f/${c.id}/defter/mizan`); return; }
    const r = await call('POST', `/api/companies/${c.id}/opening/preview`, { ...cur, mapping: map }); if (!r.preview) { out.append(mapping(r, (m) => run(m, false))); return; }
    const p = r.preview; const e2 = h('div'); out.append(msg(p.canApply ? 'ok' : 'err', `Borç ${fmt(p.totalDebit)}, alacak ${fmt(p.totalCredit)}, fark ${fmt(p.difference)}. Hatalı satır: ${p.errorCount}.` + (p.controlOk === false ? ' Kontrol toplamı tutmuyor.' : '')), ...p.warnings.map((w) => msg('warn', w)), table(['>Satır', 'Kod', 'Ad', '>Borç', '>Alacak', 'Hata'], p.rows.slice(0, 300).map((x) => h('tr', {}, td(x.rowNo, 'num'), td(x.code), td(x.name), n(x.debit), n(x.credit), td(x.errors.join('; '))))), p.canApply ? h('div', { class: 'row' }, btn('Açılış fişini yaz', async () => run(r.mapping, true), '', e2)) : '', e2);
  };
  body.append(h('p', {}, 'Firmanın eski programdaki mizanını bir kez aktarın. Borç ve alacak toplamı eşit değilse hiçbir şey yazılmaz.'), h('div', { class: 'row' }, field('Excel veya CSV (hesap kodu, ad, borç, alacak)', file, 'w'), field('Hangi tarih itibarıyla', date, 's'), field('Sayı yazımı', f2, 's'), field('Kontrol toplamı', ctl, 's'), btn('Önizle', async () => run(undefined, false), '', out)), out);
}

export async function reportsView(body, tab = '') {
  const c = company(); const y = today().slice(0, 4); const box = h('div'); const from = inp({ type: 'date', value: y + '-01-01' }), to = inp({ type: 'date', value: today() }); const title = tab === '' ? 'Kâr ve zarar' : 'Bilanço';
  const lines = (t, l, tl, tv) => [h('tr', {}, h('td', { colspan: 3 }, h('b', {}, t))), ...(l.length ? l.map((x) => h('tr', {}, td(x.code, 'mut'), td(x.name), n(x.amount))) : [h('tr', {}, td(''), td('Kayıt yok', 'mut'), td(''))]), h('tr', { class: 'total' }, td(''), td(tl), n(tv))];
  const draw = async () => {
    if (tab === '') { const r = await call('GET', `/api/companies/${c.id}/reports/profit-loss?from=${from.value}&to=${to.value}`); clear(box);
      box.append(h('div', { class: 'strip' }, [['Gelir', r.totalIncome], ['Gider', r.totalExpense], [r.result >= 0 ? 'Kâr' : 'Zarar', Math.abs(r.result)]].map(([l, v]) => h('div', {}, h('span', {}, l), h('b', {}, euro(v))))), r.unclassified ? msg('warn', `${r.unclassified} hesabın türü seçilmediği için rapor eksik. Defter, Hesap planı bölümünden seçin.`) : '', table(['Hesap', 'Ad', '>Tutar'], [...lines('Gelirler', r.income, 'Toplam gelir', r.totalIncome), ...lines('Giderler', r.expense, 'Toplam gider', r.totalExpense), h('tr', { class: 'total' }, td(''), td(r.result >= 0 ? 'Kâr' : 'Zarar'), n(r.result))])); }
    else { const r = await call('GET', `/api/companies/${c.id}/reports/balance-sheet?asOf=${to.value}`); clear(box);
      box.append(r.unclassified.length ? msg('warn', 'Türü seçilmemiş hesap var, bilanço eksik: ' + r.unclassified.map((x) => x.code).join(', ')) : msg(r.balanced ? 'ok' : 'err', r.balanced ? 'Varlıklar ile kaynaklar eşit.' : 'Varlıklar ile kaynaklar eşit değil; defteri kontrol edin.'), h('div', { class: 'cols' }, table(['Hesap', 'Ad', '>Tutar'], lines('Varlıklar', r.assets, 'Toplam varlık', r.totalAssets)), table(['Hesap', 'Ad', '>Tutar'], [...lines('Borçlar', r.liabilities, 'Toplam borç', r.liabilities.reduce((s, x) => s + x.amount, 0)), ...lines('Özkaynak', [...r.equity, { code: '', name: 'Dönem sonucu', amount: r.result }], 'Toplam özkaynak', r.equity.reduce((s, x) => s + x.amount, 0) + r.result), h('tr', { class: 'total' }, td(''), td('Toplam kaynak'), n(r.totalLiabEquity))]))); }
  };
  const preset = (a, b, t) => btn(t, async () => { from.value = a; to.value = b; await draw(); }, 'link'); const p = state.period;
  body.append(head('Raporlar', c.name, btn('Yazdır', async () => print(), 'sec'), tab === '' ? btn('CSV indir', async () => save(`/api/companies/${c.id}/reports/profit-loss.csv?from=${from.value}&to=${to.value}`, `kar-zarar-${from.value}_${to.value}.csv`), 'sec') : null), tabs(c, 'raporlar', tab, [['', 'Kâr ve zarar'], ['bilanco', 'Bilanço']]), h('h2', { class: 'printonly' }, title),
    h('div', { class: 'row' }, tab === '' ? field('Başlangıç', from, 's') : null, field(tab === '' ? 'Bitiş' : 'Tarih', to, 's'), btn('Göster', draw), tab === '' ? [preset(p + '-01', lastDay(p), monthName(p)), preset(y + '-01-01', today(), 'Bu yıl'), preset(`${y - 1}-01-01`, `${y - 1}-12-31`, 'Geçen yıl')] : null), box); return draw();
}

export async function archiveView(body) {
  const c = company(); const y = today().slice(0, 4); const from = inp({ type: 'date', value: y + '-01-01' }), to = inp({ type: 'date', value: today() }), q = inp({ type: 'search' }), min = amount(), max = amount(); const res = h('div'), out = h('div'); let off = 0;
  const load = async (reset) => {
    if (reset) { off = 0; clear(res); } const r = await call('GET', `/api/companies/${c.id}/archive?` + new URLSearchParams({ from: from.value, to: to.value, q: q.value, min: min.value, max: max.value, limit: 50, offset: off })); off += r.rows.length; res.querySelector('.more')?.remove(); if (!r.total) { res.append(empty('Fatura bulunamadı', 'Tarih aralığını genişletin ya da aramayı değiştirin.')); return; }
    res.append(table(['Satıcı', 'Tarih', 'No', '>Toplam', 'Belge', ''], r.rows.map((x) => h('tr', { class: x.void ? 'void' : '' }, td(x.supplier), td(day(x.date), 'mut'), td(x.invoiceNo, 'mut'), n(x.totalCents), h('td', { class: 'keep' }, x.documentId ? pill('ok', 'Var') : pill('warn', 'Yok')), h('td', { class: 'act' }, x.void ? pill('', 'İptal') : null, x.documentId ? btn('Aç', async () => open(x), 'sec') : '')))), h('p', { class: 'small more' }, `${r.total} faturadan ${off} tanesi gösteriliyor. `, off < r.total ? btn('Devamı', async () => load(false), 'link') : ''));
  };
  const open = (x) => dialog(x.supplier, () => ({ body: h('div', {}, h('p', { class: 'small' }, `${day(x.date)}, ${euro(x.totalCents)}. Belge ilk yüklendiği haliyle saklanıyor. `, btn('Orijinali indir', async () => save(`/api/companies/${c.id}/invoices/${x.invoiceId}/document`, `fatura-${x.invoiceId}.${(x.mime ?? '').split('/')[1] ?? 'bin'}`), 'link')), h('div', { style: 'height:62vh;display:grid' }, viewer(() => call('GET', `/api/companies/${c.id}/invoices/${x.invoiceId}/document`), x.mime))) }), 'big');
  body.append(head('Arşiv', 'Onaylanan her faturanın aslı değişmeden saklanır. Vergi idaresi isterse paket olarak verirsiniz.', btn('İbraz paketi indir (ZIP)', async () => { const r = await save(`/api/companies/${c.id}/archive/package?from=${from.value}&to=${to.value}`, `ibraz-${from.value}_${to.value}.zip`); out.append(r.headers.get('X-Package-Complete') === 'true' ? msg('ok', 'Paket tam olarak indirildi.') : msg('warn', `Paket eksik: ${r.headers.get('X-Package-Problems')} faturanın belgesi yok. Ayrıntı paketteki EKSIK.txt dosyasında.`)); }, 'sec', out)),
    h('div', { class: 'row' }, field('Satıcı, fatura no veya NUI', q, 'w'), field('Başlangıç', from, 's'), field('Bitiş', to, 's'), field('En az €', min, 's'), field('En çok €', max, 's'), btn('Ara', async () => load(true), '', out)), out, res);
  q.addEventListener('keydown', (e) => { if (e.key === 'Enter') void load(true).catch((x) => toast(x.message)); }); return load(true);
}
