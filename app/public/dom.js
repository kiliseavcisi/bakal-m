// Güvenli DOM yardımcıları: innerHTML kullanılmaz (XSS).
export function h(tag, attrs, ...kids) {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v === false || v === null || v === undefined) continue;
    if (k === 'class') el.className = v;
    else if (k.startsWith('on') && typeof v === 'function') el.addEventListener(k.slice(2), v);
    else if (k === 'style') el.style.cssText = v; // CSSOM: CSP ile uyumlu
    else if (k === 'value') el.value = v;
    else el.setAttribute(k, v === true ? '' : String(v));
  }
  for (const kid of kids.flat()) {
    if (kid === null || kid === undefined || kid === false) continue;
    el.append(kid instanceof Node ? kid : document.createTextNode(String(kid)));
  }
  return el;
}
export function clear(el) { while (el.firstChild) el.removeChild(el.firstChild); }
export function fmt(c) {
  const neg = c < 0; const a = Math.abs(c);
  const w = Math.floor(a / 100).toString().replace(/\B(?=(\d{3})+(?!\d))/g, '.');
  return (neg ? '-' : '') + w + ',' + String(a % 100).padStart(2, '0');
}
export function api(token) {
  return async function call(method, path, body, raw) {
    const headers = {};
    if (token()) headers.Authorization = 'Bearer ' + token();
    let payload;
    if (raw) { payload = raw; } else if (body !== undefined) { headers['Content-Type'] = 'application/json'; payload = JSON.stringify(body); }
    const r = await fetch(path, { method, headers, body: payload });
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
