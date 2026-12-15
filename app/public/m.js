import { h, clear, api, icon, autoLabels } from '/dom.js';
const store = { get: () => localStorage.getItem('dtk'), set: (v) => v ? localStorage.setItem('dtk', v) : localStorage.removeItem('dtk') };
const call = api(store.get);
const root = document.getElementById('app');
const outBtn = document.getElementById('out');
const msg = (k, t) => h('div', { class: 'msg ' + k, role: k === 'err' ? 'alert' : 'status' }, t);
document.getElementById('who').append(icon('logo', 'logo'));
autoLabels(root);
const LABEL = { YUKLENDI: 'Yüklendi', INCELEMEDE: 'İnceleniyor', ONAYLANDI: 'Onaylandı ✔', REDDEDILDI: 'Reddedildi', YENIDEN_ISTENDI: 'Yeniden çekin' };
const CLS = { INCELEMEDE: 'warn', ONAYLANDI: 'ok', REDDEDILDI: 'err', YENIDEN_ISTENDI: 'err', YUKLENDI: 'warn' };

outBtn.addEventListener('click', async () => { try { await call('POST', '/api/m/logout'); } catch {} store.set(null); location.reload(); });

async function start() {
  if (!store.get()) return loginView();
  try { const me = await call('GET', '/api/m/me'); outBtn.hidden = false; mainView(me.companyName); }
  catch { store.set(null); loginView(); }
}

function loginView() {
  clear(root);
  const code = h('input', { placeholder: 'XXXXX-XXXXX', 'aria-label': 'Davet kodu', inputmode: 'text', autocapitalize: 'characters', autocomplete: 'off', style: 'font-size:22px;letter-spacing:2px;width:100%;text-align:center' });
  const out = h('div');
  root.append(h('div', { class: 'card' }, h('h2', {}, 'Muhasebecinizin verdiği kodu girin'), code,
    h('div', { style: 'margin-top:12px' }, h('button', { onclick: async () => { clear(out); try { const r = await call('POST', '/api/device/redeem', { code: code.value, label: navigator.userAgent.slice(0, 60) }); store.set(r.token); start(); } catch (e) { out.append(msg('err', e.message)); } } }, 'Bağlan')), out));
}

async function mainView(name) {
  clear(root);
  const out = h('div'); const file = h('input', { type: 'file', accept: 'image/*,application/pdf', capture: 'environment', hidden: true });
  let reqId = null;
  const upload = async () => {
    const f = file.files[0]; if (!f) return; clear(out);
    if (f.size > 10 * 1024 * 1024) return out.append(msg('err', 'Dosya 10 MB üstünde; daha düşük çözünürlük deneyin'));
    out.append(msg('warn', 'Yükleniyor…'));
    try {
      const r = await call('POST', '/api/m/documents' + (reqId ? '?requestId=' + reqId : ''), undefined, f);
      clear(out); out.append(r.duplicate ? msg('warn', 'Bu fotoğraf daha önce yüklenmiş; tekrar kaydedilmedi.') : msg('ok', 'Yüklendi. Muhasebeciniz inceleyecek.'));
      file.value = ''; reqId = null; load();
    } catch (e) { clear(out); out.append(msg('err', e.message + ' — tekrar deneyin.')); }
  };
  file.addEventListener('change', upload);
  const listBox = h('div'); const reqBox = h('div');
  const load = async () => {
    try {
      const [d, r] = await Promise.all([call('GET', '/api/m/documents'), call('GET', '/api/m/requests')]);
      clear(reqBox); clear(listBox);
      const open = r.requests.filter((x) => x.status !== 'closed');
      reqBox.append(h('div', { class: 'card' }, h('h2', {}, 'Muhasebecinizin istedikleri'), open.length ? open.map((x) => h('div', { style: 'margin-bottom:10px' }, h('b', {}, x.title), x.dueDate ? h('span', { class: 'small' }, ' · son tarih ' + x.dueDate) : '', h('div', { class: 'small' }, x.detail),
        x.status === 'open' ? h('button', { class: 'sec', onclick: () => { reqId = x.id; file.click(); } }, 'Bu talep için belge yükle') : h('span', { class: 'pill ok' }, 'yanıtlandı'))) : h('p', { class: 'mut' }, 'Açık talep yok.')));
      listBox.append(h('div', { class: 'card' }, h('h2', {}, 'Yüklediklerim'), d.documents.length ? d.documents.map((x) => h('div', { class: 'docrow' }, '#' + x.id + ' · ' + x.createdAt.slice(0, 16).replace('T', ' ') + ' ',
        h('span', { class: 'pill ' + (CLS[x.status] || '') }, LABEL[x.status] || x.status), x.detail ? h('div', { class: 'small' }, x.detail) : '')) : h('p', { class: 'mut' }, 'Henüz belge yok.')));
    } catch (e) { clear(listBox); listBox.append(msg('err', e.message)); }
  };
  root.append(h('p', { class: 'mut' }, name), h('button', { class: 'bigbtn', onclick: () => { reqId = null; file.click(); } }, icon('camera'), 'Fatura fotoğrafı çek / seç'), file, out,
    h('p', { class: 'small' }, 'İpucu: faturayı düz bir yüzeye koyun, ışığa dönün, tüm kenarlar görünsün, yazılar net olsun.'), reqBox, listBox);
  load();
}
start();
