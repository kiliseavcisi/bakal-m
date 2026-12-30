// Güvenli DOM yardımcıları: innerHTML kullanılmaz (XSS).
let tx = (s) => s;
/** Ekrana yazılan metnin süzgeci (büro paneli dili, docs/PANEL_DILI_V6.md §2D). Alan değerleri (value) süzgeçten geçmez. */
export const useText = (f) => { tx = f; };
/** Süzgeçten geçmeyen metin (iki dilli bordro kâğıdı). */
export const plain = (s) => document.createTextNode(String(s));
const SHOWN = new Set(['placeholder', 'title', 'aria-label']);
export function h(tag, attrs, ...kids) {
  const el = document.createElement(tag);
  if (tag === 'option' && attrs?.value === undefined && typeof kids[0] === 'string') el.value = kids[0]; // kaydedilen değer çeviriyle değişmez
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === false || v === null || v === undefined) continue;
    if (k === 'class') el.className = v;
    else if (k.startsWith('on') && typeof v === 'function') el.addEventListener(k.slice(2), v);
    else if (k === 'style') el.style.cssText = v; // CSSOM: CSP ile uyumlu
    else if (k === 'value') el.value = v;
    else el.setAttribute(k, v === true ? '' : SHOWN.has(k) ? tx(String(v)) : String(v));
  }
  for (const kid of kids.flat(Infinity)) {
    if (kid === null || kid === undefined || kid === false) continue;
    el.append(kid instanceof Node ? kid : document.createTextNode(tx(String(kid))));
  }
  if (tag === 'table') { const w = document.createElement('div'); w.className = 'tablewrap'; w.append(el); return w; }
  return el;
}
export function clear(el) { while (el.firstChild) el.removeChild(el.firstChild); }
export function fmt(c) {
  const neg = c < 0; const a = Math.abs(c);
  const w = Math.floor(a / 100).toString().replace(/\B(?=(\d{3})+(?!\d))/g, '.');
  return (neg ? '-' : '') + w + ',' + String(a % 100).padStart(2, '0');
}
export function api(token) {
  return async function call(method, path, body, raw, key) {
    const headers = {};
    if (key) headers['Idempotency-Key'] = key;
    if (token()) headers.Authorization = 'Bearer ' + token();
    let payload;
    if (raw) { payload = raw; } else if (body !== undefined) { headers['Content-Type'] = 'application/json'; payload = JSON.stringify(body); }
    let r;
    try { r = await fetch(path, { method, headers, body: payload }); }
    catch { const err = new Error('Programa ulaşılamadı. Açık olduğundan emin olup tekrar deneyin.'); err.network = true; throw err; }
    const ct = r.headers.get('content-type') || '';
    if (!r.ok) {
      let m = 'Hata ' + r.status; let e = null;
      if (ct.includes('json')) { e = (await r.json()).error; m = e ? e.message : m; }
      const err = new Error(m); err.status = r.status; err.detail = e; throw err;
    }
    if (ct.includes('json')) return r.json();
    return r;
  };
}
export function fileToBase64(file) {
  return new Promise((res, rej) => {
    const fr = new FileReader();
    fr.onload = () => { const s = String(fr.result); res(s.slice(s.indexOf(',') + 1)); };
    fr.onerror = () => rej(new Error('Dosya okunamadı'));
    fr.readAsDataURL(file);
  });
}
export async function download(call, path, name) {
  const r = await call('GET', path);
  const blob = await r.blob();
  const a = document.createElement('a');
  a.href = URL.createObjectURL(blob); a.download = name; document.body.append(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(a.href), 5000);
}

const SVGNS = 'http://www.w3.org/2000/svg';
const ICONS = {
  camera: ['M23 19a2 2 0 0 1-2 2H3a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h4l2-3h6l2 3h4a2 2 0 0 1 2 2z', 'M12 17a4 4 0 1 0 0-8 4 4 0 0 0 0 8z'],
  tick: ['M4 12l5 5L20 6'],
};
/** SVG ikon (emoji yok; erişilebilirlik için dekoratif: aria-hidden). */
export function icon(name, cls = 'icon') {
  const svg = document.createElementNS(SVGNS, 'svg');
  svg.setAttribute('viewBox', '0 0 24 24'); svg.setAttribute('class', cls); svg.setAttribute('aria-hidden', 'true');
  for (const d of ICONS[name] || []) { const p = document.createElementNS(SVGNS, 'path'); p.setAttribute('d', d); svg.append(p); }
  return svg;
}
let uid = 0;
/** Etiketi hemen ardındaki input/select/textarea'ya bağlar (ekran okuyucu + etikete tıklayınca odak). */
export function autoLabels(rootEl) {
  const link = () => {
    for (const l of rootEl.querySelectorAll('label:not([for])')) {
      if (l.querySelector('input,select,textarea')) continue;
      const n = l.nextElementSibling;
      if (n && /^(INPUT|SELECT|TEXTAREA)$/.test(n.tagName)) { if (!n.id) n.id = 'f' + (++uid); l.setAttribute('for', n.id); }
    }
  };
  // Etiketi olmayan alan: placeholder erişilebilir ad olur (yalnız yedek; görsel etiket tercih edilir)
  const fallback = () => { for (const i of rootEl.querySelectorAll('input[placeholder]:not([aria-label])')) if (!i.labels || !i.labels.length) i.setAttribute('aria-label', i.getAttribute('placeholder')); };
  const both = () => { link(); fallback(); };
  both();
  new MutationObserver(both).observe(rootEl, { childList: true, subtree: true });
}
