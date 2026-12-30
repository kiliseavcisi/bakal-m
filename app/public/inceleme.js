// Belge inceleme masası ve alış faturası formu (docs/GELISTIRME_V2.md §2A, §2J).
import { h, clear, call, keyed, state, company, go, day, euro, money, msg, pill, field, inp, sel, amount, btn, toast, dialog, fmt, t as tt, can } from '/ui.js';
import { ASSET_KINDS, fxFields } from '/banka.js';
import { zForm } from '/satis.js';

const drafts = new Map(); // belge → yarım kalan form (sayfadan çıkınca kaybolmasın; yalnız bellekte)
const RULES = [['deductible', 'KDV indirilir', 'İşle ilgili, KDV\'li fatura.'], ['none', 'KDV indirilmez', 'Temsil, ağırlama, kişisel ya da satıcı mükellef değil.'], ['car50', 'Araç, yarısı indirilir', 'Hem iş hem özel kullanılan binek araç.'], ['suspect', 'Sonra karar vereceğim', 'Beyana girmez, kapanışta hatırlatılır.']];
export const PAY = [['', 'Ödenmedi (veresiye)'], ['1010', 'Kasadan ödendi'], ['1020', 'Bankadan ödendi']];

/** Görüntüleyici: resim ve PDF aynı araçlarla (yakınlaştır, döndür, sayfa). */
export function viewer(load, mime) {
  const paper = h('div', { class: 'paper', tabindex: 0, 'aria-label': 'Belge görüntüsü' }); let scale = 1, rot = 0, page = 1, doc = null, img = null, w0 = 0;
  const info = h('span', { class: 'small', style: 'align-self:center;margin-left:auto;padding-right:8px' });
  const draw = async () => {
    if (!paper.clientWidth) return; const base = Math.max(paper.clientWidth - 28, 200);
    if (img) {
      const cv = h('canvas'); const nw = img.naturalWidth, nh = img.naturalHeight; const turn = rot % 180 !== 0; const k = Math.min(1, 2600 / Math.max(nw, nh));
      cv.width = (turn ? nh : nw) * k; cv.height = (turn ? nw : nh) * k; const g = cv.getContext('2d'); g.translate(cv.width / 2, cv.height / 2); g.rotate((rot * Math.PI) / 180); g.drawImage(img, (-nw * k) / 2, (-nh * k) / 2, nw * k, nh * k);
      cv.style.width = base * scale + 'px'; clear(paper); paper.append(cv);
    } else if (doc) {
      const pg = await doc.getPage(page); w0 = pg.getViewport({ scale: 1, rotation: (pg.rotate + rot) % 360 }).width;
      const vp = pg.getViewport({ scale: Math.min((base * scale * devicePixelRatio) / w0, 6), rotation: (pg.rotate + rot) % 360 });
      const cv = h('canvas'); cv.width = vp.width; cv.height = vp.height; cv.style.width = base * scale + 'px'; await pg.render({ canvas: cv, viewport: vp }).promise; clear(paper); paper.append(cv);
      info.textContent = doc.numPages > 1 ? tt(`Sayfa ${page} / ${doc.numPages}`) : '';
    }
  };
  let lastW = 0; new ResizeObserver(() => { const w = paper.clientWidth; if (w && Math.abs(w - lastW) > 20) { lastW = w; void draw(); } }).observe(paper); // sayfaya eklenince ve pencere değişince
  const t = (text, label, f) => h('button', { type: 'button', 'aria-label': label, title: label, onclick: () => { f(); void draw(); } }, text);
  const tools = h('div', { class: 'tools' }, t('−', 'Uzaklaştır', () => { scale = Math.max(0.5, scale / 1.25); }), t('+', 'Yakınlaştır', () => { scale = Math.min(5, scale * 1.25); }), t('Sığdır', 'Ekrana sığdır', () => { scale = 1; }), t('Döndür', 'Sağa döndür', () => { rot = (rot + 90) % 360; }),
    mime === 'application/pdf' ? [t('‹', 'Önceki sayfa', () => { page = Math.max(1, page - 1); }), t('›', 'Sonraki sayfa', () => { page = Math.min(doc?.numPages ?? 1, page + 1); })] : null, info);
  paper.append(h('p', { class: 'mut' }, 'Belge açılıyor…'));
  (async () => {
    try {
      const blob = await (await load()).blob();
      if (mime === 'application/pdf') {
        const pdf = await import('/pdf.mjs'); pdf.GlobalWorkerOptions.workerSrc = '/pdf.worker.mjs';
        doc = await pdf.getDocument({ data: await blob.arrayBuffer(), enableXfa: false }).promise;
      } else { const i = new Image(); i.src = URL.createObjectURL(blob); await i.decode(); URL.revokeObjectURL(i.src); img = i; }
      await draw();
    } catch (e) { clear(paper); paper.append(msg('err', 'Belge açılamadı: ' + (e.message || 'bilinmeyen hata'))); }
  })();
  return h('div', { class: 'viewer' }, tools, paper);
}

/** Alış faturası formu. doc yoksa belgesiz (elle) kayıt. */
export async function invoiceForm(c, { doc = null, initial = null, alt = null, onDone }) {
  const post = keyed(); const f = {}; const key = doc ? `d${doc.id}` : null;
  const accounts = (await call('GET', `/api/companies/${c.id}/accounts`)).accounts.filter((a) => a.type === 'expense');
  f.kind = sel([['invoice', 'Fatura'], ['credit_note', 'İade (alacak dekontu)']], 'invoice');
  for (const k of ['name', 'tax', 'no']) f[k] = inp({ maxlength: k === 'name' ? 200 : 40 });
  f.date = inp({ type: 'date' }); f.vat = amount(); f.total = amount();
  f.exp = sel([['', 'Hesap seçin']], ''); clear(f.exp); f.exp.append(h('optgroup', { label: 'Gider' }, accounts.map((a) => h('option', { value: a.code, selected: a.code === '5020' }, `${a.code} ${a.name}`))), h('optgroup', { label: 'Demirbaş' }, ASSET_KINDS.map(([k, t]) => h('option', { value: k }, t))));
  const isAsset = () => ASSET_KINDS.some(([k]) => k === f.exp.value); f.assetName = inp({ maxlength: 200, placeholder: 'boşsa ilk kalemin adı' }); f.assetInUse = inp({ type: 'date' }); f.assetYears = inp({ inputmode: 'numeric', placeholder: '5' }); const yearsF = field('Kaç yılda biter (1-20)', f.assetYears); const assetBox = h('div', { class: 'g2', hidden: true, style: 'margin-top:10px' }, field('Demirbaşın adı', f.assetName), field('Kullanıma alındığı gün (boşsa fatura günü)', f.assetInUse), yearsF);
  const showAsset = () => { assetBox.hidden = !isAsset(); yearsF.hidden = f.exp.value !== '1540'; };
  const fx = fxFields(() => f.date.value, () => changed()); f.date.addEventListener('change', () => void fx.load()); f.pay = sel(PAY, '');
  const rules = RULES.map(([v, t, d]) => { const r = h('input', { type: 'radio', name: 'kdv', value: v, checked: v === 'suspect' }); return [r, h('label', { class: 'opt' }, r, h('span', {}, t, h('span', { class: 'small' }, d)))]; });
  const ruleVal = () => rules.find(([r]) => r.checked)?.[0].value ?? 'suspect'; const setRule = (v) => { for (const [r] of rules) r.checked = r.value === v; };
  const ack = h('input', { type: 'checkbox' }); const ackBox = h('label', { class: 'opt', hidden: true }, ack, 'Kontrol ettim, bu farklı bir fatura');
  const hints = {}; const wrap = (k, label, cls) => { hints[k] = h('div', { class: 'hint', hidden: true }); return field(label, f[k], cls, hints[k]); };
  const lines = []; const tb = h('tbody');
  const addLine = (v = {}) => {
    const l = { d: inp({ placeholder: 'Açıklama (isteğe bağlı)', 'aria-label': 'Açıklama', maxlength: 200 }), n: amount({ 'aria-label': 'KDV\'siz tutar', class: 'num' }), p: sel([[18, '%18'], [8, '%8'], [0, '%0']], v.vatPercent ?? 18, { 'aria-label': 'KDV oranı' }) };
    l.d.value = v.description ?? ''; l.n.value = v.net ?? '';
    const tr = h('tr', {}, h('td', {}, l.d), h('td', { class: 'n' }, l.n), h('td', { class: 'p' }, l.p), h('td', { class: 'x' }, h('button', { type: 'button', class: 'sec', 'aria-label': 'Kalemi sil', onclick: () => { if (lines.length < 2) return; lines.splice(lines.indexOf(l), 1); tr.remove(); changed(); } }, '×')));
    lines.push(l); tb.append(tr);
  };
  const setLines = (ls) => { lines.length = 0; clear(tb); for (const x of ls.length ? ls : [{}]) addLine(x); };
  const values = () => ({ kind: f.kind.value, name: f.name.value, tax: f.tax.value, no: f.no.value, date: f.date.value, vat: f.vat.value, total: f.total.value, exp: f.exp.value, assetName: f.assetName.value, assetInUse: f.assetInUse.value, assetYears: f.assetYears.value, fx: fx.get(), pay: f.pay.value, rule: ruleVal(), lines: lines.map((l) => ({ description: l.d.value, net: l.n.value, vatPercent: Number(l.p.value) })) });
  const fill = (v) => { for (const k of ['kind', 'name', 'tax', 'no', 'date', 'vat', 'total', 'exp', 'pay', 'assetName', 'assetInUse', 'assetYears']) if (v[k] !== undefined && v[k] !== null) f[k].value = v[k]; if (v.rule) setRule(v.rule); fx.set(v.fx); showAsset(); setLines(v.lines ?? []); };
  const body = () => { const v = values(); return { documentId: doc?.id ?? null, supplierName: v.name, supplierTaxId: v.tax, invoiceNo: v.no, date: v.date, moneyFormat: 'auto', kind: v.kind, lines: v.lines, vat: v.vat, total: v.total, expenseAccountCode: v.exp, paidAccountCode: v.pay, vatTreatment: v.rule, acknowledgePossibleDuplicate: ack.checked, ...(isAsset() ? { assetName: v.assetName, assetInUse: v.assetInUse, assetYears: v.exp === '1540' ? v.assetYears : '' } : {}), ...fx.value() }; };

  const sum = h('div', { class: 'sum', 'aria-live': 'polite' }); const issues = h('div'); const out = h('div'); const note = h('div');
  const showIssues = (list) => { clear(issues); for (const i of list) issues.append(msg(i.level === 'error' ? 'err' : 'warn', i.message)); ackBox.hidden = !list.some((i) => ['POSSIBLE_DUPLICATE', 'SIMILAR_INVOICE'].includes(i.code)) && !ack.checked; };
  let timer = null, seq = 0;
  const changed = () => {
    if (key) drafts.set(key, values()); showAsset();
    let net = 0, vat = 0, ok = true; for (const l of lines) { const a = money(l.n.value); if (a === null) { ok = false; continue; } net += a; vat += Math.round((a * Number(l.p.value)) / 100); }
    clear(sum); if (ok) sum.append(h('div', {}, h('span', {}, 'KDV\'siz'), fmt(net)), h('div', {}, h('span', {}, 'Hesaplanan KDV'), fmt(vat)), h('div', {}, h('span', {}, 'Hesaplanan toplam'), h('b', {}, fmt(net + vat) + (fx.foreign() ? ' ' + fx.name() : ''))), fx.eur(net + vat) === null ? '' : h('div', {}, h('span', {}, 'Deftere yaklaşık'), fmt(fx.eur(net + vat)) + ' €'));
    clearTimeout(timer); clear(issues);
    if (ok && f.name.value && f.date.value && money(f.vat.value) !== null && money(f.total.value) !== null) timer = setTimeout(async () => { const my = ++seq; try { const r = await call('POST', `/api/companies/${c.id}/invoices/check`, body()); if (my === seq) showIssues(r.issues); } catch (e) { if (my === seq) { clear(issues); fx.failed(e); issues.append(msg('warn', e.message)); } } }, 500);
  };
  let nameTyped = false;
  const suggest = async () => {
    if (!f.name.value.trim() && !f.tax.value.trim()) return;
    try { const { suggestion: s } = await call('GET', `/api/companies/${c.id}/supplier-suggestion?` + new URLSearchParams({ name: f.name.value, taxId: f.tax.value }));
      clear(note); if (!s) return;
      if (s.byTaxId && !nameTyped) f.name.value = s.name; // okuma harfi yanlış almış olabilir (ë/é); numara aynıysa kayıtlı ad
      if (accounts.some((a) => a.code === s.expenseAccountCode)) f.exp.value = s.expenseAccountCode;
      const r = RULES.find((x) => x[0] === s.vatRule);
      note.append(h('p', { class: 'small' }, 'Bu satıcının son faturasındaki gider hesabı seçildi.', r && s.vatRule !== 'suspect' ? [` KDV kararı o zaman "${r[1]}" idi. `, btn('Aynısını uygula', async () => { setRule(s.vatRule); changed(); }, 'link')] : '')); changed();
    } catch { /* öneri gelmezse form yine çalışır */ }
  };
  f.name.addEventListener('input', () => { nameTyped = true; }); f.name.addEventListener('change', suggest); f.tax.addEventListener('change', suggest);

  const readBox = h('div');
  const read = async () => {
    clear(readBox); readBox.append(h('p', { class: 'small', role: 'status' }, 'Belge okunuyor, 5-10 saniye sürebilir. Beklemeden de yazabilirsiniz.'));
    try {
      const r = await call('POST', `/api/companies/${c.id}/documents/${doc.id}/extract`, {}); clear(readBox); const F = r.fields; const put = { name: 'supplierName', tax: 'supplierTaxId', no: 'invoiceNo', date: 'date', vat: 'vat', total: 'total' }; let got = 0, weak = 0;
      const mark = (el, hint, x) => { got++; if (x.suspicious || x.confidence < 0.6 || x.derived) { weak++; el.classList.add('check'); if (hint) { hint.hidden = false; hint.textContent = tt(x.derived ? 'Belgede yazmıyor, hesaplandı.' : 'Okuma emin değil, belgeyle karşılaştırın.'); } el.addEventListener('input', () => { el.classList.remove('check'); if (hint) hint.hidden = true; }, { once: true }); } };
      for (const [k, src] of Object.entries(put)) if (F[src] && !f[k].value) { f[k].value = F[src].value; mark(f[k], hints[k], F[src]); }
      if (F.net18 && F.net8 && lines.length === 1 && !lines[0].n.value) { setLines([{ net: F.net18.value, vatPercent: 18 }, { net: F.net8.value, vatPercent: 8 }]); for (const l of lines) mark(l.n, null, F.net18); }
      else if (F.net && lines.length === 1 && !lines[0].n.value) { lines[0].n.value = F.net.value; mark(lines[0].n, null, F.net); const a = money(F.net.value), v = F.vat ? money(F.vat.value) : null; if (a && v !== null) for (const p of [18, 8, 0]) if (Math.abs(Math.round((a * p) / 100) - v) <= 2) lines[0].p.value = String(p); }
      readBox.append(h('p', { class: 'small' }, got === 0 ? 'Belgeden bilgi okunamadı, elle doldurun.' : `Belgeden ${got} alan dolduruldu.` + (weak ? ` Sarı işaretli ${weak} alanı kontrol edin.` : ' Onaylamadan önce belgeyle karşılaştırın.')));
      await suggest(); changed();
    } catch (e) { clear(readBox); readBox.append(msg('warn', e.message, ' ', btn('Yeniden dene', read, 'link'))); }
  };

  const approve = btn('Onayla ve deftere işle', async () => {
    try { const r = await post('POST', `/api/companies/${c.id}/invoices`, body()); clearTimeout(timer); seq++; if (key) drafts.delete(key); toast(`Fatura deftere işlendi. Fiş no ${r.entryNo}.`, async () => { await call('POST', `/api/companies/${c.id}/entries/${r.entryId}/void`, { reason: 'Onay hemen geri alındı' }); if (doc) go(`#/f/${c.id}/belge/${doc.id}`); else onDone(r); }); onDone(r); }
    catch (e) { if (Array.isArray(e.detail?.details)) showIssues(e.detail.details); else { fx.failed(e); out.append(msg('err', e.message)); } throw Object.assign(new Error('Kaydedilmedi. Yukarıdaki uyarıya bakın.'), {}); }
  }, '', out);
  approve.title = tt('Kısayol: Ctrl+Enter');
  const reject = doc ? btn('Geri gönder', async () => dialog('Belge geri gönderilsin mi?', (close) => {
    const r = inp({ list: 'red', maxlength: 300 });
    const send = (re) => async () => { await call('POST', `/api/companies/${c.id}/documents/${doc.id}/reject`, { reason: r.value, reupload: re }); drafts.delete(key); close(); toast(re ? 'Müşteriden yeni fotoğraf istendi.' : 'Belge reddedildi.'); onDone(null); };
    return { body: h('div', {}, field('Neden (müşteri telefonunda görür)', r), h('datalist', { id: 'red' }, ['Fotoğraf bulanık', 'Faturanın tamamı görünmüyor', 'Bu bir fatura değil', 'Başka firmaya ait'].map((x) => h('option', { value: x }))), h('label', { class: 'opt' }, h('input', { type: 'checkbox', id: 'tekrar', checked: true }), 'Müşteri yeniden çeksin')), ok: 'Geri gönder', onOk: () => send(document.getElementById('tekrar').checked)() };
  }), 'sec') : null;

  fill(initial ?? {}); if (!lines.length) addLine();
  const el = h('form', { class: 'form', onsubmit: (e) => e.preventDefault(), oninput: changed }, h('div', { class: 'in' }, readBox,
    h('div', { class: 'g2' }, wrap('name', 'Satıcı', 'full'), wrap('tax', 'Satıcının vergi/NUI numarası'), wrap('no', 'Fatura numarası'), wrap('date', 'Fatura tarihi'), field('Belge türü', f.kind), ...fx.nodes), fx.ackBox,
    h('h3', {}, 'Tutarlar'), h('table', { class: 'lines' }, h('thead', {}, h('tr', {}, h('th', {}, 'Kalem'), h('th', {}, 'KDV\'siz tutar'), h('th', {}, 'KDV'), h('th', {}, h('span', { class: 'printonly' }, 'Sil')))), tb), btn('Kalem ekle', async () => { addLine(); lines.at(-1).d.focus(); }, 'link'), sum,
    h('div', { class: 'g2' }, wrap('vat', 'Faturada yazan KDV'), wrap('total', 'Faturada yazan toplam')), issues, ackBox,
    h('h3', {}, 'Kayıt'), h('div', { class: 'g2' }, field('Gider ya da demirbaş hesabı', f.exp), field('Ödeme', f.pay)), assetBox, note, h('h3', {}, 'KDV kararı'), h('div', { class: 'rules', role: 'radiogroup', 'aria-label': 'KDV kararı' }, rules.map((x) => x[1])), out),
    h('div', { class: 'foot' }, approve, reject, alt));
  el.addEventListener('keydown', (e) => { if (e.key === 'Enter' && (e.ctrlKey || e.metaKey)) { e.preventDefault(); approve.click(); } else if (e.key === 'Enter' && e.target.tagName === 'INPUT') e.preventDefault(); });
  if (key && drafts.has(key)) { fill(drafts.get(key)); readBox.append(h('p', { class: 'small' }, 'Yarım kalan girişiniz geri getirildi.')); } else if (doc && !initial) void read();
  changed(); return el;
}

export const toForm = (p) => { const F = p.fx; const c = (o, e) => fmt(F ? o : e); return { kind: p.kind, name: p.supplierName, tax: p.supplierTaxId, no: p.invoiceNo, date: p.date, vat: c(F?.vatCents, p.statedVatCents), total: c(F?.totalCents, p.statedTotalCents), exp: p.expenseAccountCode, pay: p.paidAccountCode ?? '', rule: p.vatTreatment === 'unknown' ? 'suspect' : p.vatTreatment, fx: F ? { cur: F.currency, rate: String(F.rateMicro / 1e6).replace('.', ',') } : undefined,
  assetName: p.asset?.name ?? '', assetInUse: p.asset?.inUse ?? '', assetYears: p.asset?.rateBp && p.expenseAccountCode === '1540' ? String(Math.round(10000 / p.asset.rateBp)) : '', lines: p.lines.map((l, i) => ({ description: l.description, net: c(F?.lineCents[i], l.netCents), vatPercent: l.vatPercent })) }; };

/** Masa: solda belge, sağda form. Onaydan sonra sıradaki belgeye geçer (bütün firmalar, en eski önce). */
export async function deskView(body, id) {
  const c = company(); const { queue } = await call('GET', '/api/overview'); let doc = queue.find((d) => d.id === id && d.companyId === c.id);
  if (!doc) { const d = (await call('GET', `/api/companies/${c.id}/documents`)).documents.find((x) => x.id === id); if (!d) throw new Error('Belge bulunamadı'); if (d.status !== 'INCELEMEDE') return done(body, c, d); doc = d; }
  if (!can('entry')) return done(body, c, doc); // yalnız görme: form açılmaz
  const at = queue.findIndex((d) => d.id === id); const next = queue.length > 1 ? queue[(at + 1) % queue.length] : null; const prev = queue.length > 1 && at >= 0 ? queue[(at - 1 + queue.length) % queue.length] : null;
  const to = (d) => go(`#/f/${d.companyId}/belge/${d.id}`); const { previous, previousDaily } = await call('GET', `/api/companies/${c.id}/documents/${id}/previous`);
  const onDone = () => (next ? to(next) : go('#/bugun')), slot = h('div', { style: 'display:contents' });
  // Belge türü yanlış tanınmışsa ya da müşteri yanlış düğmeye bastıysa form elle değişir
  const show = async (z) => { const alt = btn(z ? 'Bu bir alış faturası' : 'Bu bir Z raporu', async () => show(!z), 'link'); const form = z ? zForm(c, { doc, initial: previousDaily, alt, onDone }) : await invoiceForm(c, { doc, initial: previous ? toForm(previous) : null, alt, onDone }); clear(slot); slot.append(form); };
  await show(previousDaily ? true : previous ? false : doc.z === true);
  body.append(h('div', { class: 'deskhead' }, btn('‹ Belgeler', async () => go(`#/f/${c.id}/belgeler`), 'sec'), h('div', { class: 't' }, h('b', {}, c.name), h('span', { class: 'mut' }, `  ${doc.z ? 'Z raporu' : 'Belge'} ${id}, ${day(doc.createdAt.slice(0, 10))} geldi`)), at >= 0 ? h('span', { class: 'mut' }, `${at + 1} / ${queue.length} bekleyen`) : null, prev ? btn('‹', async () => to(prev), 'sec') : null, next ? btn('›', async () => to(next), 'sec') : null),
    h('div', { class: 'desk' }, viewer(() => call('GET', `/api/companies/${c.id}/documents/${id}/file`), doc.mime), slot));
  for (const x of body.querySelectorAll('.deskhead button.sec:not(:first-child)')) x.setAttribute('aria-label', tt(x.textContent === '‹' ? 'Önceki belge' : 'Sonraki belge'));
}
function done(body, c, d) {
  body.append(h('div', { class: 'deskhead' }, btn('‹ Belgeler', async () => go(`#/f/${c.id}/belgeler`), 'sec'), h('div', { class: 't' }, h('b', {}, d.supplier || (d.z ? 'Z raporu' : `Belge ${d.id}`)), ' ', d.totalText ? h('span', { class: 'mut' }, d.totalText + ' €') : ''), d.status === 'INCELEMEDE' ? pill('warn', 'Onay bekliyor') : pill(d.status === 'ONAYLANDI' ? 'ok' : 'err', d.status === 'ONAYLANDI' ? 'Onaylandı' : d.detail || 'Geri gönderildi')),
    h('div', { class: 'desk solo', style: 'height:calc(100vh - 84px)' }, viewer(() => call('GET', `/api/companies/${c.id}/documents/${d.id}/file`), d.mime)));
}
