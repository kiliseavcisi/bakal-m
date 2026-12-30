'use strict';
// ATK yardımlı gönderim kuralları (docs/SATIS_VE_ATK_V5.md §2D). Saf: Electron yok.
// Bu özellik hiçbir düğmeye basmaz, parola alanını okumaz, yazmaz; sayfa tanınmazsa hiçbir şey yapmaz.
const FILE_KINDS = ['payroll', 'purchases', 'sales', 'wht']; const BOX_KINDS = ['vat', 'quarter', 'rent', 'annual']; // dosya yerleştirilen ve kutusu doldurulan beyanlar
const START = 'https://edeklarimi.atk-ks.org/';
const MARKS = { payroll: ['pagave'], purchases: ['blerje'], sales: ['shitje'], wht: ['burim'] };
const PAGE = { payroll: 'Deklarimi i Pagave dhe Pensioneve', purchases: 'Libri i Blerjes', sales: 'Libri i Shitjes', vat: 'Deklarata e TVSH-së', wht: 'Tatimi në burim', quarter: 'Deklarata tremujore', rent: 'Të ardhurat nga qiraja', annual: 'Deklarata vjetore' };
const PERIOD = { quarter: /^20\d\d-Q[1-4]$/, rent: /^20\d\d-Q[1-4]$/, annual: /^20\d\d$/ };
const MONTHS = ['janar', 'shkurt', 'mars', 'prill', 'maj', 'qershor', 'korrik', 'gusht', 'shtator', 'tetor', 'nentor', 'dhjetor'];

/** Pencerede yalnız ATK'nın kendi adresleri açılır. testOrigin (prova ya da paketlenmemiş deneme) verilirse yalnız o açılır, ATK da kapalıdır. */
function allowed(url, testOrigin = '') {
  try { const u = new URL(url); if (testOrigin) return u.origin === testOrigin; return u.protocol === 'https:' && !u.port && !u.username && (u.hostname === 'atk-ks.org' || u.hostname.endsWith('.atk-ks.org')); } catch { return false; }
}

/** Panelden gelen işi denetler; bilinmeyen alanı almaz. Hata varsa istisna. */
function cleanJob(j, bytes) {
  const bad = (m) => { throw new Error(m); }; const s = (v, n) => (typeof v === 'string' ? v.slice(0, n) : '');
  if (!j || ![...FILE_KINDS, ...BOX_KINDS].includes(j.kind)) bad('Dosya türü tanınmadı.');
  if (!(PERIOD[j.kind] ?? /^\d{4}-(0[1-9]|1[0-2])$/).test(j.period)) bad('Dönem geçersiz.'); const boxed = BOX_KINDS.includes(j.kind);
  const form = PERIOD[j.kind] ? s(j.form, 2) : ''; if (PERIOD[j.kind] && !/^(QS|IS|QL|IL|IR|CD|PD)$/.test(form)) bad('Beyan formu tanınmadı.');
  const taxId = s(j.taxId, 20).replace(/\s/g, ''); if (!/^\d{6,12}$/.test(taxId)) bad('Firmanın vergi numarası yazılı değil. Önce firma bilgilerine ekleyin.');
  if (!Number.isInteger(j.companyId) || !Number.isInteger(j.filingId)) bad('Onaylı dosya bulunamadı.');
  let data = null; if (!boxed) { data = Buffer.from(bytes ?? []); if (data.length < 100 || data.length > 10 * 1024 * 1024 || data.toString('latin1', 0, 2) !== 'PK') bad('Onaylı dosya okunamadı.'); }
  const lines = (Array.isArray(j.lines) ? j.lines : []).slice(0, 80).map((l) => ({ label: s(l?.label, 120), value: s(l?.value, 40), box: (form ? l?.box === true : /\[[0-9A-Z]{1,3}[a-c]?\]/.test(s(l?.label, 120))) && Number.isSafeInteger(l?.cents), cents: Number.isSafeInteger(l?.cents) ? l.cents : 0 }));
  return { job: { companyId: j.companyId, filingId: j.filingId, kind: j.kind, form, period: j.period, taxId, company: s(j.company, 160), title: s(j.title, 80), periodName: s(j.periodName, 40), correction: j.correction === true, lang: ['sq', 'en'].includes(j.lang) ? j.lang : 'tr', page: form ? `${PAGE[j.kind]} (${form})` : PAGE[j.kind], lines }, data, fileName: `${j.kind}-${j.period}.xlsx` };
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
  const own = files[0]; const key = own ? norm([own.id, own.name].join('|')) : '';
  return { key, password: [...document.querySelectorAll('input[type=password]')].some(seen), files: files.length, fileName: files.length === 1 && files[0].files[0] ? files[0].files[0].name : '', kinds, taxId: new RegExp(`(^|\\D)${taxId}(\\D|$)`).test(`${text} ${ro}`), period: hit, done: flat.includes('perfundoi me sukses'), ref: [...new Set(ref)].slice(0, 2) };
}
/** Dönem listesinde tek karşılığı seçer; sayfaya değiştiğini bildirir. */
function choose(s, i) { const e = document.querySelectorAll('select')[s]; e.selectedIndex = i; e.dispatchEvent(new Event('change', { bubbles: true })); return true; }

/** Çeyrek ve yıl yazılışları. Sayı/yıl biçimi (1/2026) çeyrekte aylık dönemle karışır, bu yüzden aranmaz. */
function periodForms(p) { if (/^\d{4}$/.test(p)) return [p]; if (p[5] === 'Q') { const y = p.slice(0, 4), q = Number(p[6]), a = MONTHS[q * 3 - 3], b = MONTHS[q * 3 - 1]; return [`tm${q} ${y}`, `tm${q}/${y}`, `tm${q}-${y}`, `${y} tm${q}`, `${y}-tm${q}`, `${y}/tm${q}`, `q${q} ${y}`, `${y}-q${q}`, `tremujori ${q} ${y}`, `${a} - ${b} ${y}`, `${a}-${b} ${y}`]; } const [y, m] = p.split('-'); const n = Number(m); return [`${m}/${y}`, `${n}/${y}`, `${m}-${y}`, `${y}-${m}`, `${y}/${m}`, `${m}.${y}`, `${MONTHS[n - 1]} ${y}`, `${y} ${MONTHS[n - 1]}`]; }

/** Beş koşul. Biri tutmazsa nedenini döner ve sayfaya dokunulmaz. */
function decide(url, f, job, testOrigin = '', known = null) {
  if (!allowed(url, testOrigin)) return 'Açık sayfa ATK\'nın sayfası değil.';
  if (!f || typeof f !== 'object') return 'Sayfa okunamadı.';
  if (f.password) return 'Önce ATK hesabına kendiniz giriş yapın.';
  if (f.files !== 1) return f.files ? 'Bu sayfada birden çok dosya alanı var, hangisi olduğundan emin olamadım.' : `Bu sayfada dosya alanı yok. "${job.page}" yükleme sayfasını açın.`;
  const taught = known && known.page === pageKey(url) && known.key === f.key; const other = f.kinds?.length === 1 && f.kinds[0] !== job.kind;
  if (other || (f.kinds?.length !== 1 && !taught)) return `Bu sayfanın "${job.page}" yükleme sayfası olduğundan emin olamadım.`;
  if (!f.taxId) return `Sayfada bu firmanın vergi numarası (${job.taxId}) görünmüyor. Başka firmanın hesabında olabilirsiniz.`;
  return '';
}
// ---- KDV kutuları: bir kez öğret, sonra doldur (docs/SATIS_VE_ATK_V5.md §2E) ----
/** Sayfada çalışan ortak yardımcılar. Alan = görünür yazı/sayı kutusu; parola türü hiç alınmaz. */
const LIB = String.raw`
const norm = (t) => (t || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/\d[\d.,\/-]*\d(?=\D|$)/g, (m) => (/[.,\/-]/.test(m) ? '#' : m)).replace(/\s+/g, ' ').trim();
const TYPES = ['text', 'number', 'tel']; const isField = (e) => e instanceof HTMLInputElement && TYPES.includes(e.type) && e.getClientRects().length > 0;
const ctx = (e) => { const own = [e.getAttribute('aria-label'), ...[...(e.labels || [])].map((l) => l.innerText)].filter(Boolean).join(' '); let t = ''; for (let p = e.parentElement; p && p !== document.body && !norm(t); p = p.parentElement) t = p.innerText; return norm(own + ' ' + (e.closest('tr') ? e.closest('tr').innerText : t)).slice(0, 200); };
const find = (d) => [...document.querySelectorAll('input')].filter((e) => (d.id ? e.id === d.id : e.name === d.name) && isField(e));
const describe = (e) => ({ id: e.id || '', name: e.name || '', ro: e.readOnly || e.disabled, type: e.type, ctx: ctx(e) });
const same = (d) => { const l = find(d); return l.length === 1 && l[0].type === d.type && (l[0].readOnly || l[0].disabled) === d.ro && ctx(l[0]) === d.ctx ? l[0] : null; };
`;
/** Muhasebecinin tıkladığı alanı bekler. O sırada sayfaya hiçbir tıklama gitmez. Değer okunmaz. */
const pickCode = () => `(() => { ${LIB} globalThis.__dur?.(); return new Promise((res) => {
  const EV = ['pointerdown', 'mousedown', 'mouseup', 'pointerup', 'click', 'dblclick', 'submit', 'keydown']; let last = null;
  const end = (v) => { EV.forEach((n) => removeEventListener(n, on, true)); globalThis.__dur = null; res(v); };
  const on = (ev) => { ev.preventDefault(); ev.stopImmediatePropagation(); if (ev.type === 'pointerdown') { last = document.elementsFromPoint(ev.clientX, ev.clientY).find(isField) || null; return; } if (ev.type !== 'click' && !(ev.type === 'pointerup' && last?.disabled)) return; const e = last; last = null; if (!e) return; const d = describe(e); end(find(d).length === 1 && (d.id || d.name) ? d : { bad: true }); };
  EV.forEach((n) => addEventListener(n, on, true)); globalThis.__dur = () => end(null); }); })()`;
const STOP = 'globalThis.__dur?.()';
/** Öğretilmiş alanların hepsini okur. Yerinde olmayan → null. */
const readCode = (ds) => `(() => { ${LIB} return ${JSON.stringify(ds)}.map((d) => { const e = same(d); return e ? e.value : null; }); })()`;
/** Tek alana yazar ve sayfaya değiştiğini bildirir. Yalnız okunan alana yazmaz. */
const writeCode = (d, v) => `(() => { ${LIB} const e = same(${JSON.stringify(d)}); if (!e || e.readOnly || e.disabled) return false; const set = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set; set.call(e, ${JSON.stringify(v)}); for (const n of ['input', 'change', 'blur']) e.dispatchEvent(new Event(n, { bubbles: n !== 'blur' })); return true; })()`;
/** Sayfanın yolu; içindeki numaralar (beyan no gibi) her ay değişebilir. */
const pageKey = (url) => { try { const u = new URL(url); return `${u.host}${u.pathname}${u.hash.split('?')[0]}`.toLowerCase().replace(/\d+/g, '#'); } catch { return ''; } };
const toSite = (cents, dec, type) => { const a = Math.abs(cents); return `${cents < 0 ? '-' : ''}${Math.floor(a / 100)}${type === 'number' ? '.' : dec}${String(a % 100).padStart(2, '0')}`; };
/** Sitedeki yazı → cent. Emin olunmazsa null (fark sayılır). Boş = 0. */
function fromSite(v, dec, type) {
  const t = String(v ?? '').replace(/[\s\u00a0€]/g, ''); if (t === '') return 0; const d = type === 'number' ? '.' : dec; const g = d === '.' ? ',' : '.';
  const m = new RegExp(`^(-?)(\\d+|\\d{1,3}(?:\\${g}\\d{3})+)(?:\\${d}(\\d{1,2})0*)?$`).exec(t); if (!m) return null;
  const c = Number(m[2].split(g).join('')) * 100 + Number((m[3] ?? '').padEnd(2, '0')); return Number.isSafeInteger(c) ? (m[1] && c ? -c : c) : null;
}
const boxNo = (label) => /\[([0-9A-Za-z]+)\]/.exec(label)?.[1] ?? '';
const showsBox = (label, ctxText) => boxNo(label) === '' || new RegExp(`(^|[^0-9a-z])${boxNo(label).toLowerCase()}([^0-9a-z]|$)`).test(ctxText);
/** Kayıt biçimi doğruysa döner, değilse boş kayıt: bozuk dosya yeniden öğretmeye yol açar, yanlış yazmaya değil. */
function cleanMap(x) {
  const out = { v: 1, vat: null, forms: {}, files: {} }; const str = (s) => typeof s === 'string' && s.length <= 300; const okD = (d) => d && str(d.id) && str(d.name) && (d.id || d.name) && typeof d.ro === 'boolean' && ['text', 'number', 'tel'].includes(d.type) && str(d.ctx);
  if (x?.v !== 1) return out;
  const okMap = (m) => (m && str(m.page) && m.page && [',', '.'].includes(m.dec) && m.fields && typeof m.fields === 'object' && Object.values(m.fields).every((d) => d?.none === true || okD(d)) ? { page: m.page, dec: m.dec, fields: m.fields } : null);
  out.vat = okMap(x.vat); for (const k of ['QS', 'IS', 'QL', 'IL', 'IR', 'CD', 'PD']) { const m = okMap(x.forms?.[k]); if (m) out.forms[k] = m; }
  for (const k of FILE_KINDS) { const f = x.files?.[k]; if (f && str(f.page) && f.page && str(f.key)) out.files[k] = { page: f.page, key: f.key }; } return out;
}
/** Her formun kutuları ayrı öğretilir: çeyrek sayfasının yeri yıllık beyanda kullanılmaz. */
const mapFor = (m, job) => (job.form ? m.forms[job.form] ?? null : m.vat);
const putMap = (m, job, v) => { if (job.form) m.forms[job.form] = v; else m.vat = v; };
/** Doldurmadan önceki denetim: boş dize = devam. raw: readCode sonucu, labels ile aynı sırada. */
function preFill(url, f, job, map, labels, raw, periodOk, testOrigin = '') {
  if (!allowed(url, testOrigin)) return 'Açık sayfa ATK\'nın sayfası değil.'; if (!f || typeof f !== 'object') return 'Sayfa okunamadı.'; if (f.password) return 'Önce ATK hesabına kendiniz giriş yapın.';
  if (!map) return 'Kutuların yeri henüz öğretilmedi. "Kutuları öğret" ile bir kez gösterin.'; if (pageKey(url) !== map.page) return `Bu, kutuları öğrettiğiniz sayfa değil. "${job.page}" sayfasını açın.`;
  if (!f.taxId) return `Sayfada bu firmanın vergi numarası (${job.taxId}) görünmüyor. Başka firmanın hesabında olabilirsiniz.`;
  const un = job.lines.filter((l) => l.box && l.cents && !map.fields[l.label]); if (un.length) return `Rakamı olan şu kutular öğretilmedi: ${un.map((l) => l.label).join(', ')}.`;
  if (!Array.isArray(raw) || raw.length !== labels.length) return 'Sayfa okunamadı.'; const gone = labels.filter((_l, i) => raw[i] === null); if (gone.length) return `Sayfa değişmiş, şu kutuları yerinde bulamadım: ${gone.slice(0, 6).join(', ')}. Yeniden öğretin.`;
  if (!labels.length) return 'Öğretilmiş kutu yok.'; if (!periodOk) return `Dönemi sayfadan doğrulayamadım. Sayfadaki dönemin ${job.periodName} olduğuna bakıp kutuyu işaretleyin.`; return '';
}
module.exports = { BOX_KINDS, mapFor, putMap, pickCode, STOP, readCode, writeCode, pageKey, toSite, fromSite, showsBox, cleanMap, preFill, START, MARKS, allowed, cleanJob, inspect, choose, periodForms, decide };
