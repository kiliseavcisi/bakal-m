// Bugün ekranı, firma listesi, firma bilgileri, müşteri telefon hesabı, belge listesi, talepler, içe aktarma.
import { customerCard, phoneAddressBox } from '/giris.js';
import { h, clear, call, state, company, go, reload, day, today, monthName, num, euro, msg, pill, empty, field, inp, sel, table, td, n, btn, toast, dialog, monthPicker, head, missing, STATUS, when, t as tt, only, can } from '/ui.js';
import { tillNote } from '/kasa.js';
import { fileToBase64 } from '/dom.js';

const bar = (p) => h('span', {}, h('span', { class: 'bar', 'aria-hidden': 'true' }, h('i', { style: `width:${p}%` })), `%${p}`);
export async function todayView(body) {
  const o = await call('GET', `/api/overview?period=${state.period}`); state.overview = o; const cs = o.companies; const q = o.queue;
  if (!cs.length) { body.append(head('Hoş geldiniz', can('companies@all') ? 'Önce müşteri firmalarınızı ekleyin.' : 'Size açık firma yok. Büro yöneticinize başvurun.', only('companies@all', btn('Firma ekle', async () => companyDialog(null))), only('companies@all', btn('Excel\'den aktar', async () => go('#/firmalar/aktar'), 'sec')))); return; }
  freshen(q); const w = cs.reduce((s, c) => s + c.waiting, 0), und = cs.reduce((s, c) => s + (c.steps.find((x) => x.key === 'vat')?.count ?? 0), 0), closed = cs.filter((c) => c.locked).length;
  const vat = cs.find((c) => c.vat) ?? cs[0]; const left = vat.daysLeft; const late = cs.reduce((s, c) => s + c.overdueRequests, 0);
  body.append(head(w ? `${w} belge onay bekliyor` : 'Bekleyen belge yok', `${monthName(o.period)} ${vat.vat ? 'KDV beyanı' : 'kapanışı'} için son gün ${day(vat.due)}` + (left < 0 ? `, ${-left} gün geçti` : left <= 10 ? `, ${left} gün kaldı` : ''), monthPicker(reload), q.length ? only('entry', btn('İncelemeye başla', async () => go(`#/f/${q[0].companyId}/belge/${q[0].id}`))) : null),
    left < 0 && closed < cs.length ? msg('err', `${monthName(o.period)} için son gün geçti ve ${cs.length - closed} firma kapanmadı.`) : '',
    h('div', { class: 'strip' }, [['Bekleyen belge', w], ['Kapanan firma', `${closed} / ${cs.length}`], ['KDV kararı bekleyen', und], ['Süresi geçen talep', late], ['Müşteri isteği', cs.reduce((s, c) => s + c.asks, 0)]].map(([l, v]) => h('div', {}, h('span', {}, l), h('b', {}, v)))),
    h('h2', {}, `${monthName(o.period, false)} kapanışı`),
    table(['Firma', '>Belge', 'Sıradaki iş', 'Kapanış', '>Ödenecek KDV'], cs.map((c) => { const [k, t] = missing(c); return h('tr', { class: 'go', onclick: () => go(`#/f/${c.id}/ozet`) }, h('td', {}, h('a', { href: `#/f/${c.id}/ozet` }, c.name), c.asks ? h('div', { class: 'small' }, h('a', { href: `#/f/${c.id}/istekler`, onclick: (e) => e.stopPropagation() }, `${c.asks} isteği yanıt bekliyor`)) : '', can('filing') && c.edi?.count ? h('div', { class: 'small' }, h('a', { href: `#/f/${c.id}/beyanlar/calisan`, onclick: (e) => e.stopPropagation() }, c.edi.late ? `${c.edi.late} çalışanın EDI kaydı gecikti` : `${c.edi.count} çalışan EDI'ye bildirilecek`)) : '', can('entry') && (c.kasa || c.kasaProblem) ? h('div', { class: 'small', onclick: (e) => e.stopPropagation() }, tillNote(c)) : ''), td(c.waiting, 'num'), h('td', {}, pill(k, t)), h('td', {}, bar(c.percent)), c.vat ? n(c.payable) : td('mükellef değil', 'num mut')); })),
    h('p', { class: 'small' }, 'Eksi tutar, devletten alacak olduğunu gösterir. Bütün alış ve satışlar girilmeden tutar kesin değildir.'),
    h('h2', {}, 'Bekleyen belgeler'), q.length ? docTable(q.slice(0, 12), true) : empty('Hepsi tamam', 'Müşteriler telefondan fatura gönderince burada görünür.'), q.length > 12 ? h('p', { class: 'small' }, `En eski 12 belge gösteriliyor, toplam ${w}.`) : '');
}
/** Yeni gelen belge arka planda okunurken listeyi birkaç kez kendiliğinden tazeler (açık kutu varsa dokunmaz). */
let tries = 0, lastSet = '';
function freshen(docs) {
  const un = docs.filter((d) => d.status === 'INCELEMEDE' && !d.read).map((d) => d.id).join(); if (!un) return; if (un !== lastSet) { lastSet = un; tries = 0; } if (tries++ >= 4) return;
  const at = location.hash; setTimeout(() => { if (location.hash === at && !document.querySelector('dialog') && !document.hidden) reload(); }, 3500);
}
const docTable = (docs, withCo) => table(['Satıcı', ...(withCo ? ['Firma'] : []), 'Geldi', 'Durum', '>Toplam'], docs.map((d) => { const [k, t] = STATUS[d.status]; const url = `#/f/${d.companyId ?? state.companyId}/belge/${d.id}`;
  return h('tr', { class: 'go', onclick: () => go(url) }, h('td', {}, h('a', { href: url }, d.supplier || (d.z ? 'Z raporu' : `Belge ${d.id}`))), withCo ? td(d.company, 'mut') : null, td(day(d.createdAt.slice(0, 10)), 'mut'), h('td', {}, pill(k, t)), td(d.totalText || '', 'num')); }));

export async function docsView(body, tab) {
  const c = company(); const all = (await call('GET', `/api/companies/${c.id}/documents`)).documents; const wait = all.filter((d) => d.status === 'INCELEMEDE'); const list = tab === 'tumu' ? all : wait;
  freshen(wait); const file = h('input', { type: 'file', accept: 'image/jpeg,image/png,application/pdf', multiple: true, hidden: true }); const out = h('div');
  const send = async (files) => {
    let ok = 0; const bad = []; clear(out); let i = 0;
    for (const f of files) { clear(out); out.append(msg('warn', `Yükleniyor: ${++i} / ${files.length}`)); try { if (f.size > 10 * 1024 * 1024) throw new Error('10 MB üstünde'); const r = await call('POST', `/api/companies/${c.id}/documents`, undefined, f); if (r.duplicate) bad.push(`${f.name}: daha önce yüklenmiş`); else ok++; } catch (e) { bad.push(`${f.name}: ${e.message}`); if (e.network) break; } }
    if (bad.length) { clear(out); out.append(msg('warn', `${ok} belge yüklendi, ${bad.length} dosya alınmadı. ${bad.slice(0, 6).join('; ')}`), btn('Listeyi yenile', async () => reload(), 'sec')); } else { toast(`${ok} belge yüklendi.`); reload(); }
  };
  file.addEventListener('change', () => { if (file.files.length) void send([...file.files]); });
  const drop = h('div', { class: 'drop' }, h('span', {}, 'Fatura ya da Z raporu fotoğraflarını ve PDF\'leri buraya sürükleyin.'), btn('Dosya seç', async () => file.click(), 'sec'), file);
  drop.addEventListener('dragover', (e) => { e.preventDefault(); drop.classList.add('over'); }); drop.addEventListener('dragleave', () => drop.classList.remove('over'));
  drop.addEventListener('drop', (e) => { e.preventDefault(); drop.classList.remove('over'); if (e.dataTransfer.files.length) void send([...e.dataTransfer.files]); });
  body.append(head('Belgeler', c.name, only('entry', btn('Belgesiz alış gir', async () => go(`#/f/${c.id}/alis-yeni`), 'sec')), wait.length ? only('entry', btn('İncelemeye başla', async () => go(`#/f/${c.id}/belge/${wait.at(-1).id}`))) : null), only('entry', drop) ?? '', out,
    h('nav', { class: 'tabs', 'aria-label': 'Belge süzgeci' }, [['', `Onay bekleyen (${wait.length})`], ['tumu', `Tümü (${all.length})`]].map(([k, t]) => h('a', { href: `#/f/${c.id}/belgeler${k ? '/' + k : ''}`, 'aria-current': (tab || '') === k ? 'page' : false }, t))),
    list.length ? docTable(list) : empty(tab === 'tumu' ? 'Henüz belge yok' : 'Onay bekleyen belge yok', 'Müşteri telefondan gönderince ya da siz yükleyince burada görünür.'));
}

export async function companiesView(body, sub) {
  if (sub === 'aktar' && can('companies@all')) { body.append(head('Excel\'den firma aktar', 'Önce önizleme gösterilir. Hatalı satır varsa hiçbir şey yazılmaz.', btn('‹ Firmalar', async () => go('#/firmalar'), 'sec')), importBox()); return; }
  const q = inp({ type: 'search', placeholder: 'Firma adı veya vergi numarası', 'aria-label': 'Firma ara' }); const box = h('div');
  const draw = () => { const s = q.value.toLocaleLowerCase('tr'); const list = state.companies.filter((c) => (c.name + ' ' + c.taxId).toLocaleLowerCase('tr').includes(s)); clear(box);
    box.append(list.length ? table(['Firma', 'Vergi/NUI no', 'KDV', 'Telefon', ''], list.map((c) => h('tr', { class: 'go', onclick: () => go(`#/f/${c.id}/ozet`) }, h('td', {}, h('a', { href: `#/f/${c.id}/ozet` }, c.name)), td(c.taxId || '', 'mut'), td(c.vat ? 'Mükellef' : 'Mükellef değil', 'mut'), td(c.phone || '', 'mut'), h('td', { class: 'act' }, only('companies', btn('Düzenle', async () => companyDialog(c), 'link')))))) : empty('Eşleşen firma yok')); };
  q.addEventListener('input', draw); body.append(head('Firmalar', `${state.companies.length} firma`, only('companies@all', btn('Excel\'den aktar', async () => go('#/firmalar/aktar'), 'sec')), only('companies@all', btn('Firma ekle', async () => companyDialog(null)))), h('div', { style: 'max-width:380px;margin-bottom:10px' }, q), box); draw();
}
export function companyDialog(c) {
  dialog(c ? 'Firma bilgileri' : 'Firma ekle', (close) => {
    const f = Object.fromEntries(['name', 'taxId', 'address', 'email', 'phone'].map((k) => [k, inp({ value: c?.[k] ?? '' })])); const vat = h('input', { type: 'checkbox', checked: c ? Boolean(c.vat) : true });
    return { body: h('div', { class: 'g2' }, field('Ünvan', f.name, 'full'), field('Vergi/NUI no', f.taxId), field('Telefon', f.phone), field('Adres', f.address, 'full'), field('E-posta', f.email, 'full'), h('label', { class: 'opt full' }, vat, 'KDV mükellefi')), ok: 'Kaydet',
      onOk: async () => { const b = { ...Object.fromEntries(Object.entries(f).map(([k, i]) => [k, i.value])), vat: vat.checked }; const r = await call('POST', c ? `/api/companies/${c.id}/update` : '/api/companies', b); state.companies = (await call('GET', '/api/companies')).companies; close(); toast('Kaydedildi.'); if (c) reload(); else go(`#/f/${r.id}/telefon`); } };
  });
}
export async function phoneView(body) {
  const c = company(); const [lg, info] = await Promise.all([call('GET', `/api/companies/${c.id}/customer-logins`), call('GET', `/api/companies/${c.id}/invites`)]); const u = inp({ placeholder: 'ör. pellumbi.mutfak', maxlength: 60 }); const out = h('div'); const devs = info.devices.filter((d) => !d.revokedAt);
  const show = (name, pw) => customerCard(name, pw, () => reload());
  body.append(head('Müşteri telefonu', c.name + ' bu hesapla telefondan fatura gönderir, yetki verirseniz gelir giderini ve bordrosunu görür.', only('companies', btn('Firma bilgileri', async () => companyDialog(c), 'sec'))), h('h2', {}, 'Hesaplar'),
    lg.logins.length ? table(['Kullanıcı adı', 'Durum', 'Gelir gider ve bordro', ''], lg.logins.map((l) => h('tr', {}, td(l.username), h('td', {}, l.disabledAt ? pill('', 'Kapalı') : pill('ok', 'Açık')), h('td', {}, l.finance ? pill('ok', 'Görebilir') : pill('', 'Göremez'), btn(l.finance ? 'Kapat' : 'Aç', async () => financeDialog(l), 'link')), h('td', { class: 'act' }, btn('Yeni parola', async () => { const r = await call('POST', `/api/customer-logins/${l.id}/reset`, {}); await show(l.username, r.password); }, 'sec'), btn(l.disabledAt ? 'Hesabı aç' : 'Hesabı kapat', async () => { await call('POST', `/api/customer-logins/${l.id}/disable`, { disabled: !l.disabledAt }); reload(); }, 'link'))))) : empty('Henüz hesap yok', 'Aşağıdan bir kullanıcı adı yazıp hesap açın.'),
    h('div', { class: 'row' }, field('Yeni hesabın kullanıcı adı', u, 'w'), btn('Hesap aç', async () => { const r = await call('POST', `/api/companies/${c.id}/customer-logins`, { username: u.value }); await show(r.username, r.password); }, '', out)), out,
    h('h2', {}, 'Bağlı telefonlar'), devs.length ? table(['Telefon', 'Bağlandı', ''], devs.map((d) => h('tr', {}, td(d.label), td(when(d.createdAt), 'mut'), h('td', { class: 'act' }, btn('Oturumu kapat', async () => { await call('POST', `/api/devices/${d.id}/revoke`); reload(); }, 'sec'))))) : empty('Bağlı telefon yok'), await phoneAddressBox());
}

const financeDialog = (l) => dialog(l.finance ? 'Gelir gider ve bordro kapatılsın mı?' : 'Gelir gider ve bordro açılsın mı?', (close) => ({ body: h('p', {}, l.finance ? `${l.username} bundan sonra yalnız fatura gönderebilir. Değişiklik hemen geçerli olur.` : `${l.username} hesabıyla giren herkes firmanın gelirini, giderini, vergilerini ve bütün çalışanların maaşını görür. Yalnız firma sahibinin hesabında açın.`), ok: l.finance ? 'Kapat' : 'Aç', danger: Boolean(l.finance), onOk: async () => { await call('POST', `/api/customer-logins/${l.id}/finance`, { on: !l.finance }); close(); reload(); } }));

export async function requestsView(body) {
  const c = company(); const rs = (await call('GET', `/api/companies/${c.id}/requests`)).requests; const t = today();
  const st = (r) => r.status === 'closed' ? pill('', 'Kapandı') : r.status === 'open' ? (r.dueDate && r.dueDate < t ? pill('err', 'Süresi geçti') : pill('warn', 'Bekleniyor')) : pill('ok', 'Belge geldi');
  body.append(head('Belge talepleri', 'Müşteriden istediğiniz belgeler, telefonunda görünür.', only('entry', btn('Belge iste', async () => requestDialog(c.id)))),
    rs.length ? table(['İstenen', 'Son gün', 'Durum', ''], rs.map((r) => h('tr', {}, h('td', {}, h('b', {}, r.title), r.detail ? h('div', { class: 'small' }, r.detail) : ''), td(day(r.dueDate), 'mut'), h('td', {}, st(r)), h('td', { class: 'act' }, r.status !== 'closed' ? only('entry', btn('Kapat', async () => { await call('POST', `/api/companies/${c.id}/requests/${r.id}/close`); reload(); }, 'link')) : '')))) : empty('Talep yok', 'Eksik ekstre veya faturayı buradan isteyin.'));
}
export function requestDialog(selected) {
  dialog('Belge iste', (close) => {
    const p = monthName(state.period, false); const title = inp({ list: 'istek', maxlength: 120, value: tt(`${p} banka ekstresi`) }), det = inp({ maxlength: 1000 }), due = inp({ type: 'date', min: today() });
    const boxes = state.companies.map((c) => h('input', { type: 'checkbox', value: c.id, checked: selected === null || c.id === selected })); const all = btn('Hepsini seç', async () => { const v = boxes.some((b) => !b.checked); for (const b of boxes) b.checked = v; }, 'link');
    return { body: h('div', {}, h('div', { class: 'g2' }, field('Ne isteniyor', title, 'full'), field('Açıklama', det), field('Son gün', due)), h('datalist', { id: 'istek' }, ['banka ekstresi', 'enerji faturaları', 'kasa (Z) raporları', 'kira faturası'].map((x) => h('option', { value: tt(`${p} ${x}`) }))), h('h3', {}, 'Kimden'), h('div', { style: 'max-height:190px;overflow:auto' }, boxes.map((b, i) => h('label', { class: 'opt' }, b, state.companies[i].name))), all), ok: 'İste',
      onOk: async () => { const ids = boxes.filter((b) => b.checked).map((b) => Number(b.value)); if (!ids.length) throw new Error('En az bir firma seçin'); const r = await call('POST', '/api/requests/bulk', { companyIds: ids, title: title.value, detail: det.value, dueDate: due.value }); close(); toast(`${r.created} firmadan istendi.`); reload(); } };
  });
}

export function mapping(r, run) {
  const s = Object.fromEntries(Object.entries(r.fields).map(([k, spec]) => [k, [spec, sel([['', 'yok'], ...r.headers.map((x, i) => [i, x || `Sütun ${i + 1}`])], r.mapping[k] ?? '')]]));
  return h('div', {}, msg('warn', 'Sütunların hepsi tanınmadı. Hangi sütunun ne olduğunu seçin.'), h('div', { class: 'row' }, Object.values(s).map(([spec, x]) => field(spec.label + (spec.required ? ' (gerekli)' : ''), x)), btn('Devam et', async () => run(Object.fromEntries(Object.entries(s).filter(([, [, x]]) => x.value !== '').map(([k, [, x]]) => [k, Number(x.value)]))))));
}
function importBox() {
  const out = h('div'); const file = h('input', { type: 'file', accept: '.csv,.xlsx,.txt', id: 'dosya' });
  const run = async (map) => {
    clear(out); const f = file.files[0]; if (!f) throw new Error('Dosya seçin'); const cur = { filename: f.name, contentBase64: await fileToBase64(f) }; const r = await call('POST', '/api/companies/import/preview', { ...cur, mapping: map });
    if (!r.preview) { out.append(mapping(r, run)); return; }
    const p = r.preview, s = p.summary; const S = { new: ['ok', 'Eklenecek'], error: ['err', 'Hatalı'], duplicate_db: ['', 'Zaten kayıtlı'], duplicate_file: ['warn', 'Dosyada iki kez'] }; const e2 = h('div');
    out.append(msg(s.errors ? 'err' : 'ok', `${s.new} firma eklenecek. ${s.duplicateDb} zaten kayıtlı, ${s.duplicateFile} dosyada tekrar, ${s.errors} hatalı.`), ...p.warnings.map((w) => msg('warn', w)), table(['>Satır', 'Durum', 'Ünvan', 'Vergi/NUI no', 'Not'], p.rows.slice(0, 200).map((x) => h('tr', {}, td(x.rowNo, 'num'), h('td', {}, pill(...(S[x.status] ?? ['', x.status]))), td(x.data.name), td(x.data.taxId), td([...x.errors, ...x.warnings].join('; '), 'mut')))), p.rows.length > 200 ? h('p', { class: 'small' }, 'İlk 200 satır gösteriliyor.') : '');
    if (!s.errors && s.new) out.append(h('div', { class: 'row' }, btn(`${s.new} firmayı ekle`, async () => { const a = await call('POST', '/api/companies/import/apply', { ...cur, mapping: r.mapping, confirmNewCount: s.new }); state.companies = (await call('GET', '/api/companies')).companies; go('#/firmalar'); toast(`${a.created} firma eklendi.`, async () => { await call('POST', '/api/companies/import/undo', { batchId: a.batchId }); state.companies = (await call('GET', '/api/companies')).companies; reload(); }); }, '', e2)), e2);
  };
  return h('div', {}, h('p', { class: 'small' }, 'Tanınan başlıklar: Ünvan/Emri/Name, VKN/NUI/NIPT, KDV/TVSH, Adres, E-posta, Telefon.'), h('div', { class: 'row' }, field('Excel veya CSV dosyası', file, 'w'), btn('Önizle', async () => run(undefined), '', out)), out);
}
