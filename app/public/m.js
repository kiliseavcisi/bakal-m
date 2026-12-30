// Müşterinin telefon tarayıcısı sayfası (/m). Arnavutça, Türkçe ve İngilizce.
import { h, clear, api, icon } from '/dom.js';
import { finance } from '/durum.js';
import { AD, DOC_STATUS, pickLang, tr, when } from '/i18n.js';

const mem = { get: (k) => { try { return localStorage.getItem(k); } catch { return null; } }, set: (k, v) => { try { v ? localStorage.setItem(k, v) : localStorage.removeItem(k); } catch { /* gizli sekme: oturum yalnız bu sayfa açıkken sürer */ } } };
let token = mem.get('dtk'); const call = api(() => token); const setToken = (v) => { token = v; mem.set('dtk', v); };
const root = document.getElementById('app'); let lang = pickLang(mem.get('dil'), navigator.language); const t = (s) => tr(lang, s);
const msg = (k, s) => h('div', { class: 'msg ' + k, role: k === 'err' ? 'alert' : 'status' }, t(s));
let redraw = () => {}, stop = () => {}, tab = 'send';
const langs = () => h('div', { class: 'lang', role: 'group', 'aria-label': 'Gjuha / Dil / Language' }, [['sq', 'Shqip'], ['tr', 'Türkçe'], ['en', 'English']].map(([k, n]) => h('button', { type: 'button', 'aria-pressed': String(lang === k), onclick: () => { lang = k; mem.set('dil', k); document.documentElement.lang = k; redraw(); } }, n)));

const ENDED = 'Oturumunuz kapandı, yeniden giriş yapın.';
async function start() {
  document.documentElement.lang = lang; if (!token) return loginView();
  try { const me = await call('GET', '/api/m/me'); mainView(me.companyName, me.finance, me.readOnly === true); }
  catch (e) { if (e.status === 401 || e.status === 403) { setToken(null); return loginView(ENDED); } clear(root); redraw = start; root.append(langs(), msg('err', e.message), h('button', { class: 'alt', onclick: start }, t('Tekrar dene'))); }
}
/** iPhone ve iPad: sayfayı ana ekrana ekleme ipucu; kapatılınca bir daha çıkmaz (docs/IPHONE_V9.md). */
function iosHint() {
  const ios = /iPhone|iPad|iPod/.test(navigator.userAgent) || (navigator.platform === 'MacIntel' && navigator.maxTouchPoints > 1); if (!ios || navigator.standalone || mem.get('ipucu')) return null;
  const box = h('div', { class: 'msg noprint' }, t('Uygulama gibi açmak için Safari\'de Paylaş düğmesine, sonra "Ana Ekrana Ekle"ye basın.'), ' ', h('button', { type: 'button', class: 'link', onclick: () => { mem.set('ipucu', '1'); box.remove(); } }, t('Tamam'))); return box;
}
function loginView(note = null) {
  stop(); tab = 'send';
  redraw = () => loginView(note); clear(root); const out = h('div'); if (note) out.append(msg('warn', note)); const see = h('input', { type: 'checkbox', onchange: () => { pw.type = see.checked ? 'text' : 'password'; } }); const user = h('input', { id: 'u', autocapitalize: 'none', autocomplete: 'username', spellcheck: 'false' }), pw = h('input', { id: 'p', type: 'password', autocomplete: 'current-password' }); const b = h('button', { type: 'submit' }, t('Giriş yap'));
  root.append(h('div', { class: 'top' }, h('img', { src: '/logo.svg', alt: AD, width: 102, height: 30 }), langs()), h('h1', {}, t('Giriş')), h('p', { class: 'mut' }, t('Kullanıcı adı ve parolayı muhasebeciniz verir.')), h('form', { onsubmit: async (e) => {
    e.preventDefault(); clear(out); if (b.disabled) return; if (!user.value.trim() || !pw.value.trim()) return out.append(msg('err', 'Kullanıcı adı ve parolayı girin.')); b.disabled = true;
    try { const r = await call('POST', '/api/device/login', { username: user.value, password: pw.value, label: navigator.userAgent.slice(0, 60) }); setToken(r.token); await start(); } catch (x) { out.append(msg('err', x.message)); } finally { b.disabled = false; } } },
    h('div', { style: 'margin:16px 0' }, h('label', { for: 'u' }, t('Kullanıcı adı')), user), h('div', { style: 'margin:16px 0' }, h('label', { for: 'p' }, t('Parola')), pw, h('label', { class: 'opt', style: 'margin-top:8px' }, see, t('Parolayı göster'))), out, h('div', { style: 'display:grid' }, b)), h('details', { style: 'margin-top:18px' }, h('summary', { style: 'min-height:44px;display:flex;align-items:center' }, t('Giremiyor musunuz?')), h('p', { class: 'mut' }, t('Parolanızı unuttuysanız muhasebecinizden yeni parola isteyin. Gönderdikleriniz silinmez.'))));
  const hint = iosHint(); if (hint) root.append(hint);
}
function mainView(name, fin, closed) {
  stop(); stop = () => {}; if (!fin) tab = 'send'; redraw = () => mainView(name, fin, closed); clear(root); const expired = () => { setToken(null); loginView(ENDED); };
  root.append(h('div', { class: 'top noprint' }, h('span', {}, name), langs()));
  if (fin) root.append(h('nav', { class: 'mtabs noprint', 'aria-label': t('Bölümler') }, [['send', t('Fatura')], ['summary', t('Durum')], ['payroll', t('Bordro')], ['asks', t('İstekler')]].map(([k, n]) => h('button', { type: 'button', 'aria-current': tab === k ? 'page' : false, onclick: () => { tab = k; redraw(); } }, n))));
  if (tab !== 'send') { const box = h('div'); root.append(box); stop = finance(box, tab, { call, lang, onExpired: expired }); return; } let req = null, kind = '', busy = false; const out = h('div'), lists = h('div');
  const cam = h('input', { type: 'file', accept: 'image/*', capture: 'environment', hidden: true }), pick = h('input', { type: 'file', accept: 'image/jpeg,image/png,application/pdf', multiple: true, hidden: true });
  const send = async (inp) => {
    const files = [...inp.files]; inp.value = ''; if (!files.length || busy) return; busy = true; const rq = req, kd = kind; req = null; kind = ''; let last = null, i = 0;
    for (const f of files) {
      clear(out); out.append(h('div', { class: 'msg warn', role: 'status' }, t('Yükleniyor…') + (files.length > 1 ? ` ${++i} / ${files.length}` : '')));
      try { if (f.size > 10 * 1024 * 1024) throw new Error('Dosya 10 MB sınırını aşıyor'); const r = await call('POST', '/api/m/documents?' + new URLSearchParams({ ...(rq ? { requestId: rq } : {}), ...(kd ? { kind: kd } : {}) }), undefined, f); if (last?.[0] !== 'ok') last = r.duplicate ? ['warn', 'Bu belge daha önce gönderilmiş.'] : ['ok', 'Gönderildi. Muhasebecin inceleyecek.']; }
      catch (e) { last = ['err', e.message]; if (e.status === 401) { busy = false; setToken(null); return loginView(ENDED); } break; }
    }
    busy = false; clear(out); if (last) out.append(msg(...last)); void load();
  };
  cam.addEventListener('change', () => void send(cam)); pick.addEventListener('change', () => void send(pick)); const shoot = (id, k = '') => () => { req = id; kind = k; cam.click(); };
  const load = async () => {
    try {
      const [d, r] = await Promise.all([call('GET', '/api/m/documents'), call('GET', '/api/m/requests')]); clear(lists); const open = r.requests.filter((x) => x.status !== 'closed');
      if (open.length) lists.append(h('h2', {}, t('Muhasebecin istiyor')), ...open.map((x) => h('div', { class: 'item' }, h('div', {}, h('b', {}, x.title), h('span', { class: 'small' }, [x.detail, x.dueDate ? `${t('Son gün')} ${when(lang, x.dueDate)}` : ''].filter(Boolean).join(' · '))), x.status === 'open' ? h('button', { class: 'sec', disabled: closed, onclick: shoot(x.id) }, t('Yükle')) : h('span', { class: 'pill ok' }, t('Geldi')))));
      lists.append(h('h2', {}, t('Gönderdiklerin')), ...(d.documents.length ? d.documents.map((x) => { const [k, s] = DOC_STATUS[x.status] ?? ['', x.status]; return h('div', { class: 'item' }, h('div', {}, h('b', {}, x.supplier || (x.z ? t('Z raporu') : `${t('Belge')} ${x.id}`)), h('span', { class: 'small' }, [when(lang, x.createdAt), x.total ? x.total + ' €' : '', x.detail].filter(Boolean).join(' · '))), h('span', { class: 'pill ' + k }, t(s))); }) : [h('p', { class: 'mut' }, t('Henüz fatura göndermedin.'))]));
    } catch (e) { if (e.status === 401) { setToken(null); return loginView(ENDED); } clear(lists); lists.append(msg('err', e.message), h('button', { class: 'sec alt', onclick: load }, t('Tekrar dene'))); }
  };
  root.append(h('h1', {}, t('Faturanı çek, gerisi bizde')), closed ? msg('warn', 'Muhasebecin şu an yeni belge ve istek alamıyor. Eski kayıtların duruyor.') : '', h('button', { class: 'bigbtn', disabled: closed, onclick: shoot(null) }, icon('camera'), t('Fatura çek')), h('button', { class: 'sec alt', disabled: closed, onclick: shoot(null, 'z') }, t('Z raporu çek (kasa gün sonu)')), h('button', { class: 'sec alt', disabled: closed, onclick: () => { req = null; kind = ''; pick.click(); } }, t('Dosyadan seç')), cam, pick, h('p', { class: 'small' }, t('Faturayı düz yere koyun, dört kenarı da görünsün.')), out, lists,
    h('div', { style: 'margin-top:26px' }, h('button', { class: 'link', onclick: async () => { try { await call('POST', '/api/m/logout'); } catch { /* yerelde yine çıkılır */ } setToken(null); loginView(); } }, t('Çıkış yap')))); void load();
}
void start();
