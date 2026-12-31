// Mükellefin telefon sayfası: gelir gider özeti, bordro ve istekler (docs/BORDRO_MUKELLEF_ATK_V3.md §2C).
import { h, clear } from '/dom.js';
import { ASK, ASK_STATUS, DUE, addMonth, eur, monthLabel, slipRows, thisMonth, tr, when } from '/i18n.js';

/** view(box, tab) çizer; {stop} döner. Açıkken dakikada bir ve sekme öne gelince tazeler. */
export function finance(box, tab, { call, lang, onExpired }) {
  const t = (s) => tr(lang, s); let period = thisMonth(), slip = null, live = true, seq = 0, shown = '';
  const msg = (k, s) => h('div', { class: 'msg ' + k, role: k === 'err' ? 'alert' : 'status' }, t(s)); const note = h('div'), main = h('div'); clear(box); box.append(note, main);
  const item = (a, b, sub) => h('div', { class: 'item' }, h('div', {}, h('b', {}, a), sub ? h('span', { class: 'small' }, sub) : ''), h('span', { class: 'amt' }, b));
  const month = () => h('div', { class: 'month full' }, h('button', { type: 'button', 'aria-label': t('Önceki ay'), onclick: () => { period = addMonth(period, -1); void load(true); } }, '‹'), h('span', { 'aria-live': 'polite' }, monthLabel(lang, period)), h('button', { type: 'button', 'aria-label': t('Sonraki ay'), disabled: period >= thisMonth(), onclick: () => { period = addMonth(period, 1); void load(true); } }, '›'));
  const summary = async () => {
    const s = await call('GET', `/api/m/summary?period=${period}`); const max = Math.max(1, ...s.months.flatMap((m) => [m.income, m.expense]));
    return [month(), h('div', { class: 'three' }, [['Gelir', s.income], ['Gider', s.expense], ['Kalan', s.result]].map(([a, b]) => h('div', {}, h('span', {}, t(a)), h('b', { class: b < 0 ? 'neg' : '' }, eur(b))))), h('p', { class: 'small' }, t(s.final ? 'Ay kapandı, rakamlar kesin.' : 'Geçici rakamlar. Muhasebecin ayı kapatınca kesinleşir.')), s.waiting ? h('p', { class: 'small' }, `${t('Muhasebecinin henüz işlemediği belge sayısı')}: ${s.waiting}`) : '',
      h('h2', {}, t('Son 6 ay')), h('div', { class: 'six' }, s.months.map((m) => h('div', { class: 'mrow' }, h('span', {}, monthLabel(lang, m.period).split(' ')[0]), h('div', {}, [['inc', m.income], ['exp', m.expense]].map(([k, v]) => h('div', { class: 'mbar' }, h('i', { class: k, style: `width:${Math.max(0, Math.round((v / max) * 100))}%` }), h('span', {}, eur(v)))))))), h('p', { class: 'small key' }, h('i', { class: 'inc' }), t('Gelir'), h('i', { class: 'exp' }), t('Gider')),
      s.due.length ? [h('h2', {}, t('Yaklaşan ödemeler')), s.due.map((d) => item(t(DUE[d.kind]), d.amount === null ? '' : eur(d.amount), `${t('Son gün')} ${when(lang, d.date)}`))] : '',
      h('h2', {}, t('Durum')), s.vat ? item(t(s.vat.payable >= 0 ? 'Ödenecek KDV' : 'Alacak KDV'), eur(Math.abs(s.vat.payable))) : '', item(t('Alacaklarım'), eur(s.receivable)), item(t('Borçlarım'), eur(s.payable)), s.wages === null ? '' : item(t('Personel maliyeti'), eur(s.wages)),
      s.expenses.length ? [h('h2', {}, t('En büyük giderler')), s.expenses.map((x) => item(t(x.name), eur(x.amount)))] : '', h('p', { class: 'small' }, `${t('Güncellendi')}: ${when(lang, s.asOf)}`)];
  };
  const payroll = async () => {
    if (slip) return [h('div', { class: 'noprint' }, h('button', { class: 'link', onclick: () => { slip = null; void load(true); } }, `‹ ${t('Geri')}`)), h('section', { class: 'slip' }, h('div', { class: 'sliphead' }, h('b', {}, t('Bordro kâğıdı')), h('span', {}, monthLabel(lang, slip.period))), h('p', {}, h('b', {}, `${slip.l.firstName} ${slip.l.lastName}`), ` ${slip.l.personalNo}`), slipRows(slip.l).map(([a, b, k]) => h('div', { class: 'item' + (k ? ' tot' : '') }, h('span', {}, t(a)), h('span', { class: 'amt' }, eur(b))))), h('button', { class: 'alt noprint', onclick: () => print() }, t('Yazdır veya PDF'))];
    const { payrolls } = await call('GET', '/api/m/payrolls'); if (!payrolls.length) return [h('p', { class: 'mut' }, t('Henüz bordro yok.'))];
    if (!payrolls.some((p) => p.period === period)) period = payrolls[0].period; const x = await call('GET', `/api/m/payroll?period=${period}`);
    return [h('div', { class: 'chips' }, payrolls.map((p) => h('button', { type: 'button', class: 'sec', 'aria-pressed': String(p.period === period), onclick: () => { period = p.period; void load(true); } }, monthLabel(lang, p.period)))), item(t('Brüt ücret'), eur(x.gross)), item(t('Ödenecek net ücret'), eur(x.net)), item(t('Ücret vergisi ve emeklilik'), eur(x.tax + x.employeePension + x.employerPension)),
      h('h2', {}, `${x.lines.length} ${t('çalışan')}`), x.lines.map((l) => h('button', { class: 'item rowbtn', onclick: () => { slip = { l, period }; void load(true); scrollTo(0, 0); } }, h('div', {}, h('b', {}, `${l.firstName} ${l.lastName}`), h('span', { class: 'small' }, t('Bordro kâğıdı'))), h('span', { class: 'amt' }, `${eur(l.net)} ${t('net')} ›`)))];
  };
  const asks = async () => {
    const { asks: L } = await call('GET', '/api/m/asks'); const kind = h('select', { id: 'ik' }, Object.entries(ASK).map(([k, v]) => h('option', { value: k }, t(v)))), text = h('input', { id: 'in', maxlength: 500 }), out = h('div'), b = h('button', { type: 'submit' }, t('Gönder'));
    const file = (f) => h('button', { class: 'link', onclick: async () => { try { const r = await call('GET', `/api/m/file?id=${f.id}`); const a = h('a', { href: URL.createObjectURL(await r.blob()), download: f.name }); document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 5000); } catch (e) { fail(e); } } }, `${t('Dosyayı aç')}: ${f.name}`);
    return [h('h2', {}, t('Muhasebecinden iste')), h('form', { onsubmit: async (e) => { e.preventDefault(); if (b.disabled) return; b.disabled = true; clear(out); try { await call('POST', '/api/m/asks', { kind: kind.value, note: text.value }); text.value = ''; await load(true); clear(note); note.append(msg('ok', 'İsteğin muhasebecine ulaştı.')); } catch (x) { if (x.status === 401) return onExpired(); out.append(msg('err', x.message)); } finally { b.disabled = false; } } }, kind, h('div', { style: 'margin:12px 0' }, h('label', { for: 'in' }, t('Not (ör. hangi ay, kimin için)')), text), h('div', { style: 'display:grid' }, b)), out,
      h('h2', {}, t('İstekler')), L.length ? L.map((a) => { const [k, s] = ASK_STATUS[a.status]; return h('div', { class: 'item' }, h('div', {}, h('b', {}, t(ASK[a.kind])), h('span', { class: 'small' }, [when(lang, a.createdAt), a.note].filter(Boolean).join(' · ')), a.reply ? h('p', {}, a.reply) : '', a.files.map(file)), h('span', { class: 'pill ' + k }, t(s))); }) : h('p', { class: 'mut' }, t('Henüz istek yok.'))];
  };
  const fail = (e) => { if (e.status === 401) return onExpired(); clear(note); if (e.status === 403) clear(main); note.append(msg('err', shown && e.network ? 'Bağlantı yok. Son görülen rakamlar gösteriliyor.' : e.message), h('button', { class: 'sec alt', onclick: () => void load(true) }, t('Tekrar dene'))); };
  /** Zamanlı tazeleme yazı yazılırken veya kâğıt açıkken ekrana dokunmaz. */
  async function load(user) {
    if (!live || (!user && (document.hidden || slip || (tab === 'asks' && box.contains(document.activeElement) && document.activeElement.matches('input,select'))))) return; const my = ++seq;
    const want = `${tab}${period}`; if (user && shown && shown !== want) main.style.opacity = '.45';
    try { const v = await { summary, payroll, asks }[tab](); if (!live || my !== seq) return; const typed = tab === 'asks' && !user ? main.querySelector('#in')?.value : ''; clear(note); clear(main); main.append(...v.flat(3).filter((x) => x !== '' && x !== null)); if (typed) main.querySelector('#in').value = typed; shown = `${tab}${period}`; } catch (e) { if (live && my === seq) { if (shown !== want) { clear(main); if (tab !== 'asks') main.append(month()); shown = ''; } fail(e); } } finally { if (my === seq) main.style.opacity = ''; }
  }
  const timer = setInterval(() => void load(false), 60_000); const vis = () => void load(false); document.addEventListener('visibilitychange', vis); void load(true);
  return () => { live = false; clearInterval(timer); document.removeEventListener('visibilitychange', vis); };
}
