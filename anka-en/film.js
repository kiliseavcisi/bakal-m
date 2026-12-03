// Anka DRS / ankaraf — Istanbul HQ launch film (English). Every pixel is a pure function of t in seek(t).
'use strict';
const DUR = 32.0;
const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
const lerp = (a, b, k) => a + (b - a) * k;
function stepR(tau, { w, z }) {
  if (tau <= 0) return 0;
  if (z >= 1) { const x = w * tau; return 1 - Math.exp(-x) * (1 + x); }
  const wd = w * Math.sqrt(1 - z * z);
  return 1 - Math.exp(-z * w * tau) * (Math.cos(wd * tau) + (z * w / wd) * Math.sin(wd * tau));
}
class Track {
  constructor(v0) { this.v0 = v0; this.cur = v0; this.ev = []; }
  to(t, v, sp) { if (v !== this.cur) { this.ev.push([t, v - this.cur, sp]); this.cur = v; } return this; }
  at(t) { let v = this.v0; for (const [ti, d, sp] of this.ev) v += d * stepR(t - ti, sp); return v; }
}
function rgb(h) { h = h.replace('#', ''); return [0, 2, 4].map(i => parseInt(h.substr(i, 2), 16)); }
class CTrack {
  constructor(hex) { const c = rgb(hex); this.r = new Track(c[0]); this.g = new Track(c[1]); this.b = new Track(c[2]); }
  to(t, hex, sp) { const c = rgb(hex); this.r.to(t, c[0], sp); this.g.to(t, c[1], sp); this.b.to(t, c[2], sp); return this; }
  at(t) { return `rgb(${clamp(this.r.at(t), 0, 255) | 0},${clamp(this.g.at(t), 0, 255) | 0},${clamp(this.b.at(t), 0, 255) | 0})`; }
}
const mixc = (a, b, k) => { const x = rgb(a), y = rgb(b); return `rgb(${lerp(x[0], y[0], k) | 0},${lerp(x[1], y[1], k) | 0},${lerp(x[2], y[2], k) | 0})`; };
function vis(t, tin, tout, dOut = 0.12) {
  const e = stepR(t - tin, { w: 26, z: 1 }), x = tout == null ? 0 : clamp((t - tout) / dOut), xo = x * x;
  return { o: e * (1 - xo), b: (1 - e) * 10 + xo * 10, dy: (1 - e) * 16 - xo * 10, e };
}
const SP = { w: 14, z: 0.82 }, SPS = { w: 10, z: 0.86 }, SC = { w: 6.5, z: 1 }, ST = { w: 26, z: 1 };
const INK = '#1E2A18', BG = '#F3F5EF', GREEN = '#60AA03', DGREEN = '#3E7400', WHITE = '#FFFFFF', GREY = '#636363', LGREEN = '#EAF4DC';

const cues = []; const cue = (t, type, extra = {}) => cues.push({ t, type, ...extra });
const world = document.getElementById('world'), hud = document.getElementById('hud');
function el(tag, cls, parent, html) { const e = document.createElement(tag); if (cls) e.className = cls; if (html != null) e.innerHTML = html; (parent || world).appendChild(e); return e; }
function place(e, x, y, o = 1, s = 1, b = 0, rot = 0) {
  e.style.transform = `translate(${x}px,${y}px) translate(-50%,-50%) rotate(${rot}deg) scale(${s})`;
  e.style.opacity = o; e.style.filter = b > 0.05 ? `blur(${b}px)` : 'none';
  e.style.visibility = o < 0.003 ? 'hidden' : 'visible';
}
const F = (px, w = 800, col = INK) => `font-family:Inter,sans-serif;font-weight:${w};font-size:${px}px;color:${col};letter-spacing:${px > 60 ? -0.02 * px : 0}px`;

// ---------- world text outside the shape ----------
const matCtl = el('div', 'c'); matCtl.style.cssText += `display:flex;gap:0;background:#fff;border-radius:44px;padding:8px;box-shadow:0 10px 30px rgba(30,42,24,.10)`;
const MATS = ['Metal', 'Wood', 'Wire'];
const matInd = el('div', 'c', matCtl); matInd.style.cssText += `position:absolute;top:8px;height:72px;border-radius:36px;background:${INK}`;
const matLbl = MATS.map(m => { const d = el('div', '', matCtl, m); d.style.cssText = `position:relative;width:170px;height:72px;line-height:72px;text-align:center;${F(32, 700)}`; return d; });
const trustLbl = el('div', 'c', null, 'Trusted by'); trustLbl.style.cssText += F(64, 800);
const callLbl = el('div', 'c', null, 'Get in touch'); callLbl.style.cssText += F(56, 800);
const TAG = ['Aesthetic.', 'Functional.', 'Fast.'];
const tagW = TAG.map((w, i) => { const d = el('div', 'c', null, w); d.style.cssText += F(56, 800, i === 1 ? GREEN : INK); return d; });
const urlL = el('div', 'c', null, 'ankadrs.com  ·  +90 850 302 83 02'); urlL.style.cssText += F(34, 600, GREY);

// ---------- THE SHAPE ----------
const S = el('div'); S.id = 'S';
const sx = new Track(0), sy = new Track(0), sw = new Track(470), sh = new Track(128), sr = new Track(64);
const scol = new CTrack(GREEN);
const inS = (html, cls = 'c') => el('div', cls, S, html);

const cNew = inS('New store?'); cNew.style.cssText += F(58, 800, WHITE);
// process tabs
const STEPS = ['Planning', 'Design', 'Production', 'Installation'];
const TW = 320;
const cInd = inS(''); cInd.style.cssText += `height:96px;border-radius:48px;background:${GREEN}`;
const cSteps = STEPS.map((n, i) => { const d = inS(`<span style="opacity:.55;font-weight:700;margin-right:10px">0${i + 1}</span>${n}`); d.style.cssText += F(37, 800); return d; });
// shelf (gondola)
const BOARDS = 5;
const cUp = [0, 1].map(() => { const d = inS(''); d.style.cssText += 'width:30px;border-radius:6px'; return d; });
const cBoard = Array.from({ length: BOARDS }, () => { const d = inS(''); d.style.cssText += 'height:22px;border-radius:5px'; return d; });
const PCOL = ['#60AA03', '#F2B705', '#E4572E', '#2E86AB', '#F4F1E8', '#8CC63F', '#1E2A18', '#F28C28'];
const prods = [];
for (let r = 0; r < BOARDS - 1; r++) for (let k = 0; k < 6; k++) {
  const d = inS(''); const hgt = 70 + ((r * 7 + k * 13) % 4) * 16; const wid = 62 + ((r * 5 + k * 3) % 3) * 10;
  d.style.cssText += `width:${wid}px;height:${hgt}px;border-radius:10px;background:${PCOL[(r * 3 + k * 5) % PCOL.length]}`;
  prods.push({ d, r, k, hgt, tt: 4.5 + (r * 6 + k) * (0.5 / 24) });
}
for (let i = 0; i < BOARDS; i++) cue(4.05 + i * 0.0625, 'tick', { f: 2600 + i * 200 });
for (let i = 0; i < 24; i += 2) cue(4.5 + i * (0.5 / 24), 'blip', { i });
// category carousel
const CATS = [['Market', 'cat-market-p-800.webp'], ['Fruit & Veg', 'cat-manav-p-800.webp'], ['Bakery', 'cat-unlu-mamul-p-800.webp'],
  ['Beverages', 'cat-icki-p-800.webp'], ['Cosmetics', 'cat-kozmetik-p-800.webp'], ['Technology', 'teknoloji-p-800.webp'], ['Warehouse', 'cat-depo.webp']];
const CAT0 = 8.0, CATD = 0.5;
const cCat = CATS.map(([n, f]) => { const d = inS(`<img src="img/${f}" style="width:1180px;height:700px;object-fit:cover;display:block">`); return d; });
const cChip = CATS.map(([n]) => { const d = inS(n); d.style.cssText += `${F(40, 800, WHITE)};background:${GREEN};padding:0 34px;height:80px;line-height:80px;border-radius:40px`; return d; });
const cArrow = inS(`<svg width="40" height="40" viewBox="0 0 24 24" style="display:block"><path d="M5 12h13M13 6l6 6-6 6" fill="none" stroke="#1E2A18" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg>`);
cArrow.style.cssText += 'width:104px;height:104px;border-radius:52px;background:#fff;display:flex;align-items:center;justify-content:center;box-shadow:0 8px 24px rgba(0,0,0,.18)';
const cCount = inS('15 solutions for every aisle'); cCount.style.cssText += `${F(38, 800, INK)};background:#fff;padding:0 34px;height:80px;line-height:80px;border-radius:40px`;
// stats with odometers
function odometer(str, px, col) {
  const box = inS(''); box.style.cssText += `${F(px, 800, col)};height:${px * 1.15}px;line-height:${px * 1.15}px;font-variant-numeric:tabular-nums`;
  const slots = [];
  for (const ch of str) {
    if (/\d/.test(ch)) {
      const s = document.createElement('span'); s.className = 'slot'; s.style.height = px * 1.15 + 'px'; s.style.width = (px * 0.62) + 'px';
      const st = document.createElement('span'); st.className = 'strip';
      for (let k = 0; k < 30; k++) { const q = document.createElement('span'); q.textContent = k % 10; q.style.height = px * 1.15 + 'px'; st.appendChild(q); }
      s.appendChild(st); box.appendChild(s); slots.push({ st, d: +ch });
    } else { const s = document.createElement('span'); s.textContent = ch === ' ' ? '\u2009\u2009' : ch; s.style.display = 'inline-block'; s.style.whiteSpace = 'pre'; box.appendChild(s); }
  }
  return { box, slots, h: px * 1.15 };
}
const STATS = [['52', 'years of experience'], ['55+', 'export countries'], ['12,000 m²', 'production area'], ['30,000+', 'stores equipped']];
const ST0 = 12.0;
const cStats = STATS.map(([n, l], i) => {
  const o = odometer(n, 190, i === 3 ? GREEN : INK);
  const lb = inS(l); lb.style.cssText += F(48, 700, GREY);
  const t0 = ST0 + i;
  o.slots.forEach((s, k) => cue(t0 + 0.45 + k * 0.05, 'odo', { i: k + i }));
  cue(t0, 'stat', { i });
  return { o, lb, t0 };
});
// logo slam
const LOGOS = ['Group-150.svg', '3-1.svg', '3-2.svg', 'Group-158.svg', '2-1.svg', 'Group-149.svg', '3-3.svg', 'Group-152.svg',
  'Group-153.svg', '3-4.svg', '3-5.svg', '3-6.svg', '3-7.svg', '3-8.svg', '2-2.svg', 'kinmarche.webp'];
const LT = [16, 16.5, 17, 17.5, 18, 18.5, 19, 19.5, 19.75, 20, 20.25, 20.5, 20.75, 20.875, 21, 21.125];
const cLogos = LOGOS.map(f => inS(`<img src="img/${f}" style="width:420px;max-height:210px;object-fit:contain;display:block">`));
LT.forEach((t, i) => cue(t, 'slam', { i, n: LT.length }));
// Kosovo card
const cKos = inS(`<div style="display:flex;gap:4px;width:1100px;height:400px">${[['kosova.webp','Kosovo'],['fransa-p-500.webp','France'],['guney-afrika-p-500.webp','South Africa'],['amerika-p-500.webp','USA']].map(([f,n])=>`<div style="position:relative;flex:1;overflow:hidden"><img src="img/${f}" style="width:100%;height:100%;object-fit:cover;display:block"><span style="position:absolute;left:16px;bottom:16px;${F(26,800,'#fff')};background:rgba(30,42,24,.72);padding:6px 16px;border-radius:20px">${n}</span></div>`).join('')}</div>`);
const KW = ['Made', 'in', 'Istanbul']; 
const cKw = KW.map((w, i) => { const d = inS(w); d.style.cssText += F(84, 800, i === 2 ? GREEN : INK); return d; });
const ADDR = 'Samandıra Cad. No: 47, Sancaktepe / İstanbul';
const cAddr = inS(''); cAddr.style.cssText += `${F(40, 600, GREY)};display:flex;align-items:center;gap:14px`;
cAddr.innerHTML = `<svg width="34" height="34" viewBox="0 0 24 24"><path d="M12 21s-7-6.2-7-11.5A7 7 0 0 1 19 9.5C19 14.8 12 21 12 21z" fill="none" stroke="#60AA03" stroke-width="2.2"/><circle cx="12" cy="9.5" r="2.6" fill="#60AA03"/></svg><span class="tx"></span>`;
const cPin = inS(`<svg width="70" height="70" viewBox="0 0 24 24" style="display:block"><path d="M12 22s-7.5-6.6-7.5-12.2a7.5 7.5 0 0 1 15 0C19.5 15.4 12 22 12 22z" fill="#60AA03"/><circle cx="12" cy="9.8" r="3" fill="#fff"/></svg>`);
const KOS0 = 22.0, ADDR0 = 22.95, ADDRD = 0.02;
KW.forEach((w, i) => cue(KOS0 + 0.25 + i * 0.25, 'word', { i }));
for (let i = 0; i < ADDR.length; i += 1) if (ADDR[i] !== ' ') cue(ADDR0 + i * ADDRD, 'key', { soft: 1 });
// call pill
const cPhoneBg = inS(''); cPhoneBg.style.cssText += `width:124px;height:124px;border-radius:62px;background:${GREEN}`;
const cPhone = inS(`<svg width="60" height="60" viewBox="0 0 24 24" style="display:block"><path d="M6.6 3.5h2.6l1.4 4-2 1.5a12 12 0 0 0 6.4 6.4l1.5-2 4 1.4v2.6a2 2 0 0 1-2 2A16.5 16.5 0 0 1 4.6 5.5a2 2 0 0 1 2-2z" fill="none" stroke="#fff" stroke-width="1.9" stroke-linejoin="round"/></svg>`);
const PHONE = '+90 850 302 83 02';
const cNum = odometer(PHONE, 76, WHITE);
const CALL0 = 24.5;
cNum.slots.forEach((s, i) => cue(CALL0 + 0.6 + i * 0.035, 'odo', { i }));
// logo end
const cLogo = inS(`<img src="img/logo-color.svg" style="width:600px;display:block">`);

// ---------- cursor ----------
const cur = el('div', 'abs', hud, `<svg width="46" height="54" viewBox="0 0 46 54" style="display:block;overflow:visible"><path d="M4 3 L4 41 L14.5 31.5 L21 47 L28 44 L21.5 29 L36 29 Z" fill="#1E2A18" stroke="#FFFFFF" stroke-width="3" stroke-linejoin="round"/></svg>`);
const pill = el('div', 'abs', hud, 'You'); pill.style.cssText += `background:${GREEN};color:#fff;font:700 24px Inter,sans-serif;padding:8px 18px;border-radius:20px`;
const ripple = el('div', 'abs', hud); ripple.style.cssText += `width:100px;height:100px;border-radius:50%;border:4px solid ${GREEN};box-sizing:border-box`;

// ---------- TIMELINE ----------
const cx = new Track(0), cy = new Track(0), lz = new Track(Math.log(1.95));
lz.to(0.0, Math.log(2.2), { w: 2.2, z: 1 });
const ax = new Track(640), ay = new Track(420), aOn = new Track(0);
const clicks = [];
const click = (t, kind = 'click') => { clicks.push(t); cue(t, kind); };
const mv = (t, x, y, w = 6) => { ax.to(t, x, { w, z: 1 }); ay.to(t, y, { w, z: 1 }); };

cue(0.0, 'pop');
aOn.to(0.25, 1, ST); mv(0.3, 60, 30, 5.5);
click(1.5);
// S1 process tabs
sw.to(1.55, 1330, SP); sh.to(1.55, 134, SP); sr.to(1.55, 67, SP); scol.to(1.55, WHITE, SPS); cue(1.55, 'whoosh');
lz.to(1.5, Math.log(1.36), SC);
const tabX = i => (i - 1.5) * TW;
const indL = new Track(tabX(0) - 150), indR = new Track(tabX(0) + 150);
cue(1.8, 'blip', { i: 0 });
mv(1.65, tabX(1), 14, 9);
[2.5, 3.0, 3.5].forEach((tc, j) => {
  const i = j + 1; click(tc); cue(tc, 'tab', { i });
  indR.to(tc, tabX(i) + 150, { w: 30, z: 0.9 }); indL.to(tc, tabX(i) - 150, { w: 15, z: 0.9 });
  if (i < 3) mv(tc + 0.08, tabX(i + 1), 14, 11);
});
// S2 shelf
sw.to(4.0, 640, SP); sh.to(4.0, 760, SP); sr.to(4.0, 26, SP); scol.to(4.0, '#E6EAE1', SPS); cue(4.0, 'whoosh');
lz.to(3.95, Math.log(1.02), SC); cy.to(3.95, 60, SC);
const MATX = i => (i - 1) * 170, MATY = 500;
const mL = new Track(MATX(0) - 85), mR = new Track(MATX(0) + 85);
mv(4.3, MATX(1), MATY + 6, 5.5);
[5.5, 6.5, 7.5].forEach((tc, j) => {
  const i = [1, 2, 0][j]; click(tc); cue(tc, 'mat', { i });
  const right = i > [0, 1, 2][j];
  if (right) { mR.to(tc, MATX(i) + 85, { w: 30, z: 0.9 }); mL.to(tc, MATX(i) - 85, { w: 15, z: 0.9 }); }
  else { mL.to(tc, MATX(i) - 85, { w: 30, z: 0.9 }); mR.to(tc, MATX(i) + 85, { w: 15, z: 0.9 }); }
  if (j < 2) mv(tc + 0.1, MATX([2, 0][j]), MATY + 6, 7);
});
const MATT = [0, 5.5, 6.5, 7.5]; const MATSEQ = [0, 1, 2, 0];
// S3 categories
sw.to(8.0, 1180, SP); sh.to(8.0, 700, SP); sr.to(8.0, 44, SP); scol.to(8.0, '#DADFD3', SPS); cue(8.0, 'whoosh');
lz.to(7.95, Math.log(1.2), SC); cy.to(7.95, 0, SC);
const ARX = 1180 / 2 - 100, ARY = 0;
mv(7.7, ARX, ARY + 8, 6);
for (let k = 1; k < CATS.length; k++) { click(CAT0 + k * CATD); cue(CAT0 + k * CATD, 'swipe', { k }); }
cue(11.5, 'pop');
aOn.to(11.6, 0, ST);
// S4 stats
sw.to(12.0, 1120, SP); sh.to(12.0, 420, SP); sr.to(12.0, 60, SP); scol.to(12.0, WHITE, SPS); cue(12.0, 'whoosh');
lz.to(11.95, Math.log(1.32), SC);
lz.to(12.6, Math.log(1.45), { w: 1.2, z: 1 });
// anticipation squeeze in the gap
// S5 DROP: logos
const LW = [520, 600, 480, 560, 620, 500, 580, 540, 600, 520, 640, 500, 560, 600, 540, 620];
const LH = [300, 260, 320, 280, 300, 340, 260, 300, 280, 320, 300, 280, 320, 260, 300, 300];
const LC = (i) => [WHITE, LGREEN, WHITE, '#F2F2F2'][i % 4];
LT.forEach((t, i) => { sw.to(t, LW[i], { w: 22, z: 0.75 }); sh.to(t, LH[i], { w: 22, z: 0.75 }); sr.to(t, 44 + (i % 3) * 20, SP); scol.to(t, LC(i), { w: 30, z: 1 }); });
lz.to(15.95, Math.log(1.25), { w: 9, z: 0.85 });
const kick = new Track(0); LT.forEach(t => { kick.to(t, 1, { w: 60, z: 1 }); kick.to(t + 0.06, 0, { w: 16, z: 0.8 }); });
cue(16.0, 'drop');
// S6 Kosovo
sw.to(KOS0, 1100, SP); sh.to(KOS0, 700, SP); sr.to(KOS0, 44, SP); scol.to(KOS0, WHITE, SPS); cue(KOS0, 'whoosh');
lz.to(KOS0 - 0.05, Math.log(1.25), SC); cy.to(KOS0 - 0.05, 0, SC);
cue(KOS0 + 0.1, 'thump');
// S7 call
sw.to(CALL0, 1040, SP); sh.to(CALL0, 172, SP); sr.to(CALL0, 86, SP); scol.to(CALL0, INK, SPS); cue(CALL0, 'whoosh');
lz.to(CALL0 - 0.05, Math.log(1.45), SC); cy.to(CALL0 - 0.05, -40, SC);
ax.to(CALL0, 700, { w: 50, z: 1 }); ay.to(CALL0, 360, { w: 50, z: 1 });
aOn.to(CALL0 + 0.1, 1, ST);
mv(CALL0 + 0.3, -520 + 24 + 62 + 6, 8, 5.5);
click(25.5); cue(25.5, 'ring');
// S8 logo end
sw.to(26.0, 820, SP); sh.to(26.0, 360, SP); sr.to(26.0, 70, SP); scol.to(25.95, WHITE, SPS);
cue(26.0, 'logo');
lz.to(25.95, Math.log(1.15), { w: 9, z: 0.85 }); cy.to(25.95, 0, SC);
mv(25.9, 900, 640, 4); aOn.to(26.3, 0, ST);
lz.to(27.2, Math.log(1.28), { w: 2.5, z: 1 }); cy.to(27.2, 95, { w: 2.5, z: 1 });
TAG.forEach((w, i) => cue(27.0 + i * 0.5, 'word', { i }));
cue(28.5, 'chime');
lz.to(28.8, Math.log(1.32), { w: 0.6, z: 1 });

// ---------- seek ----------
function pressS(t) { let s = 1; for (const c of clicks) s -= 0.16 * Math.exp(-(((t - c) / 0.05) ** 2)); return s; }
window.seek = function (t) {
  const z = Math.exp(lz.at(t) + 0.035 * kick.at(t)), CX = cx.at(t), CY = cy.at(t);
  world.style.transform = `translate(960px,540px) scale(${z}) translate(${-CX}px,${-CY}px)`;
  const p1 = document.getElementById('p1'), p2 = document.getElementById('p2');
  p1.style.background = `radial-gradient(closest-side, rgba(96,170,3,${0.10 + 0.05 * stepR(t - 16, { w: 4, z: 1 })}), rgba(96,170,3,0))`;
  p2.style.background = `radial-gradient(closest-side, rgba(2,74,152,.06), rgba(2,74,152,0))`;
  p1.style.transform = `translate(${-250 + 120 * Math.sin(t * 0.25)}px,${-500 + 80 * Math.cos(t * 0.2)}px)`;
  p2.style.transform = `translate(${900 + 100 * Math.cos(t * 0.22)}px,${100 + 90 * Math.sin(t * 0.27)}px)`;

  const app = stepR(t, { w: 16, z: 0.8 });
  const W = sw.at(t), H = sh.at(t), R = sr.at(t), X = sx.at(t), Y = sy.at(t);
  let ss = app;
  for (const c of clicks) if (c < 1.6 || c > 25) ss -= 0.05 * Math.exp(-(((t - c - 0.02) / 0.07) ** 2));
  ss -= 0.05 * (stepR(t - 15.5, { w: 18, z: 1 }) - stepR(t - 16.0, { w: 25, z: 0.6 }));
  S.style.width = W + 'px'; S.style.height = H + 'px'; S.style.borderRadius = Math.min(R, W / 2, H / 2) + 'px';
  S.style.background = scol.at(t);
  S.style.boxShadow = t > 1.5 ? `0 18px 50px rgba(30,42,24,${0.12 * clamp((t - 1.6) * 3)})` : 'none';
  S.style.transform = `translate(${X - W / 2}px,${Y - H / 2}px) scale(${ss})`;
  S.style.transformOrigin = `${W / 2}px ${H / 2}px`;
  const C = (e, x, y, v, s = 1, rot = 0) => place(e, W / 2 + x, H / 2 + y, v.o, s, v.b, rot);

  C(cNew, 0, vis(t, 0.12, 1.55).dy, vis(t, 0.12, 1.55));
  // tabs
  { const iv = vis(t, 1.8, 3.95, 0.1); const L = indL.at(t), Rr = indR.at(t);
    cInd.style.width = Math.max(60, Rr - L) + 'px'; C(cInd, (L + Rr) / 2, 0, iv, 0.6 + 0.4 * iv.e);
    const mid = (L + Rr) / 2;
    STEPS.forEach((n, i) => { const v = vis(t, 1.7 + i * 0.05, 3.95, 0.1); const near = clamp(1 - Math.abs(mid - tabX(i)) / 200) * iv.o;
      cSteps[i].style.color = mixc(INK, WHITE, near); C(cSteps[i], tabX(i), v.dy, v); }); }
  // shelf
  { const v = vis(t, 4.02, 7.95, 0.1);
    let m = 0; for (let k = 0; k < MATT.length; k++) if (t >= MATT[k]) m = MATSEQ[k];
    let mprev = 0, tch = 0; for (let k = 1; k < MATT.length; k++) if (t >= MATT[k]) { mprev = MATSEQ[k - 1]; tch = MATT[k]; }
    const k = stepR(t - tch, { w: 20, z: 1 });
    const matStyle = mm => mm === 0 ? '#9AA2A9' : mm === 1 ? '#C08A52' : '#6E777F';
    const col = mixc(matStyle(mprev), matStyle(m), k);
    const wire = m === 2 ? k : (mprev === 2 ? 1 - k : 0);
    const iw = W - 70, top = -H / 2 + 40;
    cUp.forEach((d, i) => { const vv = vis(t, 4.0, 7.95, 0.1); d.style.height = (H - 50) + 'px'; d.style.background = col; C(d, (i ? 1 : -1) * (W / 2 - 30), 0, vv); });
    cBoard.forEach((d, i) => {
      const vv = vis(t, 4.05 + i * 0.0625, 7.95, 0.1);
      d.style.width = iw - 30 + 'px';
      d.style.background = wire > 0.01 ? `repeating-linear-gradient(90deg, ${col} 0 4px, rgba(0,0,0,0) 4px 16px), linear-gradient(${col},${col}) top/100% 4px no-repeat, linear-gradient(${col},${col}) bottom/100% 4px no-repeat` : col;
      d.style.height = (22 - 4 * wire) + 'px';
      const y = top + 120 + i * ((H - 170) / (BOARDS - 1)) - 60;
      C(d, 0, y + vv.dy, vv);
    });
    prods.forEach(p => {
      const vv = vis(t, p.tt, 7.95, 0.1); const s = stepR(t - p.tt, { w: 22, z: 0.7 });
      const by = top + 120 + p.r * ((H - 170) / (BOARDS - 1)) - 60; const bx = -iw / 2 + 70 + p.k * ((iw - 120) / 5);
      C(p.d, bx, by + (H - 170) / (BOARDS - 1) - p.hgt / 2 - 14 + hopY(t, p), { o: vv.o, b: vv.b }, s);
    });
    // material control (world)
    const cv = vis(t, 4.6, 7.95, 0.1);
    const L = mL.at(t), Rr = mR.at(t);
    matInd.style.width = (Rr - L - 16) + 'px';
    matInd.style.left = (L + 255 + 8) + 'px';
    matLbl.forEach((d, i) => { const near = clamp(1 - Math.abs((L + Rr) / 2 - MATX(i)) / 120); d.style.color = mixc(INK, WHITE, near); });
    place(matCtl, X, Y + MATY + cv.dy, cv.o, 1, cv.b);
  }
  // categories
  { CATS.forEach((c, k) => {
      const tin = CAT0 + k * CATD, tout = k < CATS.length - 1 ? tin + CATD + 0.02 : 11.95;
      const v = vis(t, tin + (k ? 0.03 : 0.05), tout, 0.14);
      const kb = 1.08 - 0.06 * clamp((t - tin) / 1.2);
      C(cCat[k], (1 - v.e) * 80 - (k < CATS.length - 1 ? clamp((t - tout) / 0.14) * 60 : 0), 0, { o: v.o, b: v.b }, kb);
      const cv = vis(t, tin + 0.1, tout - 0.02, 0.08);
      C(cChip[k], -W / 2 + 60 + cChip[k].offsetWidth / 2, H / 2 - 80 + cv.dy, cv);
    });
    const av = vis(t, 8.1, 11.4, 0.1); C(cArrow, ARX, ARY, av, (0.8 + 0.2 * av.e) * (1 - 0.1 * (1 - pressS(t)) * 6 * (t > 8.3 && t < 11.3)));
    const ccv = vis(t, 11.5, 11.95, 0.08); C(cCount, W / 2 - 60 - cCount.offsetWidth / 2, -H / 2 + 70 + ccv.dy, ccv);
  }
  // stats
  cStats.forEach((s, i) => {
    const tout = i < 3 ? s.t0 + 0.95 : 15.95;
    const v = vis(t, s.t0 + 0.06, tout, 0.08);
    s.o.box.style.transformOrigin = '50% 50%';
    C(s.o.box, 0, -40 + v.dy, v);
    s.o.slots.forEach((sl, k) => { sl.st.style.transform = `translateY(${-odoV(t, s.t0 + 0.05 + k * 0.05, 10 + sl.d) * s.o.h}px)`; });
    const lv = vis(t, s.t0 + 0.18, tout, 0.08); C(s.lb, 0, 110 + lv.dy, lv);
  });
  // logos
  cLogos.forEach((d, i) => {
    const tout = i < LT.length - 1 ? LT[i + 1] - 0.005 : 21.95;
    const v = vis(t, LT[i] + 0.01, tout, 0.04);
    const s = stepR(t - LT[i], { w: 22, z: 0.7 });
    const wfit = Math.min(1, (LW[i] - 90) / 420);
    C(d, 0, 0, { o: v.o, b: v.b * 0.5 }, wfit * lerp(1.25, 1, clamp(s, 0, 1.3)));
  });
  { const v = vis(t, 16.05, 21.95, 0.1); place(trustLbl, X, Y - 250 + v.dy, v.o, 1, v.b); }
  // Kosovo
  { const v = vis(t, KOS0 + 0.05, CALL0 - 0.05, 0.1);
    C(cKos, 0, -H / 2 + 200, { o: v.o, b: v.b }, 1.06 - 0.05 * clamp((t - KOS0) / 2.5));
    const pv = vis(t, 99, CALL0 - 0.05, 0.1); C(cPin, 0, -H / 2 + 200 - 30 + pv.dy * 3 + 6 * Math.sin((t - KOS0) * 5) * (t > KOS0 + 0.5), pv, 0.5 + 0.5 * stepR(t - KOS0 - 0.15, { w: 18, z: 0.65 }));
    const ws = cKw.map(d => d.offsetWidth); const tot = ws.reduce((a, b) => a + b, 0) + 3 * 24; let x = -tot / 2;
    cKw.forEach((d, i) => { const vv = vis(t, KOS0 + 0.25 + i * 0.25, CALL0 - 0.05, 0.1); C(d, x + ws[i] / 2, 150 + vv.dy, vv); x += ws[i] + 24; });
    const n = t < ADDR0 ? 0 : Math.min(ADDR.length, Math.floor((t - ADDR0) / ADDRD) + 1);
    cAddr.querySelector('.tx').textContent = ADDR.slice(0, n);
    const av = vis(t, ADDR0 - 0.05, CALL0 - 0.05, 0.1); C(cAddr, 0, 252 + av.dy, av);
  }
  // call
  { const v = vis(t, CALL0 + 0.1, 25.95, 0.1); const ring = Math.exp(-(((t - 25.6) / 0.25) ** 2));
    C(cPhoneBg, -W / 2 + 24 + 62, 0, v, 0.8 + 0.2 * v.e + 0.08 * Math.exp(-(((t - 25.52) / 0.08) ** 2)));
    C(cPhone, -W / 2 + 24 + 62, 0, v, 1, 14 * Math.sin((t - 25.5) * 40) * ring * (t > 25.5));
    const nv = vis(t, CALL0 + 0.12, 25.95, 0.1); C(cNum.box, 64, nv.dy, nv);
    cNum.slots.forEach((sl, i) => { sl.st.style.transform = `translateY(${-odoV(t, CALL0 + 0.15 + i * 0.035, 10 + sl.d) * cNum.h}px)`; });
    const lv = vis(t, CALL0 + 0.25, 25.92, 0.1); place(callLbl, X, Y - 165 + lv.dy, lv.o, 1, lv.b); }
  // logo end
  { const s = stepR(t - 26.0, { w: 15, z: 0.72 });
    C(cLogo, 0, 0, { o: clamp((t - 26.0) / 0.05), b: (1 - s) * 6 }, lerp(1.15, 1, s));
    const ws = tagW.map(d => d.offsetWidth); const tot = ws.reduce((a, b) => a + b, 0) + 2 * 26; let x = -tot / 2;
    tagW.forEach((d, i) => { const v = vis(t, 27.0 + i * 0.5, null); place(d, x + ws[i] / 2, 300 + v.dy, v.o, 0.9 + 0.1 * v.e, v.b); x += ws[i] + 26; });
    const uv = vis(t, 28.5, null); place(urlL, 0, 385 + uv.dy, uv.o, 1, uv.b); }

  // cursor
  const wx = ax.at(t), wy = ay.at(t);
  const scx = 960 + (wx - CX) * z, scy = 540 + (wy - CY) * z;
  const dt = 1 / 120; const vx = ((ax.at(t + dt) - ax.at(t - dt)) * z) / (2 * dt);
  const lean = clamp(-vx * 0.0045, -14, 14); const ps = pressS(t), on = clamp(aOn.at(t));
  cur.style.transform = `translate(${scx - 4}px,${scy - 3}px) rotate(${lean}deg) scale(${ps})`; cur.style.transformOrigin = '4px 3px'; cur.style.opacity = on;
  pill.style.transform = `translate(${scx + 30 + clamp(-vx * 0.012, -40, 40)}px,${scy + 44}px) scale(${0.7 + 0.3 * on})`; pill.style.opacity = on;
  let rp = 0, rs = 0;
  for (const c of clicks) { const d = t - c; if (d >= 0 && d < 0.4) { rp = 1 - d / 0.4; rs = 0.3 + 1.2 * stepR(d, { w: 14, z: 1 }); } }
  ripple.style.transform = `translate(${scx - 50}px,${scy - 50}px) scale(${rs})`; ripple.style.opacity = rp * 0.85 * on;
};
function odoV(t, t0, target) { const u = clamp((t - t0) / 0.5); return target * (1 - (1 - u) ** 3); }
function hopY(t, p) { // products hop when the material changes
  let y = 0; for (const h of [5.5, 6.5, 7.5]) { const d = t - h - p.k * 0.015; if (d > 0 && d < 0.5) y -= 14 * Math.exp(-d * 9) * Math.sin(Math.min(Math.PI, d * 16)); } return y;
}
window.M = { dur: DUR, cues: cues.sort((a, b) => a.t - b.t) };
document.fonts.ready.then(() => {
  Promise.all([...document.images].map(i => i.complete ? 1 : new Promise(r => { i.onload = i.onerror = r; }))).then(() => { window.seek(0); window.READY = true; });
});
