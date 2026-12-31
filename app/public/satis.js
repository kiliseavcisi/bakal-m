// Günlük satış (Z raporu) formu ve kasa dosyası alma ekranı (docs/SATIS_VE_ATK_V5.md §2A-2C). Hiçbir okuma ya da dosya kendiliğinden deftere geçmez.
import { h, clear, call, keyed, state, company, go, reload, day, today, lastDay, num, euro, money, fmt, msg, pill, empty, field, inp, sel, amount, table, td, n, btn, toast, dialog, head, t as tt, only } from '/ui.js';
import { mapping } from '/firmalar.js';
import { fileToBase64 } from '/dom.js';

export const ZERO = [['', 'Neden %0? Seçin'], ['9', 'İndirim hakkı olmayan muaf satış'], ['10a', 'Yurt dışına hizmet'], ['10b', 'Ters yükümlülük (yurt içi)'], ['10c', 'İndirim hakkı olan muaf satış'], ['11', 'İhracat']];
export const dflt = () => { const t = today(); return state.period === t.slice(0, 7) ? t : state.period < t.slice(0, 7) ? lastDay(state.period) : t; };
const put = (el, ...kids) => { for (const k of kids.flat(Infinity)) if (k !== null && k !== undefined && k !== false) el.append(k); };
const drafts = new Map(); // belge → yarım kalan form (yalnız bellekte)
const nextDay = (d) => { const x = new Date(`${d}T12:00:00`); x.setDate(x.getDate() + 1); return `${x.getFullYear()}-${String(x.getMonth() + 1).padStart(2, '0')}-${String(x.getDate()).padStart(2, '0')}`; };

/** Z raporu formu. doc: fotoğrafı olan rapor; yoksa elle giriş. alt: "bu alış faturası" düğmesi (belge ekranı verir). */
export function zForm(c, { doc = null, initial = null, alt = null, onDone }) {
  let post = keyed(); const f = {}, hints = {}, key = doc?.id;
  f.zNo = inp({ maxlength: 12, inputmode: 'numeric' }); f.register = inp({ maxlength: 20, placeholder: 'tek kasa varsa boş bırakın' }); f.date = inp({ type: 'date', max: today(), value: doc ? '' : dflt() });
  for (const k of ['g18', 'g8', 'g0', 'total', 'cash', 'card']) f[k] = amount({ 'aria-label': { g18: '%18 satış', g8: '%8 satış', g0: '%0 satış' }[k] ?? false });
  f.zero = sel(ZERO, '', { 'aria-label': '%0 nedeni' }); const zeroRow = h('tr', { hidden: true }, h('td', { colspan: 3 }, f.zero));
  const wrap = (k, label) => { hints[k] = h('div', { class: 'hint', hidden: true }); return field(label, f[k], '', hints[k]); };
  const check = (t) => { const i = h('input', { type: 'checkbox' }); return [i, h('label', { class: 'opt', hidden: true }, i, t)]; };
  const [ack, ackBox] = check('Kontrol ettim, aynı gün alınmış ikinci bir Z raporu'), [ackX, xBox] = check('Biliyorum, yine de günlük satış olarak işle');
  const vat = { 18: h('td', { class: 'num' }), 8: h('td', { class: 'num' }), 0: h('td', { class: 'num' }) }, info = h('div', { 'aria-live': 'polite' }), out = h('div'), readBox = h('div'), paper = {};
  const val = (k) => (f[k].value.trim() ? money(f[k].value) : 0);
  const values = () => Object.fromEntries(Object.entries(f).map(([k, e]) => [k, e.value]));
  const changed = () => {
    if (key) drafts.set(key, values()); clear(info); const g = { 18: val('g18'), 8: val('g8'), 0: val('g0') }; let sum = 0, ok = true;
    for (const p of [18, 8, 0]) { clear(vat[p]); if (g[p] === null) { ok = false; continue; } sum += g[p]; const v = Math.round((g[p] * p) / (100 + p)); if (g[p]) vat[p].append(num(v)); if (g[p] && paper[p] !== undefined && Math.abs(paper[p] - v) > Math.max(5, v / 100)) put(info, msg('warn', `%${p} için raporda KDV ${euro(paper[p])} okundu, hesaplanan ${euro(v)}. Belgeyle karşılaştırın.`)); }
    zeroRow.hidden = !g[0]; if (!ok) return; const t = val('total'), cash = val('cash'), card = val('card');
    if (sum) put(info, h('div', { class: 'sum' }, h('div', {}, h('span', {}, 'Günün toplamı'), h('b', {}, fmt(sum)))));
    if (f.total.value.trim() && t !== null && t !== sum) put(info, msg('warn', `Oranların toplamı raporda yazan toplamdan ${euro(Math.abs(t - sum))} farklı.`));
    if ((f.cash.value.trim() || f.card.value.trim()) && cash !== null && card !== null && cash + card !== sum) put(info, msg('warn', `Nakit ile kartın toplamı ${euro(cash + card)}; günün toplamına eşit olmalı.`));
  };
  const fill = (v) => { for (const [k, x] of Object.entries(v)) if (f[k] && x !== null && x !== undefined) f[k].value = x; };
  const read = async () => {
    clear(readBox); readBox.append(h('p', { class: 'small', role: 'status' }, 'Rapor okunuyor, 5-10 saniye sürebilir. Beklemeden de yazabilirsiniz.'));
    try {
      const F = (await call('POST', `/api/companies/${c.id}/documents/${doc.id}/extract`, {})).fields; clear(readBox); let got = 0, weak = 0;
      if (!F.docType) { put(readBox, msg('warn', 'Bu belge Z raporu gibi okunmadı; alanları elle doldurun.')); return; }
      if (F.docType.value === 'x') { put(readBox, msg('err', 'Bu bir X raporu (ara rapor) gibi görünüyor. Gün sonu için Z raporu gerekir; müşteriden Z raporunu isteyin.')); xBox.hidden = false; }
      if (F.taxId && c.taxId && F.taxId.value !== c.taxId.replace(/\D/g, '')) put(readBox, msg('warn', `Raporda vergi/NUI numarası ${F.taxId.value} okundu, bu firmanınki ${c.taxId}. Başka firmanın raporu olabilir.`));
      for (const p of [18, 8]) if (F[`vat${p}`]) paper[p] = money(F[`vat${p}`].value);
      for (const k of ['zNo', 'register', 'date', 'g18', 'g8', 'g0', 'total', 'cash', 'card']) { const x = F[k]; if (!x || f[k].value) continue; f[k].value = x.value; got++; if (x.suspicious || x.derived || x.confidence < 0.6) { weak++; const e = f[k], t = hints[k]; e.classList.add('check'); if (t) { t.hidden = false; t.textContent = tt(x.derived ? 'Raporda yazmıyor, hesaplandı.' : 'Okuma emin değil, belgeyle karşılaştırın.'); } e.addEventListener('input', () => { e.classList.remove('check'); if (t) t.hidden = true; }, { once: true }); } }
      put(readBox, h('p', { class: 'small' }, got ? `Rapordan ${got} alan dolduruldu.` + (weak ? ` Sarı işaretli ${weak} alanı kontrol edin.` : ' Onaylamadan önce belgeyle karşılaştırın.') : 'Rapordan bilgi okunamadı, elle doldurun.'), F.returns ? h('p', { class: 'small' }, `Raporda ${F.returns.value} € iade yazıyor. Toplamların iade düşülmüş hali olduğunu kontrol edin.`) : null); changed();
    } catch (e) { clear(readBox); put(readBox, msg('warn', e.message, ' ', btn('Yeniden dene', read, 'link'))); }
  };
  const ok = btn(doc ? 'Onayla ve deftere işle' : 'Kaydet', async () => {
    const lines = [18, 8, 0].filter((p) => val(`g${p}`) !== 0).map((p) => ({ description: `%${p} satışlar`, amount: f[`g${p}`].value, vatPercent: p, zeroBox: p === 0 ? f.zero.value : '' }));
    if (!lines.length) throw new Error('Satış tutarını yazın. Satış olmayan günün raporu deftere işlenmez.'); const sum = lines.reduce((s, l) => s + (money(l.amount) ?? 0), 0);
    if (f.total.value.trim() && money(f.total.value) !== sum) throw new Error('Oranların toplamı raporda yazan toplama eşit değil. Tutarları düzeltin ya da toplam kutusunu boşaltın.');
    const split = f.cash.value.trim() || f.card.value.trim();
    try {
      const r = await post('POST', `/api/companies/${c.id}/sales`, { kind: 'daily', documentId: doc?.id ?? null, register: f.register.value, zNo: f.zNo.value, date: f.date.value, priceMode: 'gross', moneyFormat: 'auto', lines, paidAccountCode: '1010', cash: split ? f.cash.value || '0' : '', card: split ? f.card.value || '0' : '', acknowledgePossibleDuplicate: ack.checked, acknowledgeX: ackX.checked });
      if (key) drafts.delete(key); post = keyed(); const back = doc ? `#/f/${c.id}/belge/${doc.id}` : `#/f/${c.id}/ticaret/satis`; toast(`${day(f.date.value)} satışı deftere işlendi. Fiş no ${r.entryNo}.`, async () => { await call('POST', `/api/companies/${c.id}/entries/${r.entryId}/void`, { reason: 'Kayıt hemen geri alındı' }); go(back); });
      state.period = f.date.value.slice(0, 7);
      if (doc) return onDone(r); // elle girişte sıradaki güne hazırlanır
      const d = nextDay(f.date.value), z = f.zNo.value; for (const k of ['g18', 'g8', 'g0', 'total', 'cash', 'card']) f[k].value = ''; f.zNo.value = /^\d+$/.test(z) ? String(Number(z) + 1).padStart(z.length, '0') : ''; if (d <= today()) f.date.value = d; ack.checked = false; ackBox.hidden = true; changed(); f.g18.focus();
    } catch (e) { if (e.detail?.code === 'POSSIBLE_DUPLICATE') ackBox.hidden = false; if (e.detail?.code === 'X_REPORT') xBox.hidden = false; throw e; }
  }, '', out);
  const reject = doc ? btn('Geri gönder', async () => dialog('Rapor geri gönderilsin mi?', (close) => {
    const r = inp({ list: 'zred', maxlength: 300 }), again = h('input', { type: 'checkbox', checked: true });
    return { body: h('div', {}, field('Neden (müşteri telefonunda görür)', r), h('datalist', { id: 'zred' }, ['Fotoğraf bulanık', 'Raporun tamamı görünmüyor', 'Bu X raporu, gün sonu Z raporunu gönderin', 'Başka firmaya ait'].map((x) => h('option', { value: x }))), h('label', { class: 'opt' }, again, 'Müşteri yeniden çeksin')), ok: 'Geri gönder',
      onOk: async () => { await call('POST', `/api/companies/${c.id}/documents/${doc.id}/reject`, { reason: r.value, reupload: again.checked }); drafts.delete(key); close(); toast(again.checked ? 'Müşteriden yeni fotoğraf istendi.' : 'Belge reddedildi.'); onDone(null); } };
  }), 'sec') : null;
  const row = (p) => h('tr', {}, td(`%${p} satışlar`), h('td', { class: 'n' }, f[`g${p}`]), vat[p]);
  const el = h('form', { class: 'form', onsubmit: (e) => e.preventDefault(), oninput: changed }, h('div', { class: 'in' }, readBox, h('div', { class: 'g2' }, wrap('date', 'Raporun günü'), wrap('zNo', 'Z raporu numarası'), wrap('register', 'Kasa numarası')),
    h('h3', {}, 'Günün satışı'), h('table', { class: 'lines' }, h('thead', {}, h('tr', {}, h('th', {}, 'Oran'), h('th', {}, 'KDV dahil'), h('th', { class: 'num' }, 'İçindeki KDV'))), h('tbody', {}, row(18), row(8), row(0), zeroRow)), h('div', { class: 'g2' }, wrap('total', 'Raporda yazan toplam (kontrol için)')),
    h('h3', {}, 'Tahsilat'), h('div', { class: 'g2' }, wrap('cash', 'Nakit'), wrap('card', 'Kart (POS)')), h('p', { class: 'small' }, 'İkisi de boşsa tamamı kasaya girmiş sayılır.'), info, ackBox, xBox, out), h('div', { class: 'foot' }, ok, reject, alt));
  el.addEventListener('keydown', (e) => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); ok.click(); } else if (e.key === 'Enter' && e.target.tagName === 'INPUT') e.preventDefault(); }); ok.title = tt('Kısayol: Ctrl+Enter');
  if (key && drafts.has(key)) { fill(drafts.get(key)); put(readBox, h('p', { class: 'small' }, 'Yarım kalan girişiniz geri getirildi.')); }
  else if (initial) fill({ zNo: initial.zNo, register: initial.register, date: initial.date, cash: initial.cash === null ? '' : fmt(initial.cash), card: initial.card === null ? '' : fmt(initial.card), ...Object.fromEntries(initial.lines.map((l) => [`g${l.vatPercent}`, fmt(l.gross)])), zero: initial.lines.find((l) => l.zeroBox)?.zeroBox ?? '' });
  else if (doc) void read();
  changed(); return el;
}
export async function dailyView(body) {
  const c = company(); const file = h('input', { type: 'file', accept: 'image/jpeg,image/png,application/pdf', hidden: true, 'aria-label': 'Z raporu fotoğrafı' });
  file.addEventListener('change', async () => { const x = file.files[0]; file.value = ''; if (!x) return; try { if (x.size > 10 * 1024 * 1024) throw new Error('Dosya 10 MB sınırını aşıyor'); const r = await call('POST', `/api/companies/${c.id}/documents?kind=z`, undefined, x); if (r.duplicate) toast('Bu belge daha önce yüklenmiş.'); go(`#/f/${c.id}/belge/${r.documentId}`); } catch (e) { toast(e.message); } });
  put(body, head('Günlük satış', `${c.name} · Kasanın gün sonu Z raporu`, btn('Z raporu fotoğrafı yükle', async () => file.click(), 'sec'), btn('‹ Satışlar', async () => go(`#/f/${c.id}/ticaret/satis`), 'sec')), file, h('div', { class: 'desk solo' }, zForm(c, { onDone: () => {} })));
}

// ---- Kasa dosyası ----
const ST = { new: ['ok', 'Alınacak'], same: ['', 'Zaten kayıtlı'], conflict: ['warn', 'Çakışıyor, alınmaz'], locked: ['warn', 'Ay kilitli'], today: ['', 'Gün bitmedi'], old: ['', 'Başlangıçtan önce'] };
export const modeBox = (value, onchange) => sel([['daily', 'Kasa satışları (günlük toplanır)'], ['invoice', 'Kesilen faturalar (tek tek alınır)']], value, { onchange });
/** Önizleme ve onay: elle yüklenen dosya da klasörden gelen de buradan geçer. r: sunucunun önizleme yanıtı; o: { invoice, zero, pay, rerun(map, biçim), commit(gövde), done(sonuç), cancel }. */
export function salesPreview(out, r, o) {
  clear(out); const inv = o.invoice, again = () => h('details', {}, h('summary', {}, 'Sütunlar yanlış mı? Elle seçin'), mapping(r, (m) => o.rerun(m, r.moneyFormat ?? 'auto')));
  if (!r.preview) return put(out, mapping(r, (m) => o.rerun(m, r.moneyFormat ?? 'auto'))); const p = r.preview, used = r.mapping;
  if (p.needFormat) return put(out, msg('warn', p.errors[0]), h('div', { class: 'row' }, btn('1.234 bin iki yüz otuz dört', async () => o.rerun(used, 'eu'), 'sec'), btn('1,234 bin iki yüz otuz dört', async () => o.rerun(used, 'us'), 'sec')));
  if (p.errors.length) return put(out, msg('err', 'Dosya alınmadı, hiçbir satış kaydedilmedi.'), h('ul', { class: 'fix' }, p.errors.map((e) => h('li', {}, e))), again());
  const zero = sel(ZERO, o.zero ?? ''), pay = sel(inv ? [['', 'Tahsil edilmedi (alacak)'], ['1010', 'Kasaya girdi'], ['1020', 'Bankaya girdi']] : [['', 'Seçin'], ['1010', 'Kasaya girdi (nakit)'], ['1020', 'Bankaya girdi (kart)']], o.pay ?? '');
  put(out, h('div', { class: 'strip' }, [['Dönem', `${day(p.from)} – ${day(p.to)}`], [inv ? 'Alınacak fatura' : 'Alınacak gün', String(p.fresh)], ['Alınacak toplam', euro(p.freshTotal)], ['Alınmayacak', String(p.sample.length - p.fresh)]].map(([l, x]) => h('div', {}, h('span', {}, l), h('b', { style: 'font-size:19px' }, x)))), p.warnings.map((w) => msg('warn', w)),
    p.fresh && (p.needsZero || p.needsPay) ? h('div', { class: 'row' }, p.needsZero ? field('%0 satışların nedeni', zero) : null, p.needsPay ? field('Ödeme türü yazmayanlar nereye girdi?', pay) : null) : null,
    p.fresh ? h('div', { class: 'row' }, btn(inv ? `${p.fresh} faturayı deftere işle` : `${p.fresh} günü deftere işle`, async () => { if (p.needsZero && !zero.value) throw new Error('%0 satışların nedenini seçin'); if (!inv && p.needsPay && !pay.value) throw new Error('Tahsilatın nereye girdiğini seçin'); const x = await o.commit({ expectedNew: p.fresh, expectedTotal: p.freshTotal, zeroBox: p.needsZero ? zero.value : '', paidAccountCode: p.needsPay ? pay.value : '' }); state.period = p.to.slice(0, 7); o.done(x); }, '', out), btn('Vazgeç', async () => o.cancel(), 'sec')) : msg('ok', 'Bu dosyada alınacak yeni satış yok.'),
    table([inv ? 'Müşteri' : 'Gün', inv ? 'Tarih' : 'Kasa / Z no', '>%18', '>%8', '>%0', '>KDV', '>Toplam', 'Durum'], p.sample.map((g) => { const s = g.credit ? -1 : 1, x = (k) => (g.gross[k] === undefined ? td('', 'num') : n(s * g.gross[k])); return h('tr', {}, h('td', {}, h('b', {}, inv ? g.party : day(g.date)), inv ? h('div', { class: 'small' }, `${g.docNo}${g.credit ? ' (iade)' : ''}`) : ''), td(inv ? day(g.date) : [g.register && `Kasa ${g.register}`, g.zNo && `Z ${g.zNo}`].filter(Boolean).join(', '), 'mut'), x(18), x(8), x(0), n(s * g.vat), n(s * g.total), h('td', {}, pill(...ST[g.state]), g.why || g.note ? h('div', { class: 'small' }, g.why || g.note) : '')); })), again());
}
export async function salesFileView(body) {
  const c = company(); const { batches } = await call('GET', `/api/companies/${c.id}/sales?period=${state.period}`); const out = h('div'), file = h('input', { type: 'file', accept: '.csv,.xlsx,.txt', hidden: true, 'aria-label': 'Kasa dosyası' }); const post = keyed(); let f = null;
  const mode = modeBox('daily', () => { if (f) void start(); });
  const run = async (map, fmtv = 'auto') => {
    clear(out); const cur = { filename: f.name, contentBase64: await fileToBase64(f), mode: mode.value, moneyFormat: fmtv, ...(map ? { mapping: map } : {}) }; const r = await call('POST', `/api/companies/${c.id}/sales/file/preview`, cur);
    salesPreview(out, { ...r, moneyFormat: fmtv }, { invoice: mode.value === 'invoice', rerun: run, commit: (o) => post('POST', `/api/companies/${c.id}/sales/file/import`, { ...cur, mapping: r.mapping, ...o }), cancel: () => { f = null; clear(out); },
      done: (x) => { go(`#/f/${c.id}/ticaret/satis`); toast(`${x.added} satış deftere işlendi, toplam ${euro(x.total)}.`, async () => { await call('POST', `/api/companies/${c.id}/sales/batches/${x.batchId}/undo`, {}); reload(); }); } });
  };
  const start = async () => { try { await run(null); } catch (e) { clear(out); put(out, msg('err', e.message)); } }; const take = (x) => { if (x) { f = x; void start(); } }; file.addEventListener('change', () => { const x = file.files[0]; file.value = ''; take(x); });
  const drop = h('div', { class: 'drop', ondragover: (e) => { e.preventDefault(); drop.classList.add('over'); }, ondragleave: () => drop.classList.remove('over'), ondrop: (e) => { e.preventDefault(); drop.classList.remove('over'); take(e.dataTransfer.files[0]); } }, h('span', {}, h('b', {}, 'Kasa programının dosyasını yükle'), h('span', { class: 'small', style: 'display:block' }, 'Excel (.xlsx) ya da CSV. Gün gün ya da fiş fiş olabilir.')), file, btn('Dosya seç', async () => file.click(), 'sec'));
  put(body, head('Kasa dosyasından satış al', `${c.name} · Önce önizleme gösterilir, siz onaylamadan deftere geçmez.`, btn('Kasa klasörü', async () => go(`#/f/${c.id}/kasa-klasoru`), 'sec'), btn('‹ Satışlar', async () => go(`#/f/${c.id}/ticaret/satis`), 'sec')), h('div', { class: 'row' }, field('Dosyada ne var?', mode)), drop, out, h('h2', {}, 'Alınan dosyalar'), batches.length ? table(['Dosya', 'Dönem', '>Satış', '>Toplam', ''], batches.map((b) => h('tr', {}, h('td', {}, h('b', {}, b.filename)), td(`${day(b.from)} – ${day(b.to)}`, 'mut'), td(b.count, 'num'), n(b.total), h('td', { class: 'act' }, only('accounting', btn('Dosyayı geri al', async () => dialog('Dosyadan alınan satışlar geri alınsın mı?', (close) => ({ body: h('p', {}, 'Bu dosyadan yazılan satışların hepsi ters fişle iptal edilir. Kilitli ay varsa hiçbiri değişmez.'), ok: 'Geri al', danger: true, onOk: async () => { const r = await call('POST', `/api/companies/${c.id}/sales/batches/${b.id}/undo`, {}); close(); toast(`${r.voided} satış geri alındı.`); reload(); } })), 'link')))))) : empty('Henüz dosya alınmadı'));
}
/** Satışlar sayfasındaki bilgi: girilmeyen günler ve atlanan Z numaraları. */
export function gapNote(g) {
  if (!g || (!g.days.length && !g.numbers.length)) return null; const runs = []; for (const d of g.days) { const r = runs.at(-1); if (r && nextDay(r[1]) === d) r[1] = d; else runs.push([d, d]); }
  return msg('warn', [g.days.length ? `Kasa satışı girilmeyen günler: ${runs.map(([a, b]) => (a === b ? day(a) : `${day(a)} – ${day(b)}`)).join(', ')}.` : '', ...g.numbers.map((x) => `Atlanan Z numarası${x.register ? ` (kasa ${x.register})` : ''}: ${x.missing.join(', ')}.`), 'Kapalı günler olabilir; eksikse müşteriden isteyin.'].filter(Boolean).join(' '));
}
