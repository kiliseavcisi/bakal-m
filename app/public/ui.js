// Büro paneli ortak parçaları: oturum, yönlendirme, tarih/tutar yazımı, kutu, bildirim, güvenli düğme.
import { h, clear, fmt, api, icon, useText, plain } from '/dom.js';
import { t, lang, setLang, csvText, LANGS } from '/dil.js';
export { h, clear, fmt, icon, plain, t, lang };
useText(t);

const KEY = 'tk';
export const session = { get: () => sessionStorage.getItem(KEY), set: (v) => (v ? sessionStorage.setItem(KEY, v) : sessionStorage.removeItem(KEY)) };
const raw = api(session.get);
let onExpired = () => {};
export const whenExpired = (f) => { onExpired = f; };
export async function call(method, path, body, file, key) {
  try { return await raw(method, path, body, file, key); }
  catch (e) { if (e.status === 401 && path !== '/api/login' && session.get()) { session.set(null); onExpired(); } if (e.detail?.code === 'NO_PERMISSION') raw('GET', '/api/me').then((m) => { state.me = m; }).catch(() => {}); /* yetki arada değişmiş olabilir */ throw e; }
}
/** Aynı içerik için aynı anahtar: çift tıklama veya kopan yanıt ikinci kayıt oluşturmaz; içerik değişirse anahtar da değişir. */
export function keyed() {
  let last = '', key = '';
  return (method, path, body) => {
    const j = path + JSON.stringify(body);
    if (j !== last) { last = j; key = [...crypto.getRandomValues(new Uint8Array(16))].map((x) => x.toString(16).padStart(2, '0')).join(''); }
    return call(method, path, body, undefined, key);
  };
}

export const state = { companies: [], companyId: null, period: null, overview: null, me: null };
/** Yetki yalnız düğme gizlemek içindir; asıl denetim sunucudadır (docs/KULLANICILAR_V8.md). 'yetki@all' bütün firmaları görmeyi de ister. */
export function can(perm) { const [p, all] = perm.split('@'); return Boolean(state.me?.perms.includes(p) && (!all || state.me.allCompanies)); }
export const only = (perm, node) => (can(perm) ? node : null);
export async function refreshMe() { state.me = await call('GET', '/api/me'); return state.me; }
export const company = () => state.companies.find((c) => c.id === state.companyId) || null;
export const go = (hash) => { if (location.hash === hash) dispatchEvent(new HashChangeEvent('hashchange')); else location.hash = hash; };
export const reload = () => dispatchEvent(new HashChangeEvent('hashchange'));

const MON = ['Ocak', 'Şubat', 'Mart', 'Nisan', 'Mayıs', 'Haziran', 'Temmuz', 'Ağustos', 'Eylül', 'Ekim', 'Kasım', 'Aralık']; const mon = (m) => t(MON[Number(m) - 1]);
export const monthName = (p, year = true) => mon(p.slice(5, 7)) + (year ? ' ' + p.slice(0, 4) : '');
export const today = () => { const d = new Date(); return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, '0')}-${String(d.getDate()).padStart(2, '0')}`; };
/** 2026-12-05 → 5 Aralık (başka yılsa yıl da yazılır) */
export function day(iso) { if (!iso) return ''; const y = iso.slice(0, 4); return `${Number(iso.slice(8, 10))} ${mon(iso.slice(5, 7))}` + (y === today().slice(0, 4) ? '' : ' ' + y); }
export const when = (iso) => { const d = new Date(iso); return `${d.getDate()} ${mon(d.getMonth() + 1)} ${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`; };
export const euro = (c) => fmt(c).replace('-', '−') + ' €';
export const num = (c) => fmt(c).replace('-', '−');
export const addMonth = (p, n) => { const m = Number(p.slice(0, 4)) * 12 + Number(p.slice(5, 7)) - 1 + n; return `${Math.floor(m / 12)}-${String((m % 12) + 1).padStart(2, '0')}`; };
export const lastDay = (p) => `${p}-${String(new Date(Number(p.slice(0, 4)), Number(p.slice(5, 7)), 0).getDate()).padStart(2, '0')}`;
/** Ekrandaki canlı toplam içindir; kaydı sunucu yeniden çözer. Belirsiz yazım (1.234) null döner. */
export function money(s) {
  s = String(s).replace(/[\s€]/g, ''); if (!/^\d[\d.,]*$/.test(s)) return null;
  const i = Math.max(s.lastIndexOf('.'), s.lastIndexOf(',')); if (i < 0) return Number(s) * 100;
  const f = s.slice(i + 1), w = s.slice(0, i); if (f.length < 1 || f.length > 2 || !/^(\d+|\d{1,3}([.,]\d{3})+)$/.test(w)) return null;
  return Number(w.replace(/[.,]/g, '')) * 100 + Number((f + '0').slice(0, 2));
}

export const msg = (kind, ...t) => h('div', { class: 'msg ' + kind, role: kind === 'err' ? 'alert' : 'status' }, ...t);
export const pill = (kind, t) => h('span', { class: 'pill ' + kind }, t);
export const empty = (title, ...t) => h('div', { class: 'empty' }, h('b', {}, title), ...t);
let fid = 0;
/** Etiketli alan. cls: s dar, w geniş, full tam satır */
export function field(label, input, cls = '', hint = null) { input.id ||= 'a' + ++fid; return h('div', { class: 'f ' + cls }, h('label', { for: input.id }, label), input, hint); }
export const inp = (a = {}) => h('input', { autocomplete: 'off', ...a });
export const sel = (opts, value, a = {}) => h('select', a, opts.map(([v, t]) => h('option', { value: v, selected: String(v) === String(value) }, t)));
export const amount = (a = {}) => inp({ inputmode: 'decimal', placeholder: '0,00', ...a });
export function table(heads, rows, a = {}) { // baş harfi '>' olan başlık sayısaldır
  return h('table', a, h('thead', {}, h('tr', {}, heads.map((x) => h('th', { class: x.startsWith('>') ? 'num' : '' }, x.replace('>', ''))))), h('tbody', {}, rows));
}
export const td = (v, cls = '') => h('td', { class: cls }, v);
export const n = (c) => td(num(c), 'num');

/** Düğme: iş bitene kadar kapanır (çift tıklama yok); hata `out` içinde görünür. */
export function btn(text, fn, cls = '', out = null) {
  const b = h('button', { type: 'button', class: cls }, text);
  b.addEventListener('click', async (ev) => {
    ev.stopPropagation(); if (b.disabled) return;
    b.disabled = true; b.classList.add('busy'); if (out) clear(out);
    try { await fn(b); } catch (e) { if (out) out.append(msg('err', e.message)); else toast(e.message); }
    finally { b.disabled = false; b.classList.remove('busy'); }
  });
  return b;
}
let tt = null;
export function toast(text, undo) {
  if (!can('accounting')) undo = null; // geri alma ters fiş yazar
  document.querySelector('.toast')?.remove(); clearTimeout(tt);
  const t = h('div', { class: 'toast', role: 'status' }, text, undo ? btn('Geri al', async () => { await undo(); t.remove(); }, 'link') : null);
  document.body.append(t); tt = setTimeout(() => t.remove(), undo ? 9000 : 5000);
}
/** Kutu açar. build(close, out) → { body, ok, onOk, danger } */
export function dialog(title, build, cls = '') {
  const d = h('dialog', { class: cls, 'aria-label': title }); const out = h('div'); const close = () => { d.close(); };
  const b = build(close, out); d.addEventListener('close', () => d.remove());
  const ok = b.ok ? btn(b.ok, async () => { await b.onOk(); }, b.danger ? 'danger' : '', out) : null;
  d.append(h('h2', {}, title), h('div', {}, b.body), out, h('div', { class: 'foot' }, btn(b.ok ? 'Vazgeç' : 'Kapat', close, 'sec'), ok));
  if (ok) d.addEventListener('keydown', (e) => { if (e.key === 'Enter' && e.target.tagName === 'INPUT' && !b.noEnter) { e.preventDefault(); ok.click(); } });
  document.body.append(d); d.showModal(); return d;
}
export const REASONS = ['Tutar yanlış girildi', 'Yanlış firmaya girildi', 'Mükerrer kayıt', 'KDV oranı yanlış'];
export function voidDialog(co, entryId, what, after) {
  dialog(`${what} iptal edilsin mi?`, (close) => {
    const r = inp({ list: 'nedenler', maxlength: 300 });
    return { body: h('div', {}, h('p', {}, 'Kayıt silinmez: ters fiş yazılır, ikisi de defterde görünür. KDV ve bakiyeler kendiliğinden düzelir.'), field('Neden', r), h('datalist', { id: 'nedenler' }, REASONS.map((x) => h('option', { value: t(x) })))),
      ok: 'İptal et', danger: true, onOk: async () => { const x = await call('POST', `/api/companies/${co}/entries/${entryId}/void`, { reason: r.value }); close(); toast(`İptal edildi. Ters fiş no ${x.entryNo}.`); await after?.(x); } };
  });
}
export function monthPicker(onChange) {
  const set = (k) => () => { state.period = addMonth(state.period, k); onChange(); };
  return h('div', { class: 'month' }, h('button', { type: 'button', 'aria-label': 'Önceki ay', onclick: set(-1) }, '‹'), h('span', { 'aria-live': 'polite' }, monthName(state.period)), h('button', { type: 'button', 'aria-label': 'Sonraki ay', onclick: set(1) }, '›'));
}
export const head = (title, sub, ...acts) => h('div', { class: 'head' }, h('div', {}, h('h1', {}, title), sub ? h('p', { class: 'mut' }, sub) : null), h('div', { class: 'acts' }, acts));
export async function save(path, name) {
  const r = await call('GET', path); const a = document.createElement('a'); const csv = lang() !== 'tr' && /\.csv(\?|$)/.test(path);
  a.href = URL.createObjectURL(csv ? new Blob(['\uFEFF' + csvText(await r.text())], { type: 'text/csv;charset=utf-8' }) : await r.blob()); a.download = name; document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 5000); return r;
}
export const RULE = { suspect: 'Karar bekliyor', deductible: 'İndirilebilir', car50: 'Araç, yarısı', none: 'İndirilemez' };
export const STATUS = { INCELEMEDE: ['warn', 'Onay bekliyor'], ONAYLANDI: ['ok', 'Onaylandı'], REDDEDILDI: ['err', 'Reddedildi'], YENIDEN_ISTENDI: ['err', 'Tekrar istendi'], YUKLENDI: ['', 'Yüklendi'] };
/** Kapanışın ilk eksik adımı, kısa etiket */
export function missing(s) {
  const st = s.steps.find((x) => !x.done); if (!st) return ['ok', 'Kapandı'];
  return { docs: ['warn', `${st.count} belge onay bekliyor`], requests: ['warn', `${st.count} belge bekleniyor`], vat: ['warn', `${st.count} KDV kararı`], sales: ['err', 'Satış girilmedi'], lock: ['ok', 'Kilitlenmeye hazır'] }[st.key];
}
/** Dil düğmesi: dilin kendi adını yazar, yanlış seçen geri dönebilsin. Doldurulmuş alan varsa önce sorar (docs/PANEL_DILI_V6.md §2E). */
export function langSwitch(redraw) {
  const put = (l) => { setLang(l); document.documentElement.lang = l; const s = document.querySelector('.skip'); if (s) s.textContent = t('İçeriğe geç'); redraw(); };
  const dirty = () => [...document.querySelectorAll('main input:not([type=password]):not([type=search]), main textarea')].some((e) => (e.type === 'checkbox' || e.type === 'radio' ? e.checked !== e.defaultChecked : e.dataset.ilk !== undefined && e.value !== e.dataset.ilk));
  return h('div', { class: 'dil', role: 'group', 'aria-label': 'Dil' }, LANGS.map(([l, name]) => h('button', { type: 'button', lang: l, 'aria-pressed': String(lang() === l), onclick: () => { if (lang() === l) return; if (dirty()) dialog('Dil değişsin mi?', (close) => ({ body: h('p', {}, 'Kaydetmediğiniz bilgiler silinir.'), ok: 'Dili değiştir', onOk: async () => { close(); put(l); } })); else put(l); } }, name)));
}
document.addEventListener('focusin', (e) => { if (/^(INPUT|TEXTAREA)$/.test(e.target.tagName) && e.target.dataset.ilk === undefined) e.target.dataset.ilk = e.target.value; });
