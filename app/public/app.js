// Büro paneli kabuğu: giriş, kenar menüsü, adres (#) yönlendirmesi.
import { h, clear, call, session, state, company, go, msg, field, inp, btn, sel, whenExpired, head, langSwitch, t, lang, can, refreshMe, plain } from '/ui.js';
import { todayView, companiesView, docsView, phoneView, requestsView } from '/firmalar.js';
import { deskView } from '/inceleme.js';
import { tradeView, newPurchaseView, vatView } from '/isler.js';
import { ledgerView, reportsView, archiveView } from '/raporlar.js';
import { dailyView, salesFileView } from '/satis.js';
import { tillView } from '/kasa.js';
import { bankPage, assetsPage } from '/banka.js';
import { invoicesView, newInvoiceView, quoteView, invoicePaper, quotePaper } from '/fatura.js';
import { stockView } from '/stok.js';
import { transferView } from '/gecis.js';
import { loginView as showLogin } from '/giris.js';
import { otherTaxView } from '/beyanlar.js';
import { payrollView, filingView, asksView } from '/bordro.js';
import { AD } from '/i18n.js';
import { summaryView, searchBox, menu, menuName, pagePerm } from '/ozet.js';
import { usersView, firstPassword } from '/kullanicilar.js';
import { settingsView } from '/ayarlar.js';
import { refreshSub, subBanner } from '/abonelik.js';

const root = document.getElementById('app'); let seq = 0;
const VIEWS = { ozet: summaryView, belgeler: docsView, belge: (b, id) => deskView(b, Number(id)), ticaret: tradeView, 'alis-yeni': newPurchaseView, 'gunluk-satis': dailyView, 'satis-dosya': salesFileView, 'kasa-klasoru': tillView, banka: bankPage, demirbas: assetsPage, bordro: payrollView, vergi: filingView, beyanlar: otherTaxView, istekler: asksView, kdv: vatView, defter: ledgerView, raporlar: reportsView, arsiv: archiveView, talepler: requestsView, telefon: phoneView, gecis: transferView, fatura: invoicesView, 'fatura-yeni': newInvoiceView, 'teklif-yeni': quoteView, 'fatura-kagit': invoicePaper, 'teklif-kagit': quotePaper, stok: stockView };

const loginView = (note = null) => { seq++; showLogin(root, start, note); };
async function start() {
  if (!session.get()) return loginView();
  const before = state.me?.id, me = await refreshMe(); if (before !== undefined && before !== me.id) return location.reload(); // başka kişi girdi: bellekteki yarım formlar silinsin
  if (me.mustChangePassword) { seq++; return firstPassword(root, start, () => loginView()); }
  const [cs, o] = await Promise.all([call('GET', '/api/companies'), call('GET', '/api/overview')]); state.companies = cs.companies; state.period ??= o.period; state.overview = o; await route();
}
async function route() {
  if (!session.get()) return;
  const my = ++seq; const [a = 'bugun', b, c, d, e] = location.hash.replace(/^#\//, '').split('/').filter(Boolean); document.querySelectorAll('dialog').forEach((x) => x.close());
  if (a === 'f') { if (!state.companies.some((x) => x.id === Number(b))) return go('#/bugun'); state.companyId = Number(b); } else if (!company()) state.companyId = state.companies[0]?.id ?? null;
  const page = a === 'f' ? c : a; const co = company(); const desk = a === 'f' && c === 'belge'; const body = h('main', { class: 'main' + (desk ? ' wide' : ''), id: 'icerik', tabindex: '-1' });
  const cnt = state.overview?.companies ?? []; const all = cnt.reduce((s, x) => s + x.waiting, 0); const me = cnt.find((x) => x.id === co?.id); const badge = { belgeler: me?.waiting ?? 0, istekler: me?.asks ?? 0, ticaret: can('entry') ? me?.kasa ?? 0 : 0 }; const link = (href, t, on, k, key = '') => h('a', { href, 'data-sayac': key, 'aria-current': on ? 'page' : false }, t, k ? h('b', {}, k) : null);
  const pick = sel(state.companies.map((x) => [x.id, x.name]), state.companyId, { 'aria-label': 'Çalışılan firma', onchange: (ev) => go(`#/f/${ev.target.value}/${a === 'f' && !['belge', 'alis-yeni'].includes(c) ? (/^(fatura|teklif)-/.test(c) ? 'fatura' : c) : 'ozet'}`) });
  const side = h('nav', { class: 'side', 'aria-label': 'Menü' }, h('div', { class: 'brand' }, h('img', { src: '/logo.svg', alt: AD, width: 102, height: 30 })), langSwitch(() => void route()), h('button', { type: 'button', class: 'arabtn', onclick: () => searchBox() }, h('span', {}, 'Ara'), h('kbd', {}, 'Ctrl K')), link('#/bugun', 'Bugün', page === 'bugun', all, 'bugun'), link('#/firmalar', 'Firmalar', page === 'firmalar'),
    co ? [h('div', { class: 'pick' }, pick), menu().map(([g, l]) => [g ? h('div', { class: 'grup' }, g) : null, l.map(([k, t]) => link(`#/f/${co.id}/${k}`, menuName(k, t, co), a === 'f' && (c === k || (k === 'belgeler' && c === 'belge') || (k === 'ticaret' && ['alis-yeni', 'gunluk-satis', 'satis-dosya', 'kasa-klasoru'].includes(c)) || (k === 'fatura' && /^(fatura|teklif)-/.test(c))), badge[k] ?? 0, k))])] : null,
    h('div', { class: 'end' }, h('div', { class: 'demo' }, 'Deneme sürümü, gerçek veri girmeyin'), can('office') ? link('#/kullanicilar', 'Kullanıcılar', page === 'kullanicilar') : null, link('#/ayarlar', 'Ayarlar ve yedek', page === 'ayarlar'), h('div', { class: 'small kim' }, plain(state.me?.name ?? '')), h('button', { class: 'link', onclick: async () => { try { await call('POST', '/api/logout'); } catch { /* sunucuya ulaşılamasa da yerel oturum kapanır */ } session.set(null); loginView(); } }, 'Çıkış')));
  const y = root.querySelector('.side')?.scrollTop ?? 0; clear(root); root.append(h('div', { class: 'shell' }, side, body)); side.scrollTop = y; scrollTo(0, 0);
  const view = a === 'f' ? (can(pagePerm(c)) ? VIEWS[c] : null) : { bugun: todayView, firmalar: companiesView, ayarlar: settingsView, kullanicilar: can('office') ? usersView : null }[a];
  if (!view) return go('#/bugun');
  const wait = setTimeout(() => { if (!body.firstChild) body.append(h('p', { class: 'mut', role: 'status' }, 'Yükleniyor…')); }, 250);
  const tmp = h('div', { style: 'display:contents' });
  try { await Promise.all([refreshSub(), view(tmp, ...(a === 'f' ? [d, e] : [b, c]).filter((x) => x !== undefined))]); } catch (err) { if (my !== seq || !session.get()) return; if (!tmp.firstChild) tmp.append(head('Açılamadı')); tmp.append(msg('err', err.message), btn('Yeniden dene', async () => route(), 'sec')); }
  clearTimeout(wait); if (my !== seq) return; clear(body); body.append((a === 'ayarlar' ? null : subBanner()) ?? '', tmp); document.title = `${body.querySelector('h1')?.textContent ?? t('Belge')} · ${AD}`;
  call('GET', '/api/overview').then((o) => { if (my !== seq) return; state.overview = o; const w = o.companies.reduce((s, x) => s + x.waiting, 0); const m = o.companies.find((x) => x.id === co?.id); for (const [i, k] of [['bugun', w], ['belgeler', m?.waiting], ['istekler', m?.asks], ['ticaret', m?.kasa]]) { const l = side.querySelector(`a[data-sayac=${i}]`); if (!l) continue; l.querySelector('b')?.remove(); if (k) l.append(h('b', {}, k)); } }).catch(() => {});
}
document.documentElement.lang = lang(); document.querySelector('.skip').textContent = t('İçeriğe geç');
addEventListener('hashchange', () => void route());
addEventListener('keydown', (e) => { if ((e.ctrlKey || e.metaKey) && !e.altKey && e.key.toLowerCase() === 'k' && root.querySelector('.side')) { e.preventDefault(); searchBox(); } });
whenExpired(() => loginView('Oturumunuz sona erdi, yeniden giriş yapın.'));
start().catch((e) => { if (session.get()) { clear(root); root.append(h('main', { class: 'login' }, msg('err', e.message), btn('Yeniden dene', async () => location.reload()))); } });
