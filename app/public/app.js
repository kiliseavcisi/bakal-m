import { h, clear, fmt, api, fileToBase64, download, icon, autoLabels } from '/dom.js';

const store = { get: () => sessionStorage.getItem('tk'), set: (v) => v ? sessionStorage.setItem('tk', v) : sessionStorage.removeItem('tk') };
const call = api(store.get);
const root = document.getElementById('app');
const outBtn = document.getElementById('out');
const state = { companies: [], companyId: null, tab: 'musteri' };

function msg(kind, text) { return h('div', { class: 'msg ' + kind, role: kind === 'err' ? 'alert' : 'status' }, text); }
document.getElementById('who').append(icon('logo', 'logo'));
autoLabels(root);
function errBox(e) { return msg('err', e.message || String(e)); }
function company() { return state.companies.find((c) => c.id === state.companyId) || null; }

outBtn.addEventListener('click', async () => { try { await call('POST', '/api/logout'); } catch {} store.set(null); location.reload(); });

async function start() {
  if (!store.get()) return loginView();
  try { await call('GET', '/api/me'); } catch { store.set(null); return loginView(); }
  outBtn.hidden = false;
  await loadCompanies();
  render();
}

function loginView() {
  clear(root);
  const out = h('div');
  const email = h('input', { type: 'email', value: 'muhasebeci@demo.local', autocomplete: 'username' });
  const pw = h('input', { type: 'password', autocomplete: 'current-password' });
  const go = async () => {
    clear(out);
    try { const r = await call('POST', '/api/login', { email: email.value, password: pw.value }); store.set(r.token); start(); }
    catch (e) { out.append(errBox(e)); }
  };
  pw.addEventListener('keydown', (e) => { if (e.key === 'Enter') go(); });
  root.append(h('div', { class: 'card', style: 'max-width:420px;margin:40px auto' },
    h('h2', {}, 'Büro girişi'), h('label', {}, 'E-posta'), email, h('label', {}, 'Parola'), pw,
    h('div', { style: 'margin-top:12px' }, h('button', { onclick: go }, 'Giriş')), out,
    h('p', { class: 'small' }, 'İlk kurulumda parola sunucu konsoluna yazılır.')));
}

async function loadCompanies() {
  state.companies = (await call('GET', '/api/companies')).companies;
  // Varsayılan aktif firma: en eski kayıtlı (tohum verisinde sunum firması); seçim sonradan listeden değişir
  if (!company()) state.companyId = state.companies.length ? Math.min(...state.companies.map((c) => c.id)) : null;
}

function render() {
  clear(root);
  const sel = h('select', { onchange: (e) => { state.companyId = Number(e.target.value); render(); } },
    state.companies.length ? state.companies.map((c) => h('option', { value: c.id, selected: c.id === state.companyId }, c.name)) : h('option', {}, '(firma yok)'));
  const tabs = [['musteri', 'Müşteriler'], ['belge', 'Gelen belgeler'], ['defter', 'Defter & raporlar'], ['arsiv', 'Arşiv (ibraz)'], ['talep', 'Talepler']];
  root.append(
    h('div', { class: 'row', style: 'margin-bottom:10px' }, h('div', {}, h('label', {}, 'Aktif firma (tüm işlemler bu firmaya yapılır)'), sel)),
    h('nav', { class: 'tabs', 'aria-label': 'Bölümler' }, tabs.map(([k, t]) => h('button', { class: state.tab === k ? 'on' : '', 'aria-current': state.tab === k ? 'page' : false, onclick: () => { state.tab = k; render(); } }, t))));
  const body = h('div'); root.append(body);
  const views = { musteri: customersView, belge: docsView, defter: ledgerView, arsiv: archiveView, talep: requestsView };
  views[state.tab](body).catch((e) => body.append(errBox(e)));
}

// ---------- Müşteriler ----------
async function customersView(body) {
  const list = h('div', { class: 'card' }, h('h2', {}, 'Müşteri firmalar'),
    h('table', {}, h('thead', {}, h('tr', {}, ['Ünvan', 'Vergi/NUI', 'KDV', ''].map((x) => h('th', {}, x)))),
      h('tbody', {}, state.companies.map((c) => h('tr', {}, h('td', {}, c.name), h('td', {}, c.taxId), h('td', {}, c.vat ? 'Evet' : 'Hayır'),
        h('td', {}, h('button', { class: 'sec', onclick: () => { state.companyId = c.id; render(); } }, 'Seç')))))));
  const nm = h('input', { placeholder: 'Ünvan' }); const tx = h('input', { placeholder: 'Vergi/NUI no' }); const o = h('div');
  const add = h('div', { class: 'card' }, h('h3', {}, 'Tek firma ekle'), h('div', { class: 'row' }, nm, tx,
    h('button', { onclick: async () => { clear(o); try { await call('POST', '/api/companies', { name: nm.value, taxId: tx.value }); await loadCompanies(); render(); } catch (e) { o.append(errBox(e)); } } }, 'Ekle')), o);
  body.append(list, add, importCard(), await invitesCard());
}

function importCard() {
  const out = h('div'); const file = h('input', { type: 'file', accept: '.csv,.xlsx,.txt' });
  let cur = null;
  const run = async (mapping) => {
    clear(out);
    const f = file.files[0]; if (!f) return out.append(msg('warn', 'Dosya seçin'));
    try {
      cur = { filename: f.name, contentBase64: await fileToBase64(f) };
      const r = await call('POST', '/api/companies/import/preview', { ...cur, mapping });
      showPreview(r);
    } catch (e) { out.append(errBox(e)); }
  };
  const showPreview = (r) => {
    clear(out);
    if (!r.preview) {
      out.append(msg('warn', 'Sütunlar otomatik eşlenemedi: ' + [...r.missingRequired, ...r.ambiguous].map((k) => r.fields[k].label).join(', ')), mappingForm(r, run));
      return;
    }
    const p = r.preview; const s = p.summary;
    out.append(msg(s.errors ? 'err' : 'ok', `Toplam ${s.total} · yeni ${s.new} · veritabanında var ${s.duplicateDb} · dosyada tekrar ${s.duplicateFile} · hatalı ${s.errors}`),
      ...p.warnings.map((w) => msg('warn', w)),
      h('table', {}, h('thead', {}, h('tr', {}, ['Satır', 'Durum', 'Ünvan', 'No', 'Not'].map((x) => h('th', {}, x)))),
        h('tbody', {}, p.rows.slice(0, 200).map((x) => h('tr', {}, h('td', {}, x.rowNo), h('td', {}, h('span', { class: 'pill ' + (x.status === 'new' ? 'ok' : x.status === 'error' ? 'err' : 'warn') }, x.status)),
          h('td', {}, x.data.name), h('td', {}, x.data.taxId), h('td', {}, [...x.errors, ...x.warnings].join('; ')))))),
      h('div', { style: 'margin-top:10px' }, h('button', { disabled: s.errors > 0 || s.new === 0, onclick: async () => {
        try { const a = await call('POST', '/api/companies/import/apply', { ...cur, mapping: r.mapping, confirmNewCount: s.new });
          clear(out); out.append(msg('ok', `${a.created} firma eklendi (parti #${a.batchId}).`), h('button', { class: 'sec', onclick: async () => { try { await call('POST', '/api/companies/import/undo', { batchId: a.batchId }); await loadCompanies(); render(); } catch (e) { out.append(errBox(e)); } } }, 'Bu içe aktarmayı geri al'));
          await loadCompanies();
        } catch (e) { out.append(errBox(e)); } } }, 'Onayla ve içe aktar (hatalı satır varsa yazılmaz)')));
  };
  return h('div', { class: 'card' }, h('h2', {}, 'Müşteri listesi içe aktar (Excel/CSV)'),
    h('p', { class: 'small' }, 'Başlıklar: Ünvan/Emri/Name, VKN/NUI/NIPT, KDV/TVSH, Adres, E-posta, Telefon. Önce kuru çalıştırma gösterilir; hatalıysa hiçbir şey yazılmaz.'),
    h('div', { class: 'row' }, file, h('button', { onclick: () => run(undefined) }, 'Önizle')), out);
}

function mappingForm(r, run) {
  const sels = {};
  const rows = Object.entries(r.fields).map(([k, spec]) => {
    const s = h('select', {}, h('option', { value: '' }, '— yok —'), r.headers.map((hd, i) => h('option', { value: i, selected: r.mapping[k] === i }, hd || `(sütun ${i + 1})`)));
    sels[k] = s; return h('div', {}, h('label', {}, spec.label + (spec.required ? ' *' : '')), s);
  });
  return h('div', { class: 'row' }, rows, h('button', { onclick: () => { const m = {}; for (const [k, s] of Object.entries(sels)) if (s.value !== '') m[k] = Number(s.value); run(m); } }, 'Eşlemeyi uygula'));
}

async function invitesCard() {
  const c = company(); const box = h('div', { class: 'card' }, h('h2', {}, 'Müşteri telefon hesabı (kullanıcı adı + parola)'));
  if (!c) { box.append(h('p', { class: 'mut' }, 'Önce firma seçin.')); return box; }
  const out = h('div'); const uname = h('input', { placeholder: 'Kullanıcı adı (ör. pellumbi.mutfak)', 'aria-label': 'Kullanıcı adı' });
  const info = await call('GET', `/api/companies/${c.id}/invites`);
  const lg = await call('GET', `/api/companies/${c.id}/customer-logins`);
  const showPw = (name, pw) => { clear(out); out.append(h('p', {}, 'Kullanıcı adı: ', h('b', {}, name)), h('div', { class: 'code' }, pw), h('p', { class: 'small' }, 'Parola bir daha gösterilmez. Müşteriye iletin; kaybederse "Parola sıfırla" ile yenisini üretin.')); };
  box.append(h('p', {}, 'Firma: ', h('b', {}, c.name), ' — müşteri bu bilgilerle telefon uygulamasına girer ve fatura fotoğrafı yükler.'),
    h('div', { class: 'row' }, uname, h('button', { onclick: async () => { try { const r = await call('POST', `/api/companies/${c.id}/customer-logins`, { username: uname.value }); showPw(r.username, r.password); } catch (e) { clear(out); out.append(errBox(e)); } } }, 'Hesap oluştur')), out,
    h('h3', {}, 'Hesaplar'), h('table', {}, h('tbody', {}, lg.logins.map((l) => h('tr', {}, h('td', {}, l.username), h('td', {}, l.disabledAt ? 'pasif' : 'etkin'),
      h('td', {}, h('button', { class: 'sec', onclick: async () => { try { const r = await call('POST', `/api/customer-logins/${l.id}/reset`, {}); showPw(l.username, r.password); } catch (e) { clear(out); out.append(errBox(e)); } } }, 'Parola sıfırla'),
        h('button', { class: 'sec', onclick: async () => { await call('POST', `/api/customer-logins/${l.id}/disable`, { disabled: !l.disabledAt }); render(); } }, l.disabledAt ? 'Etkinleştir' : 'Pasifleştir')))))),
    h('h3', {}, 'Bağlı cihazlar'), h('table', {}, h('tbody', {}, info.devices.map((d) => h('tr', {}, h('td', {}, '#' + d.id), h('td', {}, d.label), h('td', {}, d.revokedAt ? 'iptal' : 'etkin'),
      h('td', {}, !d.revokedAt ? h('button', { class: 'sec', onclick: async () => { await call('POST', `/api/devices/${d.id}/revoke`); render(); } }, 'Oturumu kapat') : ''))))));
  return box;
}

// ---------- Belgeler ----------
async function docsView(body) {
  const c = company(); if (!c) return body.append(msg('warn', 'Firma seçin'));
  const docs = (await call('GET', `/api/companies/${c.id}/documents`)).documents;
  const detail = h('div');
  body.append(h('div', { class: 'card' }, h('h2', {}, 'Gelen belgeler — ' + c.name),
    docs.length ? h('table', {}, h('thead', {}, h('tr', {}, ['#', 'Tarih', 'Durum', 'Tür', ''].map((x) => h('th', {}, x)))),
      h('tbody', {}, docs.map((d) => h('tr', {}, h('td', {}, d.id), h('td', {}, d.createdAt.slice(0, 16).replace('T', ' ')),
        h('td', {}, h('span', { class: 'pill ' + (d.status === 'INCELEMEDE' ? 'warn' : d.status === 'ONAYLANDI' ? 'ok' : 'err') }, d.status)), h('td', {}, d.mime),
        h('td', {}, d.status === 'INCELEMEDE' ? h('button', { onclick: () => reviewDoc(c, d, detail) }, 'İncele') : d.invoiceId ? 'Fatura #' + d.invoiceId : ''))))) : h('p', { class: 'mut' }, 'Belge yok.')), detail);
}

async function reviewDoc(c, d, detail) {
  clear(detail);
  const viewer = h('div', { class: 'viewer' }, 'Yükleniyor…');
  try {
    const r = await call('GET', `/api/companies/${c.id}/documents/${d.id}/file`); const blob = await r.blob(); const url = URL.createObjectURL(blob);
    clear(viewer); viewer.append(d.mime === 'application/pdf' ? h('iframe', { src: url, sandbox: '' }) : h('img', { src: url, alt: 'belge' }));
  } catch (e) { clear(viewer); viewer.append(errBox(e)); }
  const f = {}; const mk = (k, label, attrs = {}) => { f[k] = h('input', attrs); return h('div', {}, h('label', {}, label), f[k]); };
  const ocrOut = h('div');
  const runOcr = async () => {
    clear(ocrOut); ocrOut.append(h('span', { class: 'small' }, 'Okunuyor…'));
    try {
      const r = await call('POST', `/api/companies/${c.id}/documents/${d.id}/extract`, {});
      clear(ocrOut);
      const F = r.fields; const set = (inp, v) => { if (v !== undefined && !inp.value) inp.value = v; };
      set(f.name, F.supplierName?.value); set(f.tax, F.supplierTaxId?.value); set(f.no, F.invoiceNo?.value); set(f.date, F.date?.value);
      set(f.vat, F.vat?.value); set(f.total, F.total?.value);
      if (F.net && !lines[0].net.value) { lines[0].net.value = F.net.value; if (!lines[0].description.value) lines[0].description.value = 'OCR'; }
      fmtSel.value = 'eu';
      const keys = Object.keys(F); const shaky = keys.filter((k) => F[k].suspicious || F[k].confidence < 0.6);
      ocrOut.append(msg(shaky.length ? 'warn' : 'ok', `${r.engine}: ${keys.length} alan önerildi${r.cached ? ' (kayıtlı)' : ''}.` + (shaky.length ? ' Düşük güvenli/şüpheli: ' + shaky.join(', ') : '') + ' Hepsini belgeyle karşılaştırın.'));
      ocrOut.append(h('table', {}, h('tbody', {}, keys.map((k) => h('tr', {}, h('td', {}, k), h('td', {}, F[k].value), h('td', { class: 'num' }, Math.round(F[k].confidence * 100) + '%'), h('td', { class: 'small' }, F[k].suspicious ? 'şüpheli' : F[k].derived ? 'hesaplandı' : ''))))));
    } catch (e) { clear(ocrOut); ocrOut.append(errBox(e)); }
  };
  const lineBox = h('tbody'); const lines = [];
  const addLine = () => { const r = { description: h('input', { placeholder: 'Açıklama' }), net: h('input', { placeholder: 'Net', size: 10 }), pct: h('select', { 'aria-label': 'KDV oranı' }, [18, 8, 0].map((p) => h('option', { value: p }, '%' + p))) };
    lines.push(r); lineBox.append(h('tr', {}, h('td', {}, r.description), h('td', {}, r.net), h('td', {}, r.pct))); };
  addLine();
  const fmtSel = h('select', {}, h('option', { value: 'eu' }, '1.234,56 (Avrupa)'), h('option', { value: 'us' }, '1,234.56 (ABD)'), h('option', { value: 'auto' }, 'Otomatik (belirsizse hata)'));
  const exp = h('select', {}, h('option', { value: '5010' }, '5010 Mal alımı'), h('option', { value: '5020', selected: true }, '5020 Genel giderler'), h('option', { value: '5030' }, '5030 Kira/işletme'));
  const vatSel = h('select', {}, h('option', { value: 'suspect' }, 'Şüpheli (indirime alınmaz) — varsayılan'), h('option', { value: 'deductible' }, 'İndirilebilir (muhasebeci kararı)'));
  const ack = h('input', { type: 'checkbox' }); const out = h('div');
  const payload = () => ({ documentId: d.id, supplierName: f.name.value, supplierTaxId: f.tax.value, invoiceNo: f.no.value, date: f.date.value, moneyFormat: fmtSel.value,
    lines: lines.map((l) => ({ description: l.description.value, net: l.net.value, vatPercent: Number(l.pct.value) })), vat: f.vat.value, total: f.total.value, expenseAccountCode: exp.value, vatTreatment: vatSel.value, acknowledgePossibleDuplicate: ack.checked });
  const showIssues = (issues) => issues.forEach((i) => out.append(msg(i.level === 'error' ? 'err' : 'warn', i.message)));
  const check = async () => { clear(out); try { const r = await call('POST', `/api/companies/${c.id}/invoices/check`, payload()); if (!r.issues.length) out.append(msg('ok', 'Kontroller geçti.')); showIssues(r.issues); } catch (e) { out.append(errBox(e)); } };
  const approve = async () => { clear(out); try { const r = await call('POST', `/api/companies/${c.id}/invoices`, payload()); clear(detail); detail.append(msg('ok', `Onaylandı: fatura #${r.invoiceId}, fiş no ${r.entryNo}.`)); setTimeout(render, 1200); }
    catch (e) { out.append(errBox(e)); if (e.detail && Array.isArray(e.detail.details)) showIssues(e.detail.details); } };
  const reason = h('input', { placeholder: 'Gerekçe (müşteriye gösterilir)', size: 30 });
  const rej = (re) => async () => { clear(out); try { await call('POST', `/api/companies/${c.id}/documents/${d.id}/reject`, { reason: reason.value, reupload: re }); render(); } catch (e) { out.append(errBox(e)); } };
  detail.append(h('div', { class: 'card' }, h('h2', {}, `Belge #${d.id} incelemesi`), h('div', { class: 'grid2' }, viewer,
    h('div', {}, h('p', { class: 'small' }, 'OCR yalnız ÖNERİ üretir: değerleri belgeyle karşılaştırıp düzeltin. Satıcının faturadaki KDV tutarı esastır.'),
      h('div', { class: 'row' }, h('button', { class: 'sec', onclick: runOcr }, 'OCR çalıştır')), ocrOut,
      mk('name', 'Satıcı ünvanı'), mk('tax', 'Satıcı vergi/NUI no'), mk('no', 'Fatura no'), mk('date', 'Fatura tarihi (YYYY-AA-GG)', { placeholder: '2026-12-01' }),
      h('label', {}, 'Sayı biçimi'), fmtSel, h('h3', {}, 'Kalemler'), h('table', {}, lineBox), h('button', { class: 'sec', onclick: addLine }, '+ Kalem'),
      mk('vat', 'Faturadaki toplam KDV'), mk('total', 'Faturadaki genel toplam'), h('label', {}, 'Gider hesabı'), exp, h('label', {}, 'KDV indirimi'), vatSel,
      h('label', {}, ack, ' Numarasız / benzer fatura: olası mükerrer olduğunu biliyorum, farklı bir fatura'),
      h('div', { class: 'row', style: 'margin-top:10px' }, h('button', { class: 'sec', onclick: check }, 'Kontrol et'), h('button', { onclick: approve }, 'Onayla ve deftere işle')), out,
      h('h3', {}, 'Reddet / yeniden iste'), h('div', { class: 'row' }, reason, h('button', { class: 'sec', onclick: rej(true) }, 'Yeniden çekilsin'), h('button', { class: 'danger', onclick: rej(false) }, 'Reddet'))))));
}

// ---------- Arşiv / ibraz ----------
async function archiveView(body) {
  const c = company(); if (!c) return body.append(msg('warn', 'Firma seçin'));
  const today = new Date().toISOString().slice(0, 10);
  const from = h('input', { type: 'date', value: today.slice(0, 4) + '-01-01' }); const to = h('input', { type: 'date', value: today });
  const q = h('input', { placeholder: 'Satıcı, fatura no veya NUI', size: 28 }); const min = h('input', { placeholder: '0,00', size: 8 }); const max = h('input', { placeholder: '0,00', size: 8 });
  const res = h('div'); const viewer = h('div'); const out = h('div');
  const params = () => new URLSearchParams({ from: from.value, to: to.value, q: q.value, min: min.value, max: max.value }).toString();
  const open = async (r) => {
    clear(viewer);
    try {
      const resp = await call('GET', `/api/companies/${c.id}/invoices/${r.invoiceId}/document`); const blob = await resp.blob(); const url = URL.createObjectURL(blob);
      viewer.append(h('div', { class: 'card' }, h('h2', {}, `Fatura #${r.invoiceId} — orijinal belge`), h('p', { class: 'small' }, 'SHA-256 doğrulandı: ' + r.sha256),
        h('div', { class: 'viewer' }, blob.type === 'application/pdf' ? h('iframe', { src: url, sandbox: '' }) : h('img', { src: url, alt: 'fatura belgesi' })),
        h('div', { class: 'row' }, h('a', { class: 'btn', href: url, download: `fatura-${r.invoiceId}`, role: 'button' }, 'Orijinali indir'))));
      viewer.scrollIntoView({ behavior: 'smooth' });
    } catch (e) { viewer.append(errBox(e)); }
  };
  const search = async () => {
    clear(res); clear(out);
    try {
      const r = await call('GET', `/api/companies/${c.id}/archive?${params()}`);
      res.append(h('p', { class: 'small' }, `${r.total} fatura bulundu` + (r.total > r.rows.length ? ` (ilk ${r.rows.length} gösteriliyor)` : '')),
        r.rows.length ? h('table', {}, h('thead', {}, h('tr', {}, ['Tarih', 'Satıcı', 'Fatura no', 'Toplam', 'KDV', 'Fiş', 'Belge', ''].map((x, i) => h('th', { class: i === 3 || i === 4 ? 'num' : '' }, x)))),
          h('tbody', {}, r.rows.map((x) => h('tr', {}, h('td', {}, x.date), h('td', {}, x.supplier), h('td', {}, x.invoiceNo || '—'), h('td', { class: 'num' }, fmt(x.totalCents)), h('td', { class: 'num' }, fmt(x.vatCents)), h('td', {}, '#' + x.entryNo),
            h('td', {}, x.documentId ? h('span', { class: 'pill ok' }, x.mime.split('/')[1]) : h('span', { class: 'pill warn' }, 'belge yok')),
            h('td', {}, x.documentId ? h('button', { class: 'sec', onclick: () => open(x) }, 'Belgeyi aç') : ''))))) : h('p', { class: 'mut' }, 'Sonuç yok.'));
    } catch (e) { out.append(errBox(e)); }
  };
  const pack = async () => {
    clear(out);
    try {
      const resp = await call('GET', `/api/companies/${c.id}/archive/package?from=${from.value}&to=${to.value}`); const blob = await resp.blob();
      const a = document.createElement('a'); a.href = URL.createObjectURL(blob); a.download = `ibraz-${from.value}_${to.value}.zip`; document.body.append(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(a.href), 5000);
      out.append(resp.headers.get('X-Package-Complete') === 'true' ? msg('ok', 'İbraz paketi indirildi (tam).') : msg('warn', `Paket EKSİK: ${resp.headers.get('X-Package-Problems')} faturanın belgesi pakete konamadı. Ayrıntı: pakette EKSIK.txt ve index.csv.`));
    } catch (e) { out.append(errBox(e)); }
  };
  body.append(h('div', { class: 'card' }, h('h2', {}, `Fatura arşivi — ${c.name}`), h('p', { class: 'small' }, 'Onaylanan her faturanın orijinal belgesi değişmez saklanır. Vergi idaresi veya müşteri istediğinde buradan aranır, açılır ve paket olarak verilir.'),
    h('div', { class: 'row' }, h('div', {}, h('label', {}, 'Başlangıç'), from), h('div', {}, h('label', {}, 'Bitiş'), to), h('div', {}, h('label', {}, 'Ara'), q), h('div', {}, h('label', {}, 'En az €'), min), h('div', {}, h('label', {}, 'En çok €'), max),
      h('button', { onclick: search }, 'Ara'), h('button', { class: 'sec', onclick: pack }, 'İbraz paketi indir (ZIP)')), out), res, viewer);
  search();
}

// ---------- Defter ----------
async function ledgerView(body) {
  const c = company(); if (!c) return body.append(msg('warn', 'Firma seçin'));
  const [tb, entries, integ] = await Promise.all([call('GET', `/api/companies/${c.id}/reports/trial-balance`), call('GET', `/api/companies/${c.id}/entries`), call('GET', `/api/companies/${c.id}/integrity`)]);
  body.append(h('div', { class: 'card' }, h('h2', {}, 'Bütünlük kontrolü'),
    msg(integ.ledger.ok && integ.audit.ok ? 'ok' : 'err', `Defter: ${integ.ledger.ok ? 'tutarlı' : integ.ledger.problems.join('; ')} · Denetim zinciri: ${integ.audit.ok ? integ.audit.events + ' olay doğrulandı' : 'BOZUK (olay ' + integ.audit.brokenAt + ')'}`)));
  body.append(openingCard(c));
  body.append(h('div', { class: 'card' }, h('h2', {}, 'Mizan'), h('button', { class: 'sec', onclick: () => download(call, `/api/companies/${c.id}/reports/trial-balance.csv`, 'mizan.csv') }, 'CSV indir'),
    h('table', {}, h('thead', {}, h('tr', {}, ['Hesap', 'Ad', 'Borç', 'Alacak', 'Bakiye'].map((x, i) => h('th', { class: i > 1 ? 'num' : '' }, x)))),
      h('tbody', {}, tb.rows.map((r) => h('tr', {}, h('td', {}, r.code), h('td', {}, r.name), h('td', { class: 'num' }, fmt(r.debit)), h('td', { class: 'num' }, fmt(r.credit)), h('td', { class: 'num' }, fmt(r.balance)))),
        h('tr', {}, h('th', { colspan: 2 }, 'TOPLAM'), h('th', { class: 'num' }, fmt(tb.totalDebit)), h('th', { class: 'num' }, fmt(tb.totalCredit)), h('th', { class: 'num' }, tb.balanced ? '✔ dengeli' : '✖ DENGESİZ'))))));
  const per = h('input', { value: new Date().toISOString().slice(0, 7), size: 8, 'aria-label': 'KDV dönemi (YYYY-AA)' }); const vb = h('div');
  const loadVat = async () => { clear(vb); try { const r = await call('GET', `/api/companies/${c.id}/reports/vat-book?period=${encodeURIComponent(per.value)}`);
    vb.append(h('table', {}, h('thead', {}, h('tr', {}, ['Tarih', 'Satıcı', 'Fatura no', 'Matrah 8', 'Matrah 18', 'KDV (faturada)', 'KDV durumu', 'Toplam'].map((x) => h('th', {}, x)))),
      h('tbody', {}, r.rows.map((x) => h('tr', {}, h('td', {}, x.date), h('td', {}, x.supplier), h('td', {}, x.invoiceNo), h('td', { class: 'num' }, fmt(x.base8)), h('td', { class: 'num' }, fmt(x.base18)), h('td', { class: 'num' }, fmt(x.statedVat)), h('td', {}, x.treatment === 'deductible' ? 'indirilebilir' : 'şüpheli'), h('td', { class: 'num' }, fmt(x.total)))))),
      h('button', { class: 'sec', onclick: () => download(call, `/api/companies/${c.id}/reports/vat-book.csv?period=${encodeURIComponent(per.value)}`, `kdv-alis-${per.value}.csv`) }, 'CSV indir')); } catch (e) { vb.append(errBox(e)); } };
  body.append(h('div', { class: 'card' }, h('h2', {}, 'KDV alış defteri'), h('div', { class: 'row' }, per, h('button', { onclick: loadVat }, 'Getir')), vb));
  const lockP = h('input', { value: new Date().toISOString().slice(0, 7), size: 8, 'aria-label': 'Kilitlenecek dönem (YYYY-AA)' }); const lo = h('div');
  const setLock = (v) => async () => { clear(lo); try { await call('POST', `/api/companies/${c.id}/periods`, { period: lockP.value, locked: v }); lo.append(msg('ok', 'Tamam')); } catch (e) { lo.append(errBox(e)); } };
  body.append(h('div', { class: 'card' }, h('h2', {}, 'Dönem kilidi'), h('div', { class: 'row' }, lockP, h('button', { onclick: setLock(true) }, 'Kilitle'), h('button', { class: 'sec', onclick: setLock(false) }, 'Kilidi aç')), lo));
  body.append(h('div', { class: 'card' }, h('h2', {}, 'Son fişler'), entries.entries.length ? entries.entries.map((e) => h('div', { style: 'margin-bottom:8px' },
    h('b', {}, `${e.fiscalYear}/${e.entryNo}`), ` ${e.date} — ${e.description} `, h('span', { class: 'pill' }, e.sourceType),
    h('table', {}, h('tbody', {}, e.lines.map((l) => h('tr', {}, h('td', {}, l.code + ' ' + l.name), h('td', { class: 'num' }, l.debit ? fmt(l.debit) : ''), h('td', { class: 'num' }, l.credit ? fmt(l.credit) : ''))))))) : h('p', { class: 'mut' }, 'Fiş yok.')));
}

function openingCard(c) {
  const out = h('div'); const file = h('input', { type: 'file', accept: '.csv,.xlsx,.txt' });
  const date = h('input', { value: new Date().getFullYear() + '-01-01', size: 10 }); const ctl = h('input', { placeholder: 'Kontrol toplamı (isteğe bağlı)' });
  const fmtSel = h('select', {}, h('option', { value: 'eu' }, '1.234,56'), h('option', { value: 'us' }, '1,234.56'), h('option', { value: 'auto' }, 'Otomatik'));
  let cur = null;
  const run = async (mapping, apply) => {
    clear(out); const f = file.files[0]; if (!f) return out.append(msg('warn', 'Dosya seçin'));
    try {
      cur = { filename: f.name, contentBase64: await fileToBase64(f), cutoffDate: date.value, moneyFormat: fmtSel.value, controlTotal: ctl.value || null };
      if (apply) { const a = await call('POST', `/api/companies/${c.id}/opening/apply`, { ...cur, mapping }); out.append(msg('ok', `Açılış fişi yazıldı (no ${a.entryNo}); ${a.accountsCreated} yeni hesap açıldı.`)); setTimeout(render, 1200); return; }
      const r = await call('POST', `/api/companies/${c.id}/opening/preview`, { ...cur, mapping });
      if (!r.preview) { out.append(msg('warn', 'Sütunlar eşlenemedi'), mappingForm(r, (m) => run(m, false))); return; }
      const p = r.preview;
      out.append(msg(p.canApply ? 'ok' : 'err', `Borç ${fmt(p.totalDebit)} · Alacak ${fmt(p.totalCredit)} · Fark ${fmt(p.difference)} · Hatalı satır ${p.errorCount}${p.controlOk === null ? '' : p.controlOk ? ' · kontrol toplamı ✔' : ' · kontrol toplamı ✖'}`),
        ...p.warnings.map((w) => msg('warn', w)),
        h('table', {}, h('thead', {}, h('tr', {}, ['Satır', 'Kod', 'Ad', 'Borç', 'Alacak', 'Hata'].map((x) => h('th', {}, x)))),
          h('tbody', {}, p.rows.slice(0, 300).map((x) => h('tr', {}, h('td', {}, x.rowNo), h('td', {}, x.code), h('td', {}, x.name), h('td', { class: 'num' }, fmt(x.debit)), h('td', { class: 'num' }, fmt(x.credit)), h('td', {}, x.errors.join('; ')))))),
        h('button', { disabled: !p.canApply, onclick: () => run(r.mapping, true) }, 'Onayla: açılış fişini yaz'));
    } catch (e) { out.append(errBox(e)); }
  };
  return h('div', { class: 'card' }, h('h2', {}, 'Açılış mizanı içe aktar (Excel/CSV) — ' + c.name),
    h('p', { class: 'small' }, 'Sütunlar: Hesap kodu, Hesap adı, Borç, Alacak (veya Net bakiye). Borç toplamı = alacak toplamı değilse hiçbir şey yazılmaz. Firma başına bir kez.'),
    h('div', { class: 'row' }, file, h('div', {}, h('label', {}, 'Kesim tarihi'), date), h('div', {}, h('label', {}, 'Sayı biçimi'), fmtSel), h('div', {}, h('label', {}, 'Kontrol toplamı'), ctl), h('button', { onclick: () => run(undefined, false) }, 'Önizle')), out);
}

// ---------- Talepler ----------
async function requestsView(body) {
  const c = company(); if (!c) return body.append(msg('warn', 'Firma seçin'));
  const rs = (await call('GET', `/api/companies/${c.id}/requests`)).requests;
  const t = h('input', { placeholder: 'Ör. Kasım banka ekstresi', size: 34 }); const dd = h('input', { placeholder: 'Son tarih YYYY-AA-GG', size: 18 }); const dt = h('input', { placeholder: 'Açıklama', size: 40 }); const o = h('div');
  body.append(h('div', { class: 'card' }, h('h2', {}, 'Belge talebi — ' + c.name), h('div', { class: 'row' }, t, dt, dd, h('button', { onclick: async () => { clear(o); try { await call('POST', `/api/companies/${c.id}/requests`, { title: t.value, detail: dt.value, dueDate: dd.value }); render(); } catch (e) { o.append(errBox(e)); } } }, 'Talep aç')), o,
    h('table', {}, h('tbody', {}, rs.map((r) => h('tr', {}, h('td', {}, '#' + r.id), h('td', {}, r.title), h('td', {}, r.dueDate || ''), h('td', {}, h('span', { class: 'pill ' + (r.status === 'open' ? 'warn' : 'ok') }, r.status)),
      h('td', {}, r.status !== 'closed' ? h('button', { class: 'sec', onclick: async () => { await call('POST', `/api/companies/${c.id}/requests/${r.id}/close`); render(); } }, 'Kapat') : '')))))));
}

start();
