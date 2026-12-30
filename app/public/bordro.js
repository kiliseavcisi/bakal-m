// Bordro, vergi dairesi dosyaları ve müşteri istekleri (docs/BORDRO_MUKELLEF_ATK_V3.md §2).
import { h, clear, call, keyed, state, company, go, reload, day, today, when, monthName, num, euro, fmt, msg, pill, empty, field, inp, sel, amount, table, td, n, btn, toast, dialog, voidDialog, monthPicker, head, save, icon, plain, lang, t as tt } from '/ui.js';
import { fileToBase64 } from '/dom.js';
import { ASK, slipRows, tr } from '/i18n.js';

const tabs = (c, tab) => h('nav', { class: 'tabs', 'aria-label': 'Bölüm' }, [['', 'Aylık bordro'], ['calisanlar', 'Çalışanlar']].map(([k, t]) => h('a', { href: `#/f/${c.id}/bordro${k ? '/' + k : ''}`, 'aria-current': tab === k ? 'page' : false }, t)));
export async function payrollView(body, tab = '', arg = null) {
  const c = company(); if (tab === 'kagit') return slips(body, c, Number(arg) || null);
  if (tab === 'calisanlar') return staff(body, c);
  const p = state.period; const { payroll: x } = await call('GET', `/api/companies/${c.id}/payroll?period=${p}`);
  if (x) return posted(body, c, x);
  body.append(head('Bordro', c.name, monthPicker(reload)), tabs(c, ''));
  let v; try { v = await call('POST', `/api/companies/${c.id}/payroll/preview`, { period: p, rows: [] }); } catch (e) { return body.append(msg('warn', e.message)); }
  if (!v.lines.length) return body.append(empty(`${monthName(p)} ayında çalışan yok`, 'Önce çalışanları ekleyin; vergi, emeklilik ve net ücret kendiliğinden hesaplanır.'), btn('Çalışanlara git', async () => go(`#/f/${c.id}/bordro/calisanlar`)));
  draft(body, c, p, v);
}
function draft(body, c, p, first) {
  const post = keyed(); const F = [['base', 'Temel brüt'], ['overtimeH', 'Fazla mesai saati'], ['holidayH', 'Hafta sonu ve tatil saati'], ['nightH', 'Gece saati'], ['bonus', 'Ek ödeme'], ['deduction', 'Avans kesintisi']];
  const L = first.lines.map((l) => ({ l, on: h('input', { type: 'checkbox', checked: true, 'aria-label': `Bordroda: ${l.name}` }), net: h('td', { class: 'num' }), note: h('div', { class: 'small' }), i: Object.fromEntries(F.map(([k, t]) => [k, amount({ 'aria-label': `${l.name}: ${t}`, value: k === 'base' ? fmt(l.base) : '', placeholder: k.endsWith('H') ? '0' : '0,00' })])) }));
  const strip = h('div', { class: 'strip' }), warn = h('div'), err = h('div'), out = h('div'); const ack = h('input', { type: 'checkbox' }); const ackBox = h('label', { class: 'opt', hidden: true }, ack, 'Asgari ücretin altındaki tutar doğru, kontrol ettim'); let cur = null, seq = 0, timer = 0;
  const rows = () => L.filter((x) => x.on.checked).map((x) => ({ employeeId: x.l.employeeId, ...Object.fromEntries(F.map(([k]) => [k, x.i[k].value])) }));
  const show = (v) => { cur = v; clear(strip); clear(warn); clear(err); const t = v.totals;
    strip.append(...[['Brüt ücret', t.gross], ['Çalışanlara net', t.net], ['Ücret vergisi', t.tax], ['Emeklilik (iki pay)', t.employeePension + t.employerPension], ['Firmaya maliyeti', t.gross + t.employerPension]].map(([a, b]) => h('div', {}, h('span', {}, a), h('b', {}, euro(b)))));
    warn.append(...v.warnings.map((w) => msg('warn', w))); ackBox.hidden = !v.lines.some((l) => l.belowMin); if (ackBox.hidden) ack.checked = false;
    for (const x of L) { const l = v.lines.find((y) => y.employeeId === x.l.employeeId); x.net.textContent = l ? num(l.net) : ''; x.note.textContent = tt(l ? l.warnings.join('. ') : 'Bu ay bordroda yok'); for (const [k] of F) x.i[k].disabled = !l; } ok.disabled = false; };
  const calc = () => { const my = ++seq; ok.disabled = true; cur = null; clearTimeout(timer); timer = setTimeout(async () => { const r = rows(); if (!r.length) { clear(err); err.append(msg('err', 'Bordroda en az bir çalışan olmalı')); for (const x of L) x.net.textContent = ''; return; }
    try { const v = await call('POST', `/api/companies/${c.id}/payroll/preview`, { period: p, rows: r }); if (my === seq) show(v); } catch (e) { if (my === seq) { clear(err); err.append(msg('err', e.message)); } } }, 350); };
  const ok = btn('Bordroyu kaydet', async () => { if (!cur) return; await post('POST', `/api/companies/${c.id}/payroll`, { period: p, rows: rows(), expectedNet: cur.totals.net, acknowledge: ack.checked }); toast(`${monthName(p)} bordrosu kaydedildi.`); reload(); }, '', out);
  const t = table(['', 'Çalışan', ...F.map(([, x]) => '>' + x), '>Net ücret'], L.map((x) => h('tr', {}, h('td', {}, x.on), h('td', {}, h('b', {}, x.l.name), x.note), ...F.map(([k]) => h('td', { class: 'in' }, x.i[k])), x.net)), { class: 'pay' });
  t.addEventListener('input', calc); body.append(strip, warn, t, err, ackBox, out, h('div', { class: 'row' }, ok, h('span', { class: 'small' }, `Bildirim ve ödeme son günü ${day(first.due)}. Vergi ve emeklilik katkısı kendiliğinden hesaplanır.`))); show(first);
}
function posted(body, c, x) {
  const paid = Object.fromEntries(x.payments.map((q) => [q.kind, q])); const state0 = x.tax + x.employeePension + x.employerPension;
  const pay = (kind, title, total) => dialog(title, (close) => { const post = keyed(); const d = inp({ type: 'date', value: today(), max: today() }), a = sel([['1020', 'Banka'], ['1010', 'Kasa']], '1020');
    return { body: h('div', {}, h('p', {}, `${monthName(x.period)}, toplam ${euro(total)}`), h('div', { class: 'g2' }, field('Ödeme tarihi', d), field('Hesap', a))), ok: 'Ödendi olarak kaydet', onOk: async () => { await post('POST', `/api/companies/${c.id}/payroll/${x.id}/pay`, { kind, date: d.value, accountCode: a.value }); close(); toast('Ödeme kaydedildi.'); reload(); } }; });
  const line = (kind, t, title, total) => h('li', {}, h('span', { class: 'tick' + (paid[kind] ? ' on' : '') }, paid[kind] ? icon('tick') : ''), h('span', {}, h('b', {}, t), h('span', { class: 'small' }, `  ${euro(total)}` + (paid[kind] ? `, ${day(paid[kind].date)} ödendi` : ''))), h('span', { class: 'noprint' }, paid[kind] ? btn('Ödemeyi iptal et', async () => voidDialog(c.id, paid[kind].entryId, 'Ödeme', reload), 'link') : total ? btn('Ödeme gir', async () => pay(kind, title, total), 'sec') : ''));
  body.append(head('Bordro', c.name, monthPicker(reload), btn('Bordro kâğıtları', async () => go(`#/f/${c.id}/bordro/kagit`)), btn('Vergi dosyası', async () => go(`#/f/${c.id}/vergi`), 'sec')), tabs(c, ''),
    h('div', { class: 'strip' }, [['Brüt ücret', x.gross], ['Çalışanlara net', x.net], ['Ücret vergisi', x.tax], ['Emeklilik (iki pay)', x.employeePension + x.employerPension], ['Firmaya maliyeti', x.gross + x.employerPension]].map(([a, b]) => h('div', {}, h('span', {}, a), h('b', {}, euro(b))))),
    table(['Çalışan', '>Brüt', '>Emeklilik kesintisi', '>Vergi', '>Avans kesintisi', '>Net', '>İşveren payı', ''], x.lines.map((l) => h('tr', {}, h('td', {}, h('b', {}, `${l.firstName} ${l.lastName}`), l.primary ? '' : h('div', { class: 'small' }, 'İkinci iş')), n(l.gross), n(l.employeePension), n(l.tax), n(l.deduction), n(l.net), n(l.employerPension), h('td', { class: 'act' }, btn('Kâğıt', async () => go(`#/f/${c.id}/bordro/kagit/${l.id}`), 'link'))))),
    h('h2', {}, 'Ödemeler'), h('ul', { class: 'steps' }, line('net', 'Maaşlar', 'Maaş ödemesi', x.net), line('state', 'Ücret vergisi ve emeklilik katkısı', 'Vergi ve katkı ödemesi', state0)),
    h('p', { class: 'small' }, 'Bordroda yanlış varsa iptal edip yeniden hazırlayın. Ödemesi girilmişse önce ödeme iptal edilir.'), btn('Bordroyu iptal et', async () => voidDialog(c.id, x.entryId, 'Bordro', reload), 'danger'));
}
async function slips(body, c, only) {
  const p = state.period; const { payroll: x } = await call('GET', `/api/companies/${c.id}/payroll?period=${p}`); const back = btn('‹ Bordro', async () => go(`#/f/${c.id}/bordro`), 'sec'); const L = x?.lines.filter((l) => !only || l.id === only) ?? [];
  body.append(head('Bordro kâğıdı', `${monthName(p)}, Arnavutça ve Türkçe`, back, L.length ? btn(L.length > 1 ? `${L.length} kâğıdı yazdır` : 'Yazdır', async () => print()) : null)); if (!L.length) return body.append(empty('Bu ay için bordro yok'));
  body.append(...L.map((l) => h('section', { class: 'slip' }, h('div', { class: 'sliphead' }, h('div', {}, h('b', {}, c.name), h('div', {}, c.taxId ? `NUI ${c.taxId}` : '')), h('div', {}, h('b', {}, 'Fletëpagesa / Bordro'), h('div', {}, `${p.slice(5)}.${p.slice(0, 4)}`))), h('p', {}, h('b', {}, `${l.firstName} ${l.lastName}`), `  ${l.personalNo}`),
    h('table', {}, h('tbody', {}, slipRows(l).map(([t, a, k]) => h('tr', { class: k === 't' ? 'total' : '' }, h('td', {}, plain(tr('sq', t)), h('span', { class: 'mut' }, plain(`  ${t}`))), n(a))))), h('div', { class: 'sign' }, h('span', {}, 'Punëdhënësi / İşveren'), h('span', {}, 'Punëtori / Çalışan')))));
}

async function staff(body, c) {
  const { employees: E } = await call('GET', `/api/companies/${c.id}/employees`);
  body.append(head('Bordro', c.name, btn('Çalışan ekle', async () => staffDialog(c, null))), tabs(c, 'calisanlar'), E.length ? table(['Çalışan', 'Kişisel no', 'İşe giriş', '>Aylık brüt', 'Durum', ''], E.map((e) => h('tr', {}, h('td', {}, h('b', {}, `${e.firstName} ${e.lastName}`)), td(e.personalNo, 'mut'), td(day(e.startDate), 'mut'), n(e.grossCents), h('td', {}, e.endDate ? pill('', `${day(e.endDate)} ayrıldı`) : pill('ok', 'Çalışıyor')), h('td', { class: 'act' }, btn('Düzenle', async () => staffDialog(c, e), 'link'))))) : empty('Henüz çalışan yok', 'Ad, kişisel numara ve brüt ücret yeterli.'));
}
function staffDialog(c, e) {
  dialog(e ? 'Çalışan bilgileri' : 'Çalışan ekle', (close) => { const post = keyed(); const f = { firstName: inp({ value: e?.firstName ?? '', maxlength: 80 }), lastName: inp({ value: e?.lastName ?? '', maxlength: 80 }), personalNo: inp({ value: e?.personalNo ?? '', inputmode: 'numeric', maxlength: 12 }), birthDate: inp({ type: 'date', value: e?.birthDate ?? '' }), gross: amount({ value: e ? fmt(e.grossCents) : '' }), weeklyHours: inp({ type: 'number', min: 1, max: 48, value: e?.weeklyHours ?? 40 }), startDate: inp({ type: 'date', value: e?.startDate ?? '' }), endDate: inp({ type: 'date', value: e?.endDate ?? '' }) };
    const ck = (k, t, s) => { const i = h('input', { type: 'checkbox', checked: e ? e[k] : true }); return [k, i, h('label', { class: 'opt full' }, i, h('span', {}, t, h('span', { class: 'small' }, s)))]; }; const K = [ck('primary', 'Asıl işi bu firmada', 'Değilse vergi düz %10 hesaplanır.'), ck('pension', 'Emeklilik katkısı kesilir', '65 yaşını dolduranlarda kaldırın.'), ck('taxable', 'Ücret vergisi kesilir', 'Yalnız yasal muafiyeti olanlarda kaldırın.')];
    return { body: h('div', { class: 'g2' }, field('Ad', f.firstName), field('Soyad', f.lastName), field('Kişisel numara (10 rakam)', f.personalNo), field('Doğum tarihi', f.birthDate), field('Aylık brüt ücret', f.gross), field('Haftalık saat', f.weeklyHours), field('İşe giriş', f.startDate), field('İşten çıkış (varsa)', f.endDate), K.map((x) => x[2])), ok: 'Kaydet',
      onOk: async () => { const b = { ...Object.fromEntries(Object.entries(f).map(([k, i]) => [k, i.value])), weeklyHours: Number(f.weeklyHours.value), ...Object.fromEntries(K.map(([k, i]) => [k, i.checked])) }; await post('POST', `/api/companies/${c.id}/employees${e ? '/' + e.id : ''}`, b); close(); toast('Kaydedildi.'); reload(); } }; }, 'big');
}

// ---- Vergi dairesi (ATK) ----
const KIND = { payroll: ['Ücret listesi', 'Çalışanların vergi ve emeklilik bildirimi'], purchases: ['Alış defteri', 'KDV alış defteri'], sales: ['Satış defteri', 'KDV satış defteri'], vat: ['KDV beyanı özeti', 'Beyan ekranına yazılacak kutular'] };
const TOT = { payroll: [['d', 'Brüt ücret'], ['e', 'Çalışan payı'], ['f', 'İşveren payı']], purchases: [['67', 'İndirilecek KDV']], sales: [['30', 'Satış KDV\'si']], vat: [['payable', 'Ödenecek KDV']] };
const D = window.masaustu; // yalnız masaüstü programında var
/** ATK penceresini onaylı dosyayla açar. Gönderme düğmesine muhasebeci basar (docs/SATIS_VE_ATK_V5.md §2D). */
async function sendToAtk(c, p, x, f, title, prova = false) {
  const bytes = x.kind === 'vat' ? null : new Uint8Array(await (await call('GET', `/api/companies/${c.id}/filings/${f.id}/file`)).arrayBuffer());
  const lines = x.kind === 'vat' ? x.boxes.map((b) => ({ label: b.label, value: fmt(b.cents), cents: b.cents })) : [{ label: 'Satır', value: String(x.count) }, ...TOT[x.kind].map(([k, l]) => ({ label: l, value: fmt(x.totals[k] ?? 0) }))];
  if (!prova) D.atkNumara((n) => { if (n.companyId === c.id && n.filingId === f.id) { document.querySelector('dialog')?.close(); receipt(c, f, title, n.ref); } });
  const r = await D.atkAc({ companyId: c.id, filingId: f.id, kind: x.kind, period: p, taxId: c.taxId ?? '', company: c.name, title, periodName: monthName(p), correction: !!f.correction, lang: lang(), prova, lines }, bytes); if (!r.ok) throw new Error(r.message);
}
export async function filingView(body) {
  const c = company(); const p = state.period; const r = await call('GET', `/api/companies/${c.id}/filings?period=${p}`); const tpl = new Set(r.templates.map((t) => t.kind));
  body.append(head('Vergi dairesi', `${c.name}, ATK'ya verilecek dosyalar`, monthPicker(reload)), msg('warn', 'ATK, beyan için programlara açık bir bağlantı vermiyor. Dosya burada hazırlanıp denetlenir, son onayı siz verirsiniz, ' + (D ? 'sonra "ATK\'ya gönder" ile site açılır. Girişi ve göndermeyi siz yaparsınız, program dosyayı yerleştirir, KDV rakamlarını doldurur.' : 'sonra EDI sitesine siz yüklersiniz. Masaüstü programında dosyayı sayfaya program yerleştirir.')));
  if (D) body.append(h('p', { class: 'small' }, '"Prova yap" aynı adımları bu bilgisayardaki deneme sayfasında gösterir. ATK sitesine bağlanmaz, hiçbir şey göndermez.'));
  for (const x of r.ready) {
    const last = r.filings.find((f) => f.kind === x.kind); const same = last?.hash === x.hash; const [t, sub] = KIND[x.kind]; const st = same ? (last.receiptNo ? ['ok', 'ATK\'ya verildi'] : ['warn', 'Onaylandı, yüklenmesi bekleniyor']) : last ? ['err', 'Onaydan sonra kayıtlar değişti'] : x.errors.length ? ['warn', 'Eksik var'] : ['ok', 'Onaya hazır'];
    body.append(h('section', { class: 'filing' }, h('div', { class: 'fh' }, h('div', {}, h('h2', {}, t), h('p', { class: 'small' }, `${sub}. Son gün ${day(x.due)}.`)), pill(...st)),
      x.errors.length && !same ? h('ul', { class: 'fix' }, x.errors.slice(0, 8).map((e) => h('li', {}, e)), x.errors.length > 8 ? h('li', {}, `ve ${x.errors.length - 8} eksik daha`) : '') : h('p', {}, [x.kind === 'vat' ? '' : `${x.count} satır`, ...TOT[x.kind].map(([k, l]) => `${l} ${euro(x.totals[k] ?? 0)}`)].filter(Boolean).join(', ')),
      h('div', { class: 'acts2' }, same ? [D && !last.receiptNo ? btn('ATK\'ya gönder', async () => sendToAtk(c, p, x, last, t)) : '', D ? btn('Prova yap', async () => sendToAtk(c, p, x, last, t, true), 'sec') : '', btn('Dosyayı indir', async () => save(`/api/companies/${c.id}/filings/${last.id}/file`, `${x.kind}-${p}.xlsx`), D ? 'sec' : ''), last.receiptNo ? h('span', { class: 'small' }, `Onay no ${last.receiptNo}, ${day(last.filedOn)}`) : btn('ATK\'ya yükledim', async () => receipt(c, last, t), 'sec')] : x.errors.length ? null : btn('Son kontrol ve onay', async () => approve(c, p, x, t, last?.receiptNo)))));
  }
  const old = r.filings.filter((f) => f.id !== r.filings.find((y) => y.kind === f.kind).id || r.ready.find((y) => y.kind === f.kind)?.hash !== f.hash); if (old.length) body.append(h('h2', {}, 'Önceki onaylar'), table(['Dosya', 'Onaylayan', 'Onay zamanı', 'ATK onay no', ''], old.map((f) => h('tr', {}, td(KIND[f.kind][0] + (f.correction ? ' (düzeltme)' : '')), td(f.approvedBy, 'mut'), td(when(f.approvedAt), 'mut'), td(f.receiptNo ?? 'yüklenmedi', 'mut'), h('td', { class: 'act' }, btn('İndir', async () => save(`/api/companies/${c.id}/filings/${f.id}/file`, `${f.kind}-${p}-${f.id}.xlsx`), 'link'))))));
  body.append(h('h2', {}, 'ATK örnek dosyaları'), h('p', { class: 'small' }, 'EDI sitesinden indirdiğiniz boş örneği (Mostra) bir kez yükleyin; program onun sütunlarına yazar. Yüklenmezse aynı sütunlarla kendi dosyasını üretir, EDI bunu kabul etmeyebilir.'),
    table(['Dosya', 'Durum', ''], ['payroll', 'purchases', 'sales'].map((k) => { const f = h('input', { type: 'file', accept: '.xlsx', hidden: true }); f.addEventListener('change', async () => { try { await call('POST', '/api/atk-templates', { kind: k, contentBase64: await fileToBase64(f.files[0]) }); toast('Örnek dosya tanındı ve kaydedildi.'); reload(); } catch (e) { toast(e.message); f.value = ''; } }); return h('tr', {}, td(KIND[k][0]), h('td', {}, tpl.has(k) ? pill('ok', 'Yüklendi') : pill('warn', 'Yüklenmedi')), h('td', { class: 'act' }, f, btn(tpl.has(k) ? 'Yenisini yükle' : 'Örneği yükle', async () => f.click(), 'sec'))); })));
}
function approve(c, p, x, title, filed) {
  dialog('Son kontrol', (close) => { const pw = inp({ type: 'password', autocomplete: 'current-password' });
    return { body: h('div', {}, h('table', { class: 'kv' }, h('tbody', {}, [['Firma', `${c.name}${c.taxId ? `, ${c.taxId}` : ''}`], ['Dönem', monthName(p)], ['Dosya', title + (filed ? ' (düzeltme)' : '')], ...(x.kind === 'vat' ? [] : [['Satır', x.count]]), ...TOT[x.kind].map(([k, l]) => [l, euro(x.totals[k] ?? 0)])].map(([a, b]) => h('tr', {}, td(a, 'mut'), h('td', {}, h('b', {}, b)))))), ...x.warnings.slice(0, 8).map((w) => msg('warn', w)), filed ? msg('warn', 'Bu dönem daha önce ATK\'ya verildi. EDI\'de "Korrigjim" (düzeltme) seçeneğiyle yükleyin.') : '', h('p', {}, 'Onaylayınca dosya ve onayınız değişmez biçimde saklanır. Bu adımda ATK\'ya bir şey gitmez.'), field('Parolanız', pw)), ok: 'Onayla',
      onOk: async () => { await call('POST', `/api/companies/${c.id}/filings`, { kind: x.kind, period: p, hash: x.hash, password: pw.value }); close(); toast(D ? 'Onaylandı. Şimdi ATK\'ya gönderebilirsiniz.' : 'Onaylandı. Dosyayı indirebilirsiniz.'); reload(); } }; });
}
const receipt = (c, f, title, ref = '') => dialog(`${title} ATK'ya yüklendi`, (close) => { const no = inp({ maxlength: 60, value: ref }), d = inp({ type: 'date', value: today(), max: today() }); return { body: h('div', {}, h('p', {}, 'EDI sitesinin verdiği numarayı (UNIREF) yazın. Gönderim tamamlanmadıysa kaydetmeyin.'), h('div', { class: 'g2' }, field('Onay numarası', no), field('Yükleme tarihi', d))), ok: 'Kaydet', onOk: async () => { await call('POST', `/api/companies/${c.id}/filings/${f.id}/receipt`, { receiptNo: no.value, filedOn: d.value }); close(); toast('Kaydedildi.'); reload(); } }; });

// ---- Müşteri istekleri ----
export async function asksView(body) {
  const c = company(); const { asks } = await call('GET', `/api/companies/${c.id}/asks`); const ST = { open: ['warn', 'Yanıt bekliyor'], done: ['ok', 'Yanıtlandı'], rejected: ['', 'Reddedildi'] };
  body.append(head('Müşteri istekleri', `${c.name} telefondan ne istedi`), asks.length ? table(['İstek', 'Kim', 'Ne zaman', 'Durum', ''], asks.map((a) => h('tr', {}, h('td', {}, h('b', {}, ASK[a.kind] ?? a.kind), a.note ? h('div', { class: 'small' }, a.note) : '', a.reply ? h('div', { class: 'small' }, `Yanıt: ${a.reply}`) : '', a.files.map((f) => h('div', { class: 'small' }, `Dosya: ${f.name}`))), td(a.who, 'mut'), td(when(a.createdAt), 'mut'), h('td', {}, pill(...ST[a.status])), h('td', { class: 'act' }, a.status === 'open' ? [btn('Reddet', async () => answer(c, a, true), 'link'), btn('Yanıtla', async () => answer(c, a, false), 'sec')] : '')))) : empty('İstek yok', 'Yetki verdiğiniz müşteri telefondan bordro, belge veya bilgi isteyince burada görünür.'));
}
function answer(c, a, reject) {
  dialog(reject ? 'İsteği reddet' : 'İsteği yanıtla', (close) => { const t = h('textarea', { rows: 3, maxlength: 1000 }), f = h('input', { type: 'file', accept: 'application/pdf,image/jpeg,image/png' });
    return { body: h('div', {}, h('p', { class: 'mut' }, `${ASK[a.kind] ?? a.kind}${a.note ? `: ${a.note}` : ''}`), field(reject ? 'Neden (müşteri görür)' : 'Yanıt (müşteri görür)', t), reject ? '' : h('div', { style: 'margin-top:10px' }, field('Dosya (PDF, JPEG, PNG)', f))), ok: reject ? 'Reddet' : 'Gönder', danger: reject,
      onOk: async () => { const x = reject ? null : f.files[0]; if (x && x.size > 10 * 1024 * 1024) throw new Error('Dosya 10 MB sınırını aşıyor'); await call('POST', `/api/companies/${c.id}/asks/${a.id}/answer`, { reject, reply: t.value, ...(x ? { filename: x.name, contentBase64: await fileToBase64(x) } : {}) }); close(); toast('Müşterinin telefonunda görünecek.'); reload(); } }; });
}
