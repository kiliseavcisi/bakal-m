'use strict';
// ATK yardımlı gönderim kuralları (docs/SATIS_VE_ATK_V5.md §2D). Saf: Electron yok.
// Bu özellik hiçbir düğmeye basmaz, parola alanını okumaz, yazmaz; sayfa tanınmazsa hiçbir şey yapmaz.
const KINDS = ['payroll', 'purchases', 'sales', 'vat'];
const START = 'https://edeklarimi.atk-ks.org/';
const MARKS = { payroll: ['pagave'], purchases: ['blerje'], sales: ['shitje'] };
const PAGE = { payroll: 'Deklarimi i Pagave dhe Pensioneve', purchases: 'Libri i Blerjes', sales: 'Libri i Shitjes', vat: 'Deklarata e TVSH-së' };
const MONTHS = ['janar', 'shkurt', 'mars', 'prill', 'maj', 'qershor', 'korrik', 'gusht', 'shtator', 'tetor', 'nentor', 'dhjetor'];

/** Pencerede yalnız ATK'nın kendi adresleri açılır. testOrigin yalnız paketlenmemiş denemede kullanılır. */
function allowed(url, testOrigin = '') {
  try { const u = new URL(url); if (testOrigin && u.origin === testOrigin) return true; return u.protocol === 'https:' && !u.port && !u.username && (u.hostname === 'atk-ks.org' || u.hostname.endsWith('.atk-ks.org')); } catch { return false; }
}

/** Panelden gelen işi denetler; bilinmeyen alanı almaz. Hata varsa istisna. */
function cleanJob(j, bytes) {
  const bad = (m) => { throw new Error(m); }; const s = (v, n) => (typeof v === 'string' ? v.slice(0, n) : '');
  if (!j || !KINDS.includes(j.kind)) bad('Dosya türü tanınmadı.');
  if (!/^\d{4}-(0[1-9]|1[0-2])$/.test(j.period)) bad('Dönem geçersiz.');
  const taxId = s(j.taxId, 20).replace(/\s/g, ''); if (!/^\d{6,12}$/.test(taxId)) bad('Firmanın vergi numarası yazılı değil. Önce firma bilgilerine ekleyin.');
  if (!Number.isInteger(j.companyId) || !Number.isInteger(j.filingId)) bad('Onaylı dosya bulunamadı.');
  let data = null; if (j.kind !== 'vat') { data = Buffer.from(bytes ?? []); if (data.length < 100 || data.length > 10 * 1024 * 1024 || data.toString('latin1', 0, 2) !== 'PK') bad('Onaylı dosya okunamadı.'); }
  const lines = (Array.isArray(j.lines) ? j.lines : []).slice(0, 80).map((l) => ({ label: s(l?.label, 120), value: s(l?.value, 40) }));
  return { job: { companyId: j.companyId, filingId: j.filingId, kind: j.kind, period: j.period, taxId, company: s(j.company, 160), title: s(j.title, 80), periodName: s(j.periodName, 40), correction: j.correction === true, page: PAGE[j.kind], lines }, data, fileName: `${j.kind}-${j.period}.xlsx` };
}

/** ATK sayfasında çalışır (kendi kendine yeter, dışarıdan değişken kullanmaz). Yalnız okur. Parola alanının değerine bakmaz. */
function inspect(marks, taxId, forms) {
  const norm = (t) => (t || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/\s+/g, ' ');
  const seen = (e) => e.getClientRects().length > 0 && getComputedStyle(e).visibility !== 'hidden';
  const text = document.body ? document.body.innerText : ''; const flat = norm(text);
  const ro = [...document.querySelectorAll('input[readonly],input[disabled]')].filter((e) => e.type === 'text').map((e) => e.value).join(' ');
  const files = [...document.querySelectorAll('input[type=file]')].filter((e) => !e.disabled);
  // Tür, dosya alanına en yakın kutudaki yazıdan anlaşılır: menüde bütün türlerin adı geçebilir
  let kinds = []; for (let e = files.length === 1 ? files[0].parentElement : null; e && !kinds.length; e = e.parentElement) { const t = norm(e.innerText); kinds = Object.keys(marks).filter((k) => marks[k].some((m) => t.includes(m))); }
  const hit = []; [...document.querySelectorAll('select')].filter((e) => seen(e) && !e.disabled).forEach((e) => { const l = norm([e.id, e.name, e.getAttribute('aria-label'), ...[...(e.labels || [])].map((x) => x.innerText), e.closest('tr,.form-group,p,li')?.innerText.slice(0, 200)].filter(Boolean).join(' ')); if (!l.includes('periudh')) return; [...e.options].forEach((o, i) => { if (forms.includes(norm(o.text).trim())) hit.push({ s: [...document.querySelectorAll('select')].indexOf(e), i, on: e.selectedIndex === i }); }); });
  const ref = [...text.matchAll(/uniref[^\d]{0,40}?((?:[A-Z]{1,4}-?)?\d[\dA-Z-]{5,29})\b/gi)].map((m) => m[1]);
  return { password: [...document.querySelectorAll('input[type=password]')].some(seen), files: files.length, fileName: files.length === 1 && files[0].files[0] ? files[0].files[0].name : '', kinds, taxId: new RegExp(`(^|\\D)${taxId}(\\D|$)`).test(`${text} ${ro}`), period: hit, done: flat.includes('perfundoi me sukses'), ref: [...new Set(ref)].slice(0, 2) };
}
/** Dönem listesinde tek karşılığı seçer; sayfaya değiştiğini bildirir. */
function choose(s, i) { const e = document.querySelectorAll('select')[s]; e.selectedIndex = i; e.dispatchEvent(new Event('change', { bubbles: true })); return true; }

function periodForms(p) { const [y, m] = p.split('-'); const n = Number(m); return [`${m}/${y}`, `${n}/${y}`, `${m}-${y}`, `${y}-${m}`, `${y}/${m}`, `${m}.${y}`, `${MONTHS[n - 1]} ${y}`, `${y} ${MONTHS[n - 1]}`]; }

/** Beş koşul. Biri tutmazsa nedenini döner ve sayfaya dokunulmaz. */
function decide(url, f, job, testOrigin = '') {
  if (!allowed(url, testOrigin)) return 'Açık sayfa ATK\'nın sayfası değil.';
  if (!f || typeof f !== 'object') return 'Sayfa okunamadı.';
  if (f.password) return 'Önce ATK hesabına kendiniz giriş yapın.';
  if (f.files !== 1) return f.files ? 'Bu sayfada birden çok dosya alanı var, hangisi olduğundan emin olamadım.' : `Bu sayfada dosya alanı yok. "${job.page}" yükleme sayfasını açın.`;
  if (f.kinds?.length !== 1 || f.kinds[0] !== job.kind) return `Bu sayfanın "${job.page}" yükleme sayfası olduğundan emin olamadım.`;
  if (!f.taxId) return `Sayfada bu firmanın vergi numarası (${job.taxId}) görünmüyor. Başka firmanın hesabında olabilirsiniz.`;
  return '';
}
module.exports = { START, MARKS, allowed, cleanJob, inspect, choose, periodForms, decide };
