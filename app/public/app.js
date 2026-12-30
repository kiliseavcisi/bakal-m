// Büro paneli kabuğu: giriş, kenar menüsü, adres (#) yönlendirmesi.
import { h, clear, call, session, state, company, go, msg, field, inp, btn, sel, whenExpired, head, langSwitch, t, lang } from '/ui.js';
import { todayView, companiesView, docsView, phoneView, requestsView } from '/firmalar.js';
import { deskView } from '/inceleme.js';
import { tradeView, newPurchaseView, vatView } from '/isler.js';
import { ledgerView, reportsView, archiveView } from '/raporlar.js';
import { dailyView, salesFileView } from '/satis.js';
import { bankPage, assetsPage } from '/banka.js';
import { payrollView, filingView, asksView } from '/bordro.js';
import { AD } from '/i18n.js';
import { settingsView } from '/ayarlar.js';
import { refreshSub, subBanner } from '/abonelik.js';

const root = document.getElementById('app'); let seq = 0;
const FIRM = [['belgeler', 'Belgeler'], ['ticaret', 'Alış ve satış'], ['banka', 'Banka'], ['demirbas', 'Demirbaşlar'], ['bordro', 'Bordro'], ['kdv', 'KDV beyanı'], ['vergi', 'Vergi dairesi'], ['defter', 'Defter'], ['raporlar', 'Raporlar'], ['arsiv', 'Arşiv'], ['talepler', 'Belge talepleri'], ['istekler', 'Müşteri istekleri'], ['telefon', 'Müşteri telefonu']];
const VIEWS = { belgeler: docsView, belge: (b, id) => deskView(b, Number(id)), ticaret: tradeView, 'alis-yeni': newPurchaseView, 'gunluk-satis': dailyView, 'satis-dosya': salesFileView, banka: bankPage, demirbas: assetsPage, bordro: payrollView, vergi: filingView, istekler: asksView, kdv: vatView, defter: ledgerView, raporlar: reportsView, arsiv: archiveView, talepler: requestsView, telefon: phoneView };

function loginView(note = null) {
  seq++; clear(root); document.querySelectorAll('dialog').forEach((d) => d.close()); const out = h('div'); if (note) out.append(msg('warn', note));
  const email = inp({ type: 'email', value: 'muhasebeci@demo.local', autocomplete: 'username' }), pw = inp({ type: 'password', autocomplete: 'current-password' }), code = inp({ autocomplete: 'one-time-code', maxlength: 12 }); const cb = field('Telefonunuzdaki kod (veya kurtarma kodu)', code); cb.hidden = true;
  const b = btn('Giriş yap', async () => { try { const r = await call('POST', '/api/login', { email: email.value, password: pw.value, code: code.value }); session.set(r.token); await start(); } catch (e) { if (e.detail?.code === 'MFA_REQUIRED') { cb.hidden = false; code.focus(); out.append(msg('warn', e.message)); } else throw e; } }, '', out);
  root.append(h('main', { class: 'login', id: 'icerik' }, h('h1', {}, AD), h('p', { class: 'mut' }, 'Büro girişi'), h('form', { onsubmit: (e) => { e.preventDefault(); b.click(); } }, field('E-posta', email), field('Parola', pw), cb, b, h('button', { type: 'submit', hidden: true })), out, h('p', { class: 'small' }, 'Deneme sürümü, gerçek veri girmeyin. İlk parola program ilk açıldığında gösterilir.'), langSwitch(() => loginView()))); pw.focus();
}
async function start() {
  if (!session.get()) return loginView();
  const [cs, o] = await Promise.all([call('GET', '/api/companies'), call('GET', '/api/overview')]); state.companies = cs.companies; state.period ??= o.period; state.overview = o; await route();
}
async function route() {
  if (!session.get()) return;
  const my = ++seq; const [a = 'bugun', b, c, d, e] = location.hash.replace(/^#\//, '').split('/').filter(Boolean); document.querySelectorAll('dialog').forEach((x) => x.close());
  if (a === 'f') { if (!state.companies.some((x) => x.id === Number(b))) return go('#/bugun'); state.companyId = Number(b); } else if (!company()) state.companyId = state.companies[0]?.id ?? null;
  const page = a === 'f' ? c : a; const co = company(); const desk = a === 'f' && c === 'belge'; const body = h('main', { class: 'main' + (desk ? ' wide' : ''), id: 'icerik', tabindex: '-1' });
  const cnt = state.overview?.companies ?? []; const all = cnt.reduce((s, x) => s + x.waiting, 0); const me = cnt.find((x) => x.id === co?.id); const badge = { belgeler: me?.waiting ?? 0, istekler: me?.asks ?? 0 }; const link = (href, t, on, k) => h('a', { href, 'aria-current': on ? 'page' : false }, t, k ? h('b', {}, k) : null);
  const pick = sel(state.companies.map((x) => [x.id, x.name]), state.companyId, { 'aria-label': 'Çalışılan firma', onchange: (ev) => go(`#/f/${ev.target.value}/${a === 'f' && !['belge', 'alis-yeni'].includes(c) ? c : 'belgeler'}`) });
  const side = h('nav', { class: 'side', 'aria-label': 'Menü' }, h('div', { class: 'brand' }, AD), langSwitch(() => void route()), link('#/bugun', 'Bugün', page === 'bugun', all), link('#/firmalar', 'Firmalar', page === 'firmalar'),
    co ? [h('div', { class: 'pick' }, pick), FIRM.map(([k, t]) => link(`#/f/${co.id}/${k}`, k === 'kdv' && !co.vat ? 'Ay kapanışı' : t, a === 'f' && (c === k || (k === 'belgeler' && c === 'belge') || (k === 'ticaret' && ['alis-yeni', 'gunluk-satis', 'satis-dosya'].includes(c))), badge[k] ?? 0))] : null,
    h('div', { class: 'end' }, h('div', { class: 'demo' }, 'Deneme sürümü, gerçek veri girmeyin'), link('#/ayarlar', 'Ayarlar ve yedek', page === 'ayarlar'), h('button', { class: 'link', onclick: async () => { try { await call('POST', '/api/logout'); } catch { /* sunucuya ulaşılamasa da yerel oturum kapanır */ } session.set(null); loginView(); } }, 'Çıkış')));
  const y = root.querySelector('.side')?.scrollTop ?? 0; clear(root); root.append(h('div', { class: 'shell' }, side, body)); side.scrollTop = y; scrollTo(0, 0);
  const view = a === 'f' ? VIEWS[c] : { bugun: todayView, firmalar: companiesView, ayarlar: settingsView }[a];
  if (!view) return go('#/bugun');
  const wait = setTimeout(() => { if (!body.firstChild) body.append(h('p', { class: 'mut', role: 'status' }, 'Yükleniyor…')); }, 250);
  const tmp = h('div', { style: 'display:contents' });
  try { await Promise.all([refreshSub(), view(tmp, ...(a === 'f' ? [d, e] : [b, c]).filter((x) => x !== undefined))]); } catch (err) { if (my !== seq || !session.get()) return; if (!tmp.firstChild) tmp.append(head('Açılamadı')); tmp.append(msg('err', err.message), btn('Yeniden dene', async () => route(), 'sec')); }
  clearTimeout(wait); if (my !== seq) return; clear(body); body.append((a === 'ayarlar' ? null : subBanner()) ?? '', tmp); document.title = `${body.querySelector('h1')?.textContent ?? t('Belge')} · ${AD}`;
  call('GET', '/api/overview').then((o) => { if (my !== seq) return; state.overview = o; const w = o.companies.reduce((s, x) => s + x.waiting, 0); const m = o.companies.find((x) => x.id === co?.id); for (const [i, k] of [[0, w], [2, m?.waiting], [2 + FIRM.findIndex((x) => x[0] === 'istekler'), m?.asks]]) { const l = side.querySelectorAll('a')[i]; if (!l) continue; l.querySelector('b')?.remove(); if (k) l.append(h('b', {}, k)); } }).catch(() => {});
}
document.documentElement.lang = lang(); document.querySelector('.skip').textContent = t('İçeriğe geç');
addEventListener('hashchange', () => void route());
whenExpired(() => loginView('Oturumunuz sona erdi, yeniden giriş yapın.'));
start().catch((e) => { if (session.get()) { clear(root); root.append(h('main', { class: 'login' }, msg('err', e.message), btn('Yeniden dene', async () => location.reload()))); } });
