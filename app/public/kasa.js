// Kasa klasörü: kendiliğinden gelen satış dosyaları (docs/KASA_KLASORU_V8.md). Dosya gelir, muhasebeci onaylamadan deftere geçmez.
import { h, clear, call, keyed, state, company, go, reload, day, today, when, euro, msg, pill, empty, field, inp, table, td, n, btn, toast, dialog, head, plain, only, can } from '/ui.js';
import { salesPreview, modeBox } from '/satis.js';

const KIND = { ready: ['ok', 'Onaya hazır'], first: ['warn', 'İlk kez: sütunları kontrol edin'], later: ['', 'Gün bitmedi'], check: ['warn', 'Alınacak gün yok'], other: ['err', 'Başka firma'], error: ['err', 'Okunamadı'] };
const DONE = { done: ['ok', 'İşlendi'], dismissed: ['', 'Yok sayıldı'], replaced: ['', 'Yenisi geldi'], empty: ['', 'Hepsi zaten kayıtlı'] };
const url = (c, id = '') => `#/f/${c.id}/kasa-klasoru${id ? `/${id}` : ''}`;

export async function tillView(body, id = '') { return id ? fileView(body, Number(id)) : folderView(body); }

async function folderView(body) {
  const c = company(), k = await call('GET', `/api/companies/${c.id}/kasa`), s = k.status, old = s?.newest ? Math.floor((Date.now() - Date.parse(s.newest)) / 86_400_000) : 0;
  const look = btn('Şimdi bak', async () => { const r = (await call('POST', `/api/companies/${c.id}/kasa/scan`, {})).status; reload(); toast(r.problem || (r.settling ? 'Yeni dosya var; yazımı bitince, yaklaşık 20 saniye içinde listeye girer.' : 'Klasöre bakıldı.')); if (r.settling) { const at = location.hash; setTimeout(() => { if (location.hash === at && !document.querySelector('dialog')) reload(); }, 18_000); } }, 'sec');
  body.append(head('Kasa klasörü', `${c.name} · Kasa programının dosyaları kendiliğinden gelir, siz onaylamadan deftere geçmez.`, k.folder ? look : null, btn('‹ Satışlar', async () => go(`#/f/${c.id}/ticaret/satis`), 'sec')));
  if (!k.folder) body.append(can('accounting') ? folderForm(c, null) : msg('', 'Klasörü muhasebeci seçer.'));
  else body.append(s.problem ? msg('err', s.problem) : s.checkedAt ? msg('ok', `Klasör izleniyor. Son bakış ${when(s.checkedAt)}.`) : msg('warn', 'Klasöre henüz bakılmadı; bir dakika içinde bakılır.'), s.newest && old > 3 ? msg('warn', `Klasördeki en yeni dosya ${old} gün önceden kalma. Kasa programının dosya bıraktığını kontrol edin.`) : '', ...s.notes.map((x) => msg('warn', x)),
    h('p', { class: 'small', style: 'overflow-wrap:anywhere' }, h('b', {}, plain(k.folder.path)), h('br'), `${day(k.folder.since)} ve sonrası alınır.`, ' ', only('accounting', btn('Değiştir', async () => dialog('Kasa klasörü', (close) => { const f = folderForm(c, k.folder, close); return { body: f }; }), 'link')), ' ',
      only('accounting', btn('İzlemeyi durdur', async () => dialog('Klasör izlenmesin mi?', (close) => ({ body: h('p', {}, 'Yeni dosyalar kendiliğinden gelmez. Bekleyen dosyalar ve kayıtlı satışlar kalır, klasördeki dosyalara dokunulmaz.'), ok: 'İzlemeyi durdur', danger: true, onOk: async () => { await call('POST', `/api/companies/${c.id}/kasa/folder/remove`, {}); close(); reload(); } })), 'link'))));
  body.append(h('h2', {}, 'Onay bekleyen dosyalar'), k.waiting.length ? table(['Dosya', 'Geldi', 'Dönem', '>Gün', '>Toplam', 'Durum'], k.waiting.map((x) => h('tr', { class: 'go', onclick: () => go(url(c, x.id)) }, h('td', {}, h('a', { href: url(c, x.id) }, plain(x.filename))), td(when(x.foundAt), 'mut'), td(x.from ? (x.from === x.to ? day(x.from) : `${day(x.from)} – ${day(x.to)}`) : '', 'mut'), td(x.days || '', 'num'), x.days ? n(x.total) : td('', 'num'), h('td', {}, pill(...KIND[x.kind]), x.why ? h('div', { class: 'small' }, x.why) : '')))) : empty('Bekleyen dosya yok', k.folder ? 'Kasa programı klasöre dosya bırakınca burada görünür.' : 'Önce klasörü seçin.'),
    k.waitingCount > k.waiting.length ? h('p', { class: 'small' }, `En yeni ${k.waiting.length} dosya gösteriliyor, toplam ${k.waitingCount}.`) : '');
  if (k.handled.length) body.append(h('h2', {}, 'Önceki dosyalar'), table(['Dosya', 'Geldi', 'Sonuç', '>Satış', ''], k.handled.map((x) => h('tr', {}, td(plain(x.filename)), td(when(x.foundAt), 'mut'), h('td', {}, pill(...DONE[x.state])), td(x.sales || '', 'num'), h('td', { class: 'act' }, x.state === 'dismissed' && x.kept ? btn('Yeniden aç', async () => { await call('POST', `/api/companies/${c.id}/kasa/files/${x.id}/reopen`, {}); reload(); }, 'link') : '')))), h('p', { class: 'small' }, 'İşlenen dosyayı geri almak için "Kasa dosyası al" sayfasındaki "Dosyayı geri al" düğmesini kullanın; dosya yeniden buraya gelir.'));
}
function folderForm(c, now, close = null) {
  const path = inp({ maxlength: 400, value: now?.path ?? '', placeholder: 'C:\\Kasa\\Raporlar', spellcheck: false }), since = inp({ type: 'date', max: today(), value: now?.since ?? `${today().slice(0, 7)}-01` }), out = h('div'), pickDir = globalThis.masaustu?.klasorSec;
  return h('div', { class: 'in' }, close ? null : h('p', {}, 'Kasa programı günlük satış raporunu Excel (.xlsx) ya da CSV olarak bir klasöre kaydetsin; o klasörü burada seçin. Klasör dükkândaysa OneDrive ya da Google Drive ile bu bilgisayara paylaşın.'),
    h('div', { class: 'row' }, field('Klasör', path, 'w'), pickDir ? btn('Klasör seç', async () => { const p = await pickDir(); if (p) path.value = p; }, 'sec', out) : null), field('Hangi günden başlansın?', since, '', h('div', { class: 'hint' }, 'Bu günden öncesi alınmaz. Açılış bakiyesine giren ayları dışarıda bırakın.')),
    h('div', { class: 'row' }, btn('Kaydet ve izle', async () => { await call('POST', `/api/companies/${c.id}/kasa/folder`, { path: path.value, since: since.value }); close?.(); toast('Klasör izleniyor.'); reload(); }, '', out)), out);
}

async function fileView(body, id) {
  const c = company(), base = `/api/companies/${c.id}/kasa/files/${id}`, out = h('div'), post = keyed(), at = `#/f/${c.id}/ticaret/satis`; let p = await call('POST', `${base}/preview`, {}).catch((e) => ({ error: e.message, filename: '' })); const mode = modeBox(p.mode ?? 'daily', () => void draw({ mode: mode.value }));
  const drop = btn('Bu dosyayı yok say', async () => dialog('Dosya yok sayılsın mı?', (close) => ({ body: h('p', {}, 'Dosyadaki satışlar alınmaz. Sonra "Önceki dosyalar" listesinden yeniden açabilirsiniz.'), ok: 'Yok say', onOk: async () => { await call('POST', `${base}/dismiss`, {}); close(); go(url(c)); } })), 'sec');
  body.append(head(p.filename || 'Kasa dosyası', `${c.name} · Önce önizleme gösterilir, siz onaylamadan deftere geçmez.`, drop, btn('‹ Kasa klasörü', async () => go(url(c)), 'sec')));
  if (p.error) return body.append(msg('err', p.error));
  body.append(p.known ? '' : msg('warn', 'Bu düzende bir dosya ilk kez geliyor. Sütunları ve tutarları kontrol edin; onaylayınca sonraki dosyalar aynı düzenle okunur.'), h('div', { class: 'row' }, field('Dosyada ne var?', mode)), out);
  const draw = async (o) => { try { p = await call('POST', `${base}/preview`, o); show(); } catch (e) { clear(out); out.append(msg('err', e.message)); } };
  const show = () => salesPreview(out, p, { invoice: p.mode === 'invoice', zero: p.zeroBox, pay: p.pay, rerun: (mapping, moneyFormat) => draw({ mode: p.mode, mapping, moneyFormat }), commit: (o) => post('POST', `${base}/import`, { mode: p.mode, mapping: p.mapping, moneyFormat: p.moneyFormat, ...o }),
    done: (x) => { go(at); toast(`${x.added} satış deftere işlendi, toplam ${euro(x.total)}.`, can('accounting') ? async () => { await call('POST', `/api/companies/${c.id}/sales/batches/${x.batchId}/undo`, {}); reload(); } : undefined); }, cancel: () => go(url(c)) });
  show();
}
/** Satışlar sayfası ve Bugün için kısa bilgi. */
export function tillNote(c) {
  if (!c?.kasa && !c?.kasaProblem) return null; const a = h('a', { href: url(c) }, 'Kasa klasörü');
  return c.kasaProblem ? msg('err', a, ' ', c.kasaProblem) : msg('warn', a, ' ', `${c.kasa} dosya onay bekliyor`);
}
