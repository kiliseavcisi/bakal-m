// Alış ve satış, ödemeler, KDV beyanı ve ay kapanışı (docs/GELISTIRME_V2.md §2B-2G).
import { h, clear, call, keyed, state, company, go, reload, day, today, monthName, lastDay, num, euro, money, fmt, msg, pill, empty, field, inp, sel, amount, table, td, n, btn, toast, dialog, voidDialog, monthPicker, head, save, icon, RULE } from '/ui.js';
import { invoiceForm, toForm, viewer, PAY } from '/inceleme.js';

const ZERO = [['', 'Neden %0? Seçin'], ['9', 'İndirim hakkı olmayan muaf satış'], ['10a', 'Yurt dışına hizmet'], ['10b', 'Ters yükümlülük (yurt içi)'], ['10c', 'İndirim hakkı olan muaf satış'], ['11', 'İhracat']];
const dflt = () => { const t = today(); return state.period === t.slice(0, 7) ? t : state.period < t.slice(0, 7) ? lastDay(state.period) : t; };

export async function tradeView(body, tab = '') {
  const c = company(); const p = state.period; const acts = { '': btn('Alış gir', async () => go(`#/f/${c.id}/alis-yeni`)), satis: [btn('Günlük satış gir', async () => saleDialog(c, 'daily'), 'sec'), btn('Satış faturası gir', async () => saleDialog(c, 'invoice'))], odeme: null };
  body.append(head('Alış ve satış', c.name, tab === 'odeme' ? null : monthPicker(reload), acts[tab]), h('nav', { class: 'tabs', 'aria-label': 'Bölüm' }, [['', 'Alışlar'], ['satis', 'Satışlar'], ['odeme', 'Borç, alacak ve ödemeler']].map(([k, t]) => h('a', { href: `#/f/${c.id}/ticaret${k ? '/' + k : ''}`, 'aria-current': tab === k ? 'page' : false }, t))));
  if (tab === 'odeme') return balances(body, c);
  const rows = tab === '' ? (await call('GET', `/api/companies/${c.id}/invoices?period=${p}`)).invoices : (await call('GET', `/api/companies/${c.id}/sales?period=${p}`)).sales; const live = rows.filter((r) => !r.void); const tot = (k) => live.reduce((s, r) => s + r[k], 0);
  if (!rows.length) return body.append(empty(tab === '' ? `${monthName(p)} için alış yok` : `${monthName(p)} için satış yok`, tab === '' ? 'Onaylanan faturalar burada listelenir.' : 'Kasa Z raporunu "Günlük satış" ile, kesilen faturayı "Satış faturası" ile girin.'));
  const KIND = { credit_note: 'İade', daily: 'Günlük satış', invoice: '' };
  const total = h('tr', { class: 'total' }, td(`${live.length} kayıt`), td(''), td(''), ...(tab === '' ? [td('')] : []), n(tot('net')), n(tot('vat')), n(tot('total')), td(''));
  body.append(table([tab === '' ? 'Satıcı' : 'Müşteri', 'Tarih', 'No', ...(tab === '' ? ['KDV kararı'] : []), '>KDV\'siz', '>KDV', '>Toplam', ''], [...rows.map((r) => h('tr', { class: r.void ? 'void' : '' }, h('td', {}, h('b', {}, r.party || KIND[r.kind]), r.party && KIND[r.kind] ? h('div', { class: 'small' }, KIND[r.kind]) : ''), td(day(r.date), 'mut'), td(r.no || '', 'mut'),
    tab === '' ? h('td', {}, r.void ? '' : r.rule === 'suspect' ? btn('Karar ver', async () => ruleDialog(c, r), 'sec') : btn(RULE[r.rule], async () => ruleDialog(c, r), 'link')) : null, n(r.net), n(r.vat), n(r.total),
    h('td', { class: 'act' }, r.void ? pill('', 'İptal') : [r.documentId ? btn('Belge', async () => docDialog(c, r), 'link') : null, btn('İptal et', async () => voidDialog(c.id, r.entryId, tab === '' ? 'Alış' : 'Satış', (x) => (x.documentId ? go(`#/f/${c.id}/belge/${x.documentId}`) : reload())), 'link')]))), total]));
  if (tab === '') body.append(h('p', { class: 'small' }, 'Yanlış girilen faturayı iptal edin; belgesi varsa form eski değerlerle yeniden açılır, düzeltip onaylarsınız.'));
}
const docDialog = (c, r) => dialog(r.party, () => ({ body: h('div', { style: 'height:70vh;display:flex;flex-direction:column' }, Object.assign(viewer(() => call('GET', `/api/companies/${c.id}/invoices/${r.id}/document`), r.mime ?? 'image/*'), { style: 'flex:1' })) }), 'big');
function ruleDialog(c, r) {
  dialog('Bu faturanın KDV\'si indirilsin mi?', (close) => {
    const opts = [['deductible', 'KDV indirilir'], ['none', 'KDV indirilmez'], ['car50', 'Araç, yarısı indirilir']].map(([v, t]) => { const i = h('input', { type: 'radio', name: 'karar', value: v, checked: r.rule === v }); return [i, h('label', { class: 'opt' }, i, t)]; });
    return { body: h('div', {}, h('p', { class: 'mut' }, `${r.party}, ${day(r.date)}, KDV ${euro(r.vat)}`), opts.map((x) => x[1]), h('p', { class: 'small' }, 'Karar değişince eski fiş ters çevrilir, yenisi yazılır.')), ok: 'Kaydet',
      onOk: async () => { const v = opts.find(([i]) => i.checked)?.[0].value; if (!v) throw new Error('Bir seçenek işaretleyin'); await call('POST', `/api/companies/${c.id}/invoices/${r.id}/vat-rule`, { rule: v }); close(); toast('Karar kaydedildi.'); reload(); } };
  });
}
export async function newPurchaseView(body) {
  const c = company(); body.append(head('Belgesiz alış', c.name + ' · Elinizde fotoğraf varsa Belgeler\'den yükleyin; belgesiz fatura ibrazda eksik görünür.', btn('‹ Geri', async () => go(`#/f/${c.id}/ticaret`), 'sec')), h('div', { class: 'desk solo' }, await invoiceForm(c, { onDone: () => go(`#/f/${c.id}/ticaret`) })));
}

function saleDialog(c, kind0) {
  const daily = kind0 === 'daily';
  dialog(daily ? 'Günlük satış (Z raporu)' : 'Satış faturası', (close, out) => {
    const post = keyed(); const kind = sel([['invoice', 'Fatura'], ['credit_note', 'İade']], 'invoice'); const name = inp({ maxlength: 200 }), tax = inp({ maxlength: 40 }), no = inp({ maxlength: 40 }), date = inp({ type: 'date', value: dflt(), max: today() });
    const mode = sel([['net', 'KDV\'siz yazıyorum'], ['gross', 'KDV dahil yazıyorum']], daily ? 'gross' : 'net'); const pay = sel(daily ? [['1010', 'Kasaya girdi'], ['1020', 'Bankaya (POS) girdi']] : [['', 'Tahsil edilmedi'], ['1010', 'Kasaya girdi'], ['1020', 'Bankaya girdi']], daily ? '1010' : '');
    const ack = h('input', { type: 'checkbox' }); const ackBox = h('label', { class: 'opt', hidden: true }, ack, 'Kontrol ettim, bu ayrı bir satış'); const L = []; const tb = h('tbody'); const sum = h('div', { class: 'sum' });
    const calc = () => { let nn = 0, v = 0, ok = true; for (const l of L) { if (daily && !l.a.value.trim()) continue; const a = money(l.a.value); if (a === null) { ok = false; continue; } const r = Number(l.p.value); const w = mode.value === 'gross' ? Math.round((a * r) / (100 + r)) : Math.round((a * r) / 100); v += w; nn += mode.value === 'gross' ? a - w : a; } for (const l of L) l.z.hidden = Number(l.p.value) !== 0 || (daily && !l.a.value.trim()); clear(sum); if (ok) sum.append(h('div', {}, h('span', {}, 'KDV\'siz'), fmt(nn)), h('div', {}, h('span', {}, 'KDV'), fmt(v)), h('div', {}, h('span', {}, 'Toplam'), h('b', {}, fmt(nn + v)))); };
    const add = (p) => { const l = { d: inp({ placeholder: 'Açıklama', 'aria-label': 'Açıklama', value: daily ? `%${p} satışlar` : '' }), a: amount({ 'aria-label': `Tutar %${p}` }), p: sel([[18, '%18'], [8, '%8'], [0, '%0']], p, { 'aria-label': 'KDV oranı' }), z: sel(ZERO, '', { 'aria-label': '%0 nedeni', hidden: true }) }; L.push(l); tb.append(h('tr', {}, h('td', {}, l.d, l.z), h('td', { class: 'n' }, l.a), h('td', { class: 'p' }, l.p))); };
    for (const p of daily ? [18, 8, 0] : [18]) add(p); const box = h('div', { oninput: calc }, h('div', { class: 'g2' }, daily ? null : [field('Müşteri', name, 'full'), field('Müşterinin vergi/NUI numarası', tax), field('Belge türü', kind)], field(daily ? 'Z raporu numarası' : 'Fatura numarası', no), field('Tarih', date), field('Tutarlar', mode), field('Tahsilat', pay)), h('table', { class: 'lines', style: 'margin-top:12px' }, tb), daily ? null : btn('Kalem ekle', async () => { add(18); }, 'link'), sum, ackBox); calc();
    return { body: box, ok: 'Kaydet', noEnter: true, onOk: async () => {
      const lines = L.filter((l) => !daily || l.a.value.trim()).map((l) => ({ description: l.d.value, amount: l.a.value, vatPercent: Number(l.p.value), zeroBox: Number(l.p.value) === 0 ? l.z.value : '' }));
      try { const r = await post('POST', `/api/companies/${c.id}/sales`, { kind: daily ? 'daily' : kind.value, customerName: name.value, customerTaxId: tax.value, docNo: no.value, date: date.value, priceMode: mode.value, moneyFormat: 'auto', lines, paidAccountCode: pay.value, acknowledgePossibleDuplicate: ack.checked }); close(); toast(`Satış kaydedildi. Fiş no ${r.entryNo}.`, async () => { await call('POST', `/api/companies/${c.id}/entries/${r.entryId}/void`, { reason: 'Kayıt hemen geri alındı' }); reload(); }); state.period = date.value.slice(0, 7); reload(); }
      catch (e) { if (e.detail?.code === 'POSSIBLE_DUPLICATE') ackBox.hidden = false; throw e; } } };
  }, 'big');
}

async function balances(body, c) {
  const b = await call('GET', `/api/companies/${c.id}/balances`); const sum = (l) => l.reduce((s, x) => s + x.balance, 0);
  const part = (dir, title, list, act, none) => h('section', {}, h('h2', {}, title, h('span', { class: 'mut' }, `  ${euro(sum(list))}`)), list.length ? table([dir === 'out' ? 'Satıcı' : 'Müşteri', '>30 güne kadar', '>31-60', '>61-90', '>90 üstü', '>Bakiye', ''], list.map((p) => h('tr', {}, h('td', {}, h('b', {}, p.name), p.balance < 0 ? h('div', { class: 'small' }, 'Avans / fazla ödeme') : ''), ...p.aging.map((x) => td(x ? num(x) : '', 'num')), n(p.balance), h('td', { class: 'act' }, btn(act, async () => payDialog(c, dir, p), 'sec'))))) : empty(none));
  body.append(part('out', 'Satıcılara borç', b.suppliers.filter((x) => x.balance), 'Ödeme gir', 'Satıcılara borç yok'), part('in', 'Müşterilerden alacak', b.customers.filter((x) => x.balance), 'Tahsilat gir', 'Müşterilerden alacak yok'), h('h2', {}, 'Son ödeme ve tahsilatlar'),
    b.payments.length ? table(['Kime / kimden', 'Tarih', 'Tür', 'Not', '>Tutar', ''], b.payments.map((p) => h('tr', { class: p.void ? 'void' : '' }, td(p.party), td(day(p.date), 'mut'), td(p.direction === 'out' ? 'Ödeme' : 'Tahsilat'), td(p.note, 'mut'), n(p.amount), h('td', { class: 'act' }, p.void ? pill('', 'İptal') : btn('İptal et', async () => voidDialog(c.id, p.entryId, 'Ödeme', reload), 'link'))))) : empty('Henüz ödeme yok'));
}
function payDialog(c, dir, p) {
  dialog(dir === 'out' ? 'Satıcıya ödeme' : 'Müşteriden tahsilat', (close) => {
    const post = keyed(); const a = amount({ value: p.balance > 0 ? fmt(p.balance) : '' }), d = inp({ type: 'date', value: today(), max: today() }), acc = sel([['1020', 'Banka'], ['1010', 'Kasa']], '1020'), note = inp({ maxlength: 200 }), ack = h('input', { type: 'checkbox' }); const ab = h('label', { class: 'opt', hidden: true }, ack, 'Fazlası avans olarak kalsın');
    return { body: h('div', {}, h('p', { class: 'mut' }, `${p.name}, bakiye ${euro(p.balance)}`), h('div', { class: 'g2' }, field('Tutar', a), field('Tarih', d), field('Hesap', acc), field('Not', note)), ab), ok: 'Kaydet',
      onOk: async () => { try { const r = await post('POST', `/api/companies/${c.id}/payments`, { direction: dir, partyKey: p.key, date: d.value, amount: a.value, moneyFormat: 'auto', accountCode: acc.value, note: note.value, acknowledgeAdvance: ack.checked }); close(); toast(`Kaydedildi. Kalan ${euro(r.remaining)}.`); reload(); } catch (e) { if (e.detail?.code === 'ADVANCE') ab.hidden = false; throw e; } } };
  });
}

const STEP = { docs: ['Bütün belgeler incelendi', (k) => `${k} belge onay bekliyor`], requests: ['İstenen belgeler geldi', (k) => `${k} belge müşteriden bekleniyor`], vat: ['KDV kararları verildi', (k) => `${k} faturada karar bekliyor`], sales: ['Satışlar girildi', () => 'Bu ay için satış kaydı yok'], lock: ['Ay kilitlendi', () => 'Beyan verildikten sonra kilitleyin'] };
export async function vatView(body) {
  const c = company(); const p = state.period; const { status: s, vat: v } = await call('GET', `/api/companies/${c.id}/status?period=${p}`); const pay = v.payable; const out = h('div');
  const act = { docs: () => btn('Belgelere git', async () => go(`#/f/${c.id}/belgeler`), 'sec'), requests: () => btn('Taleplere git', async () => go(`#/f/${c.id}/talepler`), 'sec'), vat: () => btn('Kararları ver', async () => go(`#/f/${c.id}/ticaret`), 'sec'), sales: () => [btn('Satış gir', async () => go(`#/f/${c.id}/ticaret/satis`), 'sec'), btn('Bu ay satış yok', async () => { await call('POST', `/api/companies/${c.id}/no-sales`, { period: p, noSales: true }); reload(); }, 'link', out)],
    lock: () => btn('Ayı kilitle', async () => { const open = s.steps.filter((x) => !x.done && x.key !== 'lock'); dialog(`${monthName(p)} kilitlensin mi?`, (close) => ({ body: h('div', {}, open.length ? msg('warn', 'Henüz tamamlanmayan işler var: ' + open.map((x) => STEP[x.key][1](x.count)).join(', ') + '.') : '', h('p', {}, 'Kilitli aya kayıt girilemez, iptal yapılamaz. Gerekirse kilidi buradan açarsınız.')), ok: 'Kilitle', onOk: async () => { await call('POST', `/api/companies/${c.id}/periods`, { period: p, locked: true }); close(); toast('Ay kilitlendi.'); reload(); } })); }, 'sec') };
  body.append(head(c.vat ? 'KDV beyanı' : 'Ay kapanışı', `${c.name}, son gün ${day(s.due)}` + (s.locked ? ', ay kilitli.' : s.daysLeft < 0 ? `, ${-s.daysLeft} gün geçti.` : `, ${s.daysLeft} gün kaldı.`), monthPicker(reload), btn('Yazdır', async () => print(), 'sec')));
  if (c.vat) {
    body.append(h('div', { class: 'strip' }, [['Satış KDV\'si', euro(v.outputVat)], ['İndirilecek KDV', euro(v.inputVat)], [pay >= 0 ? 'Ödenecek KDV' : 'Alacak KDV', euro(Math.abs(pay))]].map(([l, x]) => h('div', {}, h('span', {}, l), h('b', {}, x)))));
    if (v.prevCredit) body.append(msg('warn', `Önceki aydan ${euro(v.prevCredit)} KDV alacağı görünüyor. Bu tutar yukarıdan düşülmedi; devri beyanda siz yazarsınız.`));
    if (v.undecided) body.append(msg('warn', `${v.undecided} faturanın KDV kararı verilmedi; kutulara girmedi.`));
    if (v.manualVatEntries) body.append(msg('warn', `KDV hesaplarına dokunan ${v.manualVatEntries} elle fiş var; kutulara yansımaz, beyanda elle dikkate alın.`));
    if (v.exemptReturns) body.append(msg('warn', `${euro(v.exemptReturns)} KDV'siz satış iadesi var; kutusunu beyanda siz yazın.`));
    if (v.rounding) body.append(h('p', { class: 'small' }, `Defterle beyan arasında ${euro(v.rounding)} yuvarlama farkı var.`));
  } else body.append(msg('ok', 'Firma KDV mükellefi değil; bu ekran yalnız ay kapanışını izler.'));
  body.append(h('h2', {}, 'Kapanış adımları'), h('ul', { class: 'steps' }, s.steps.map((x) => h('li', {}, h('span', { class: 'tick' + (x.done ? ' on' : '') }, x.done ? icon('tick') : ''), h('span', {}, h('b', {}, STEP[x.key][0]), x.done ? (x.key === 'sales' && v.noSales ? h('span', { class: 'small' }, '  Bu ay satış yok olarak işaretlendi') : '') : h('span', { class: 'small' }, '  ' + STEP[x.key][1](x.count))), h('span', { class: 'noprint' },
    !x.done ? act[x.key]() : x.key === 'lock' ? btn('Kilidi aç', async () => dialog('Kilit açılsın mı?', (close) => ({ body: h('p', {}, 'Beyan verildiyse, sonradan yapılan değişiklik düzeltme beyanı gerektirebilir.'), ok: 'Kilidi aç', danger: true, onOk: async () => { await call('POST', `/api/companies/${c.id}/periods`, { period: p, locked: false }); close(); reload(); } })), 'link') : x.key === 'sales' && v.noSales && !s.locked ? btn('İşareti kaldır', async () => { await call('POST', `/api/companies/${c.id}/no-sales`, { period: p, noSales: false }); reload(); }, 'link', out) : '')))), out);
  if (!c.vat) return;
  const S = [['9', 'İndirim hakkı olmayan muaf satış'], ['10a', 'Yurt dışına hizmet'], ['10b', 'Ters yükümlülük'], ['10c', 'İndirim hakkı olan muaf satış'], ['11', 'İhracat'], ['12', 'Satış %18, KDV\'siz'], ['14', 'Satış %8, KDV\'siz'], ['16', 'Alış iadesi %18'], ['18', 'Alış iadesi %8'], ['K1', 'KDV %18'], ['K2', 'KDV %8'], ['30', 'Toplam satış KDV\'si']];
  const A = [['31', 'KDV\'siz alış'], ['33', 'KDV\'si indirilmeyen alış'], ['43', 'Alış %18, KDV\'siz'], ['45', 'Alış %8, KDV\'siz'], ['53', 'Satış iadesi %18'], ['55', 'Satış iadesi %8'], ['K1', 'İndirilecek KDV %18'], ['K2', 'İndirilecek KDV %8'], ['67', 'Toplam indirilecek KDV']];
  const boxes = (t, list, src, last) => h('section', {}, h('h2', {}, t), table(['Kutu', 'Açıklama', '>Tutar'], list.map(([k, l]) => h('tr', { class: k === last ? 'total' : '' }, td(k), td(l), n(src[k])))));
  body.append(h('div', { class: 'cols' }, boxes('Satış kutuları', S, v.sales, '30'), boxes('Alış kutuları', A, v.purchases, '67')), h('div', { class: 'row noprint' }, btn('Satış defterini indir (CSV)', async () => save(`/api/companies/${c.id}/reports/sales-book.csv?period=${p}`, `satis-defteri-${p}.csv`), 'sec'), btn('Alış defterini indir (CSV)', async () => save(`/api/companies/${c.id}/reports/vat-book.csv?period=${p}`, `alis-defteri-${p}.csv`), 'sec')),
    h('p', { class: 'small' }, 'Bu özet beyanı doldurmanıza yardım eder, ATK\'ya kendiliğinden gönderilmez. İthalat ve yatırım malı kutuları burada yok, elle eklenir.'));
}
