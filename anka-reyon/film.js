// Anka DRS — Market Shelving Systems film (English). Every pixel is a pure function of t in seek(t).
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

const ANTH = '#4A5160', ANTH2 = '#5E6676', BOARD = '#C9CED6';
function odometer(str, px, col, parent) {
  const box = el('div', 'c', parent); box.style.cssText += `${F(px, 800, col)};height:${px * 1.15}px;line-height:${px * 1.15}px;font-variant-numeric:tabular-nums`;
  const slots = [];
  for (const ch of str) {
    if (/\d/.test(ch)) {
      const s = document.createElement('span'); s.className = 'slot'; s.style.height = px * 1.15 + 'px'; s.style.width = (px * 0.62) + 'px';
      const st = document.createElement('span'); st.className = 'strip';
      for (let k = 0; k < 30; k++) { const q = document.createElement('span'); q.textContent = k % 10; q.style.height = px * 1.15 + 'px'; st.appendChild(q); }
      s.appendChild(st); box.appendChild(s); slots.push({ st, d: +ch });
    } else { const s = document.createElement('span'); s.textContent = ch === ' ' ? '  ' : ch; s.style.display = 'inline-block'; s.style.whiteSpace = 'pre'; box.appendChild(s); }
  }
  return { box, slots, h: px * 1.15 };
}
function odoV(t, t0, target) { const u = clamp((t - t0) / 0.5); return target * (1 - (1 - u) ** 3); }

// ---------- world-space labels ----------
const pitchBig = el('div', 'c', null, '25 mm'); pitchBig.style.cssText += F(120, 800, INK);
const pitchSm = el('div', 'c', null, 'European standard pitch'); pitchSm.style.cssText += F(40, 600, GREY);
const PANELS = ['Flat', 'Perforated', 'Wire', 'Pipe'];
const panCtl = el('div', 'c'); panCtl.style.cssText += `display:flex;background:#fff;border-radius:44px;padding:8px;box-shadow:0 10px 30px rgba(30,42,24,.10)`;
const panInd = el('div', 'c', panCtl); panInd.style.cssText += `position:absolute;top:8px;height:72px;border-radius:36px;background:${INK}`;
const PW = 210;
const panLbl = PANELS.map(m => { const d = el('div', '', panCtl, m); d.style.cssText = `position:relative;width:${PW}px;height:72px;line-height:72px;text-align:center;${F(32, 700)}`; return d; });
const panTitle = el('div', 'c', null, 'Back panels'); panTitle.style.cssText += F(40, 700, GREY);
const wallTitle = el('div', 'c', null, 'In stores across 55+ countries'); wallTitle.style.cssText += F(60, 800);
const callLbl = el('div', 'c', null, 'Get a quote'); callLbl.style.cssText += F(56, 800);
const TAG = ['Market', 'Shelving', 'Systems'];
const tagW = TAG.map((w, i) => { const d = el('div', 'c', null, w); d.style.cssText += F(64, 800, i === 1 ? GREEN : INK); return d; });
const urlL = el('div', 'c', null, 'ankadrs.com  ·  +90 850 302 83 02'); urlL.style.cssText += F(34, 600, GREY);

// ---------- THE SHAPE ----------
const S = el('div'); S.id = 'S';
const sx = new Track(0), sy = new Track(0), sw = new Track(460), sh = new Track(128), sr = new Track(64);
const scol = new CTrack(GREEN);
const inS = (html, cls = 'c') => el('div', cls, S, html);

const cOpen = inS('Built to fit.'); cOpen.style.cssText += F(58, 800, WHITE);
// --- the wall unit (elevation): panel patterns, uprights with 25 mm holes, boards
const PAT = [
  'none',
  'radial-gradient(circle, #353B47 3px, rgba(0,0,0,0) 3.6px) 0 0/22px 22px',
  'linear-gradient(#7C8594 0 0) 0 0/100% 3px repeat-y, linear-gradient(90deg,#7C8594 0 0) 0 0/3px 100% repeat-x',
  'repeating-linear-gradient(180deg, #6B7383 0 10px, #3E4451 10px 14px, rgba(0,0,0,0) 14px 34px)',
];
const cPan = PAT.map((p, i) => { const d = inS(''); d.style.cssText += `width:520px;height:780px;background:${p}`; if (i === 2) d.style.backgroundSize = '100% 28px, 28px 100%'; return d; });
const cUp = [0, 1].map(() => { const d = inS(''); d.style.cssText += `width:34px;height:800px;border-radius:5px;background:${ANTH2};background-image:radial-gradient(ellipse 4px 3px at 50% 50%, #2C313B 95%, rgba(0,0,0,0) 100%);background-size:100% 14px`; return d; });
const BASEY = [-250, -160, -20, 170, 300];          // board y (relative to unit centre)
const cBoard = BASEY.map(() => { const d = inS(''); d.style.cssText += `width:480px;height:20px;border-radius:4px;background:${BOARD};box-shadow:0 6px 0 #9097A2`; return d; });
const cRead = inS(''); cRead.style.cssText += `${F(30, 800, WHITE)};background:${GREEN};height:56px;line-height:56px;padding:0 22px;border-radius:28px`;
const STEP = 14;                                    // px per 25 mm step
// products (pop in at the end of the shelf scene)
const PCOL = ['#60AA03', '#F2B705', '#E4572E', '#2E86AB', '#F4F1E8', '#8CC63F', '#1E2A18', '#F28C28'];
const prods = [];
for (let r = 0; r < 4; r++) for (let k = 0; k < 6; k++) {
  const d = inS(''); const hgt = 60 + ((r * 7 + k * 13) % 4) * 14; const wid = 56 + ((r * 5 + k * 3) % 3) * 8;
  d.style.cssText += `width:${wid}px;height:${hgt}px;border-radius:9px;background:${PCOL[(r * 3 + k * 5) % PCOL.length]}`;
  prods.push({ d, r, k, hgt, tt: 7.2 + (r * 6 + k) * (0.45 / 24) });
}
// --- product carousel (real models from the site)
const MODELS = [['Standard Gondola', '5-Standart-Orta-Gondol.webp'], ['Wire-Shelf Gondola', '6-Standart-Orta-Gondol-Tel-Raflli.webp'],
  ['End-Stand Gondola', '7-Orta-Gondol-Yanak-Standli.webp'], ['Gondola with Signage', '8-OrtaGondol-Yanak-Standli-ve-Yonlendirme-Levhali.webp'],
  ['Wood-Clad Gondola', '10-Orta-Gondol-Ahsap-Kapamali.webp'], ['Oval Gondola', 'OrtaGondolOval-3D.webp'],
  ['Batırack Gondola', '14-Batirack-Gondol-Duz.webp'], ['Batırack with Pallets', '16-Batirack-Orta-Gondol-Paletli.webp']];
const MOD0 = 8.0, MODD = 0.5;
const cMod = MODELS.map(([n, f]) => inS(`<img src="img/${f}" style="width:1000px;height:560px;object-fit:contain;display:block">`));
const cModN = MODELS.map(([n]) => { const d = inS(n); d.style.cssText += F(52, 800, INK); return d; });
const cIdx = inS(''); cIdx.style.cssText += `${F(30, 700, GREY)}`;
const cArrow = inS(`<svg width="40" height="40" viewBox="0 0 24 24" style="display:block"><path d="M5 12h13M13 6l6 6-6 6" fill="none" stroke="#fff" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg>`);
cArrow.style.cssText += `width:104px;height:104px;border-radius:52px;background:${GREEN};display:flex;align-items:center;justify-content:center`;
// --- words
const WORDS = [['Strong.', 12.0, 640], ['Practical.', 12.75, 800], ['Easy to use.', 13.5, 940]];
const cWord = WORDS.map(([w]) => { const d = inS(w); d.style.cssText += F(104, 800, WHITE); return d; });
const ROOF = 'Made under one roof.'; const ROOF0 = 14.25, ROOFD = 0.0625;
const cRoof = inS(''); cRoof.style.cssText += F(96, 800, WHITE);
const cSub = inS('Metal · Wood · Wire'); cSub.style.cssText += F(36, 700, '#B7DD8A');
// --- application wall (drop)
const APPS = [['marketuygulama-1.webp', ''], ['kosova.webp', 'Kosovo'], ['marketuygulama-2.webp', ''], ['fransa-p-500.webp', 'France'],
  ['cat-market-p-800.webp', ''], ['guney-afrika-p-500.webp', 'South Africa'], ['marketuygulama-3.webp', ''], ['amerika-p-500.webp', 'USA'],
  ['cat-gross-market.jpg', ''], ['cat-bakliyat-p-800.webp', ''], ['cat-icki-p-800.webp', ''], ['cat-depo.webp', '']];
const AT = [16, 16.5, 17, 17.5, 18, 18.5, 19, 19.5, 20, 20.5, 20.75, 21];
const AW = [1100, 900, 1000, 1150, 950, 1100, 900, 1050, 1150, 950, 1050, 1150], AH = [620, 560, 640, 600, 580, 620, 640, 580, 600, 560, 620, 640];
const cApp = APPS.map(([f, n]) => inS(`<div style="position:relative;width:1200px;height:700px"><img src="img/${f}" style="width:100%;height:100%;object-fit:cover;display:block"></div>`));
const cAppN = APPS.map(([f, n]) => { const d = inS(n); d.style.cssText += `${F(30, 800, '#fff')};background:rgba(30,42,24,.75);padding:0 20px;height:54px;line-height:54px;border-radius:27px`; return d; });
AT.forEach((t, i) => cue(t, 'slam', { i, n: AT.length }));
// --- stat
const ST0 = 22.0;
const cStat = odometer('30,000+', 190, GREEN, S);
const cStatL = inS('stores equipped'); cStatL.style.cssText += F(48, 700, GREY);
const cIso = inS('ISO 9001  ·  Factory in Sancaktepe, Istanbul'); cIso.style.cssText += `${F(32, 700, INK)};background:${LGREEN};height:64px;line-height:64px;padding:0 28px;border-radius:32px`;
cStat.slots.forEach((s, k) => cue(ST0 + 0.45 + k * 0.05, 'odo', { i: k }));
cue(ST0, 'stat', { i: 0 }); cue(23.0, 'pop');
// --- call
const CALL0 = 24.5;
const cPhoneBg = inS(''); cPhoneBg.style.cssText += `width:124px;height:124px;border-radius:62px;background:${GREEN}`;
const cPhone = inS(`<svg width="60" height="60" viewBox="0 0 24 24" style="display:block"><path d="M6.6 3.5h2.6l1.4 4-2 1.5a12 12 0 0 0 6.4 6.4l1.5-2 4 1.4v2.6a2 2 0 0 1-2 2A16.5 16.5 0 0 1 4.6 5.5a2 2 0 0 1 2-2z" fill="none" stroke="#fff" stroke-width="1.9" stroke-linejoin="round"/></svg>`);
const cNum = odometer('+90 850 302 83 02', 76, WHITE, S);
cNum.slots.forEach((s, i) => cue(CALL0 + 0.6 + i * 0.035, 'odo', { i }));
const cLogo = inS(`<img src="img/logo-color.svg" style="width:600px;display:block">`);

// ---------- cursor ----------
const cur = el('div', 'abs', hud, `<svg width="46" height="54" viewBox="0 0 46 54" style="display:block;overflow:visible"><path d="M4 3 L4 41 L14.5 31.5 L21 47 L28 44 L21.5 29 L36 29 Z" fill="#1E2A18" stroke="#FFFFFF" stroke-width="3" stroke-linejoin="round"/></svg>`);
const pill = el('div', 'abs', hud, 'You'); pill.style.cssText += `background:${GREEN};color:#fff;font:700 24px Inter,sans-serif;padding:8px 18px;border-radius:20px`;
const ripple = el('div', 'abs', hud); ripple.style.cssText += `width:100px;height:100px;border-radius:50%;border:4px solid ${GREEN};box-sizing:border-box`;

// ---------- TIMELINE ----------
const cx = new Track(0), cy = new Track(0), lz = new Track(Math.log(1.95));
lz.to(0.0, Math.log(2.2), { w: 2.2, z: 1 });
const ax = new Track(640), ay = new Track(420), aOn = new Track(0);
const clicks = [], holds = [];
const click = (t, kind = 'click') => { clicks.push(t); cue(t, kind); };
const mv = (t, x, y, w = 6) => { ax.to(t, x, { w, z: 1 }); ay.to(t, y, { w, z: 1 }); };

cue(0.0, 'pop');
aOn.to(0.25, 1, ST); mv(0.3, 70, 30, 5.5);
click(1.5);
// S1 wall unit + 25 mm drag
sw.to(1.55, 560, SP); sh.to(1.55, 830, SP); sr.to(1.55, 18, SP); scol.to(1.55, ANTH, SPS); cue(1.55, 'whoosh');
lz.to(1.5, Math.log(1.08), SC); cx.to(1.5, 230, SC); cy.to(1.5, 40, SC);
cue(1.75, 'tick', { f: 2600 }); cue(1.85, 'tick', { f: 2900 }); cue(1.95, 'tick', { f: 3200 });
// drag #1: board 2 (y=30) up by 6 steps; drag #2: board 1 (y=-110) down by 4 steps
const DRAGS = [{ b: 1, t0: 2.5, t1: 3.5, dy: 4 * STEP }, { b: 2, t0: 4.0, t1: 5.0, dy: 4 * STEP }];
mv(1.7, 150, BASEY[1] + 6, 6.5);
ay.to(2.56, BASEY[1] + 6 + DRAGS[0].dy + 3, { w: 6.5, z: 1 });
mv(3.55, 140, BASEY[2] + 6, 10);
ay.to(4.06, BASEY[2] + 6 + DRAGS[1].dy + 3, { w: 6.5, z: 1 });
DRAGS.forEach(d => { holds.push([d.t0, d.t1]); cue(d.t0, 'grab'); cue(d.t1, 'drop2'); });
function boardOff(t, b) {            // direct manipulation: snapped to the cursor while held
  let off = 0;
  for (const d of DRAGS) {
    if (d.b !== b || t < d.t0) continue;
    const yc0 = ay.at(d.t0);
    if (t < d.t1) { off += Math.round((ay.at(t) - yc0) / STEP) * STEP; }
    else { const fin = Math.round((ay.at(d.t1) - yc0) / STEP) * STEP; off += fin; }
  }
  return off;
}
// step ticks (sampled from the same pure functions)
for (const d of DRAGS) { let last = 0; const y0 = ay.at(d.t0); for (let t = d.t0; t < d.t1; t += 0.002) { const s = Math.round((ay.at(t) - y0) / STEP); if (s !== last) { cue(t, 'step', { k: Math.abs(s) }); last = s; } } }
// S2 panels
const PANT = [5.5, 6.0, 6.5, 7.0]; const PSEQ = [1, 2, 3, 0];
const PX = i => (i - 1.5) * PW, PY = 540;
const pL = new Track(PX(0) - PW / 2), pR = new Track(PX(0) + PW / 2);
mv(5.1, PX(1), PY + 6, 7);
PANT.forEach((tc, j) => {
  const i = PSEQ[j], prev = j ? PSEQ[j - 1] : 0; click(tc); cue(tc, 'panel', { i });
  if (i > prev) { pR.to(tc, PX(i) + PW / 2, { w: 30, z: 0.9 }); pL.to(tc, PX(i) - PW / 2, { w: 15, z: 0.9 }); }
  else { pL.to(tc, PX(i) - PW / 2, { w: 30, z: 0.9 }); pR.to(tc, PX(i) + PW / 2, { w: 15, z: 0.9 }); }
  if (j < 3) mv(tc + 0.08, PX(PSEQ[j + 1]), PY + 6, 11);
});
lz.to(5.0, Math.log(1.0), SC); cy.to(5.0, 80, SC); cx.to(5.0, 150, SC);
for (let i = 0; i < 24; i += 2) cue(7.2 + i * (0.45 / 24), 'blip', { i });
// S3 models carousel
sw.to(8.0, 1240, SP); sh.to(8.0, 760, SP); sr.to(8.0, 44, SP); scol.to(8.0, WHITE, SPS); cue(8.0, 'whoosh');
lz.to(7.95, Math.log(1.2), SC); cx.to(7.95, 0, SC); cy.to(7.95, 0, SC);
const ARX = 1240 / 2 - 110, ARY = 250;
mv(7.6, ARX, ARY + 8, 6);
for (let k = 1; k < MODELS.length; k++) { click(MOD0 + k * MODD); cue(MOD0 + k * MODD, 'swipe', { k }); }
aOn.to(11.75, 0, ST);
// S4 words
sw.to(12.0, WORDS[0][2], SP); sh.to(12.0, 210, SP); sr.to(12.0, 105, SP); scol.to(12.0, INK, SPS); cue(12.0, 'whoosh');
lz.to(11.95, Math.log(1.3), SC);
sw.to(12.75, WORDS[1][2], SP); sw.to(13.5, WORDS[2][2], SP); cue(12.75, 'stat'); cue(13.5, 'stat'); cue(12.0, 'stat');
sw.to(14.2, 1340, SP); sh.to(14.2, 260, SP); sr.to(14.2, 130, SP);
for (let i = 0; i < ROOF.length; i++) if (ROOF[i] !== ' ') cue(ROOF0 + i * ROOFD, 'key');
lz.to(14.2, Math.log(1.2), { w: 3, z: 1 });
// S5 DROP: application wall, one frame re-sized per hit
AT.forEach((t, i) => { sw.to(t, AW[i], { w: 22, z: 0.75 }); sh.to(t, AH[i], { w: 22, z: 0.75 }); sr.to(t, 36 + (i % 3) * 16, SP); });
scol.to(15.95, '#DADFD3', SPS);
lz.to(15.95, Math.log(1.08), { w: 9, z: 0.85 }); cy.to(15.95, -40, SC);
const kick = new Track(0); AT.forEach(t => { kick.to(t, 1, { w: 60, z: 1 }); kick.to(t + 0.06, 0, { w: 16, z: 0.8 }); });
cue(16.0, 'drop');
// S6 stat
sw.to(ST0, 1120, SP); sh.to(ST0, 520, SP); sr.to(ST0, 60, SP); scol.to(ST0, WHITE, SPS); cue(ST0, 'whoosh');
lz.to(ST0 - 0.05, Math.log(1.3), SC); cy.to(ST0 - 0.05, 0, SC);
// S7 call
sw.to(CALL0, 1040, SP); sh.to(CALL0, 172, SP); sr.to(CALL0, 86, SP); scol.to(CALL0, INK, SPS); cue(CALL0, 'whoosh');
lz.to(CALL0 - 0.05, Math.log(1.45), SC); cy.to(CALL0 - 0.05, -40, SC);
ax.to(CALL0, 700, { w: 50, z: 1 }); ay.to(CALL0, 360, { w: 50, z: 1 });
aOn.to(CALL0 + 0.1, 1, ST);
mv(CALL0 + 0.3, -520 + 24 + 62 + 6, 8, 5.5);
click(25.5); cue(25.5, 'ring');
// S8 logo
sw.to(26.0, 820, SP); sh.to(26.0, 360, SP); sr.to(26.0, 70, SP); scol.to(25.95, WHITE, SPS);
cue(26.0, 'logo');
lz.to(25.95, Math.log(1.15), { w: 9, z: 0.85 }); cy.to(25.95, 0, SC);
mv(25.9, 900, 640, 4); aOn.to(26.3, 0, ST);
lz.to(27.2, Math.log(1.25), { w: 2.5, z: 1 }); cy.to(27.2, 100, { w: 2.5, z: 1 });
TAG.forEach((w, i) => cue(27.0 + i * 0.5, 'word', { i }));
cue(28.5, 'chime');
lz.to(28.8, Math.log(1.29), { w: 0.6, z: 1 });

// ---------- seek ----------
function pressS(t) {
  let s = 1; for (const c of clicks) s -= 0.16 * Math.exp(-(((t - c) / 0.05) ** 2));
  for (const [a, b] of holds) s -= 0.12 * (stepR(t - a, { w: 40, z: 1 }) - stepR(t - b, { w: 30, z: 0.7 }));
  return s;
}
window.seek = function (t) {
  const z = Math.exp(lz.at(t) + 0.03 * kick.at(t)), CX = cx.at(t), CY = cy.at(t);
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
  S.style.boxShadow = t > 1.5 ? `0 18px 50px rgba(30,42,24,${0.14 * clamp((t - 1.6) * 3)})` : 'none';
  S.style.transform = `translate(${X - W / 2}px,${Y - H / 2}px) scale(${ss})`;
  S.style.transformOrigin = `${W / 2}px ${H / 2}px`;
  const C = (e, x, y, v, s = 1, rot = 0) => place(e, W / 2 + x, H / 2 + y, v.o, s, v.b, rot);

  C(cOpen, 0, vis(t, 0.12, 1.55).dy, vis(t, 0.12, 1.55));
  // ---- wall unit
  { const v = vis(t, 1.65, 7.95, 0.1);
    let pi = 0, pprev = 0, tch = 0; PANT.forEach((tc, j) => { if (t >= tc) { pprev = j ? PSEQ[j - 1] : 0; pi = PSEQ[j]; tch = tc; } });
    const k = stepR(t - tch, { w: 22, z: 1 });
    cPan.forEach((d, i) => { const o = (i === pi ? (tch ? k : 1) : i === pprev && tch ? 1 - k : 0) * v.o; C(d, 0, 0, { o, b: 0 }); });
    cUp.forEach((d, i) => C(d, (i ? 1 : -1) * (W / 2 - 22), 0, v));
    cBoard.forEach((d, i) => { const vv = vis(t, 1.75 + i * 0.05, 7.95, 0.1); C(d, 0, BASEY[i] + boardOff(t, i) + vv.dy, vv); });
    // readout chip follows the dragged board
    let rd = null; for (const d of DRAGS) if (t >= d.t0 - 0.05 && t < d.t1 + 0.45) rd = d;
    if (rd) { const off = boardOff(t, rd.b); const mm = Math.round(-off / STEP) * 25; cRead.textContent = (mm > 0 ? '+' : mm < 0 ? '−' : '±') + Math.abs(mm) + ' mm';
      const rv = vis(t, rd.t0, rd.t1 + 0.35, 0.1); C(cRead, -150, BASEY[rd.b] + off - 46, rv); }
    else C(cRead, 0, 0, { o: 0, b: 0 });
    prods.forEach(p => {
      const vv = vis(t, p.tt, 7.95, 0.1); const s = stepR(t - p.tt, { w: 22, z: 0.7 });
      const by = BASEY[p.r + 1] + boardOff(t, p.r + 1); const bx = -200 + p.k * 80;
      const gap = by - (BASEY[p.r] + boardOff(t, p.r)) - 34; const hh = Math.min(p.hgt, gap); p.d.style.height = hh + 'px';
      C(p.d, bx, by - hh / 2 - 10, { o: vv.o, b: vv.b }, s);
    });
    // labels (world)
    const lv = vis(t, 2.2, 5.0, 0.1), lv2 = vis(t, 2.35, 5.0, 0.1);
    place(pitchBig, X + 330 + pitchBig.offsetWidth / 2, Y - 60 + lv.dy, lv.o, 1, lv.b);
    place(pitchSm, X + 334 + pitchSm.offsetWidth / 2, Y + 30 + lv2.dy, lv2.o, 1, lv2.b);
    const cv = vis(t, 5.05, 7.95, 0.1), tv = vis(t, 5.1, 7.95, 0.1);
    const L = pL.at(t), Rr = pR.at(t);
    panInd.style.width = (Rr - L - 16) + 'px'; panInd.style.left = (L + 2 * PW + 8) + 'px';
    panLbl.forEach((d, i) => { const near = clamp(1 - Math.abs((L + Rr) / 2 - PX(i)) / 140); d.style.color = mixc(INK, WHITE, near); });
    place(panCtl, X, Y + PY + cv.dy, cv.o, 1, cv.b);
    place(panTitle, X + 330 + panTitle.offsetWidth / 2, Y - 20 + tv.dy, tv.o * clamp((t - 5.2) * 4) * (t < 7.4 ? 1 : 0), 1, tv.b);
  }
  // ---- models
  MODELS.forEach((m, k) => {
    const tin = MOD0 + k * MODD, tout = k < MODELS.length - 1 ? tin + MODD + 0.02 : 11.95;
    const v = vis(t, tin + (k ? 0.03 : 0.08), tout, 0.14);
    C(cMod[k], (1 - v.e) * 90 - (k < MODELS.length - 1 ? clamp((t - tout) / 0.14) * 70 : 0), -60, { o: v.o, b: v.b }, 0.96 + 0.04 * v.e);
    const nv = vis(t, tin + 0.1, tout - 0.02, 0.08); C(cModN[k], -W / 2 + 70 + cModN[k].offsetWidth / 2, H / 2 - 95 + nv.dy, nv);
  });
  { let k = 0; MODELS.forEach((m, i) => { if (t >= MOD0 + i * MODD) k = i; }); cIdx.textContent = `${k + 1} / ${MODELS.length}`;
    const iv = vis(t, 8.15, 11.92, 0.1); C(cIdx, -W / 2 + 70 + cIdx.offsetWidth / 2, -H / 2 + 60, iv);
    const av = vis(t, 8.1, 11.6, 0.1); C(cArrow, ARX, ARY, av, 0.8 + 0.2 * av.e); }
  // ---- words
  WORDS.forEach(([w, t0], i) => { const tout = i < 2 ? WORDS[i + 1][1] - 0.02 : ROOF0 - 0.1; const v = vis(t, t0 + 0.06, tout, 0.08); C(cWord[i], 0, v.dy, v, 0.92 + 0.08 * v.e); });
  { const n = t < ROOF0 ? 0 : Math.min(ROOF.length, Math.floor((t - ROOF0) / ROOFD) + 1);
    cRoof.textContent = ROOF.slice(0, n); const v = vis(t, ROOF0 - 0.05, 15.97, 0.06);
    C(cRoof, 0, -22, v); const sv = vis(t, 15.45, 15.97, 0.05); C(cSub, 0, 66 + sv.dy, sv); }
  // ---- application wall
  cApp.forEach((d, i) => {
    const tout = i < AT.length - 1 ? AT[i + 1] - 0.005 : 21.95;
    const v = vis(t, AT[i] + 0.01, tout, 0.04); const s = stepR(t - AT[i], { w: 22, z: 0.7 });
    const sc = Math.max(W / 1200, H / 700) * lerp(1.12, 1, clamp(s, 0, 1.3));
    C(d, 0, 0, { o: v.o, b: v.b * 0.5 }, sc);
    const nv = vis(t, AT[i] + 0.06, tout, 0.04); C(cAppN[i], -W / 2 + 40 + cAppN[i].offsetWidth / 2, H / 2 - 50, { o: APPS[i][1] ? nv.o : 0, b: nv.b });
  });
  { const v = vis(t, 16.1, 21.95, 0.1); place(wallTitle, X, Y - 395 + v.dy, v.o, 1, v.b); }
  // ---- stat
  { const v = vis(t, ST0 + 0.06, CALL0 - 0.05, 0.1); C(cStat.box, 0, -90 + v.dy, v);
    cStat.slots.forEach((sl, k) => { sl.st.style.transform = `translateY(${-odoV(t, ST0 + 0.05 + k * 0.05, 10 + sl.d) * cStat.h}px)`; });
    const lv = vis(t, ST0 + 0.2, CALL0 - 0.05, 0.1); C(cStatL, 0, 50 + lv.dy, lv);
    const iv = vis(t, 23.0, CALL0 - 0.05, 0.1); C(cIso, 0, 160 + iv.dy, iv, 0.9 + 0.1 * iv.e); }
  // ---- call
  { const v = vis(t, CALL0 + 0.1, 25.95, 0.1); const ring = Math.exp(-(((t - 25.6) / 0.25) ** 2));
    C(cPhoneBg, -W / 2 + 24 + 62, 0, v, 0.8 + 0.2 * v.e + 0.08 * Math.exp(-(((t - 25.52) / 0.08) ** 2)));
    C(cPhone, -W / 2 + 24 + 62, 0, v, 1, 14 * Math.sin((t - 25.5) * 40) * ring * (t > 25.5));
    const nv = vis(t, CALL0 + 0.12, 25.95, 0.1); C(cNum.box, 64, nv.dy, nv);
    cNum.slots.forEach((sl, i) => { sl.st.style.transform = `translateY(${-odoV(t, CALL0 + 0.15 + i * 0.035, 10 + sl.d) * cNum.h}px)`; });
    const lv = vis(t, CALL0 + 0.25, 25.92, 0.1); place(callLbl, X, Y - 165 + lv.dy, lv.o, 1, lv.b); }
  // ---- logo
  { const s = stepR(t - 26.0, { w: 15, z: 0.72 });
    C(cLogo, 0, 0, { o: clamp((t - 26.0) / 0.05), b: (1 - s) * 6 }, lerp(1.15, 1, s));
    const ws = tagW.map(d => d.offsetWidth); const tot = ws.reduce((a, b) => a + b, 0) + 2 * 24; let x = -tot / 2;
    tagW.forEach((d, i) => { const v = vis(t, 27.0 + i * 0.5, null); place(d, x + ws[i] / 2, 300 + v.dy, v.o, 0.9 + 0.1 * v.e, v.b); x += ws[i] + 24; });
    const uv = vis(t, 28.5, null); place(urlL, 0, 385 + uv.dy, uv.o, 1, uv.b); }

  // ---- cursor
  const wx = ax.at(t), wy = ay.at(t);
  const scx = 960 + (wx - CX) * z, scy = 540 + (wy - CY) * z;
  const dt = 1 / 120; const vx = ((ax.at(t + dt) - ax.at(t - dt)) * z) / (2 * dt);
  const lean = clamp(-vx * 0.0045, -14, 14); const ps = pressS(t), on = clamp(aOn.at(t));
  cur.style.transform = `translate(${scx - 4}px,${scy - 3}px) rotate(${lean}deg) scale(${ps})`; cur.style.transformOrigin = '4px 3px'; cur.style.opacity = on;
  pill.style.transform = `translate(${scx + 30 + clamp(-vx * 0.012, -40, 40)}px,${scy + 44}px) scale(${0.7 + 0.3 * on})`; pill.style.opacity = on;
  let rp = 0, rs = 0;
  for (const c of [...clicks, ...holds.map(h => h[0])]) { const d = t - c; if (d >= 0 && d < 0.4) { rp = 1 - d / 0.4; rs = 0.3 + 1.2 * stepR(d, { w: 14, z: 1 }); } }
  ripple.style.transform = `translate(${scx - 50}px,${scy - 50}px) scale(${rs})`; ripple.style.opacity = rp * 0.85 * on;
};
window.M = { dur: DUR, cues: cues.sort((a, b) => a.t - b.t) };
document.fonts.ready.then(() => {
  Promise.all([...document.images].map(i => i.complete ? 1 : new Promise(r => { i.onload = i.onerror = r; }))).then(() => { window.seek(0); window.READY = true; });
});
