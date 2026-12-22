// Tuana's — "Për çdo rast, një dhuratë." Instagram Reel 1080x1920. Every frame = seek(t), pure.
(function () {
const DUR = 20.5;
const clamp = (v, a = 0, b = 1) => Math.max(a, Math.min(b, v));
const lerp = (a, b, k) => a + (b - a) * k;
const sm = x => { x = clamp(x); return x * x * (3 - 2 * x); };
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
function vis(t, tin, tout, dOut = 0.16) {
  const e = stepR(t - tin, { w: 22, z: 1 }), x = tout == null ? 0 : clamp((t - tout) / dOut), xo = x * x;
  return { o: e * (1 - xo), b: (1 - e) * 14 + xo * 14, dy: (1 - e) * 26 - xo * 14, e };
}
const hex = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16));
const mix = (a, b, k) => { const A = hex(a), B = hex(b); return '#' + A.map((v, i) => Math.round(lerp(v, B[i], k)).toString(16).padStart(2, '0')).join(''); };
const cues = []; const cue = (t, type, extra = {}) => cues.push({ t, type, ...extra });

const BR = '#5E1424', BR2 = '#4A0F1C', GOLD = '#C9A24A', GOLDL = '#E3C98E', CREAM = '#F8F3EC', INK = '#2A1D20', GREY = '#6E6163';
const SP = { w: 16, z: 0.78 }, SPF = { w: 22, z: 0.85 }, SPC = { w: 13, z: 0.86 };
const stage = document.getElementById('stage');
const E = (html, css = '', cls = '') => { const d = document.createElement('div'); d.className = 'c ' + cls; d.innerHTML = html; d.style.cssText += css; stage.appendChild(d); return d; };
function place(e, x, y, o = 1, s = 1, b = 0, rot = 0) {
  e.style.transform = `translate(${x}px,${y}px) translate(-50%,-50%) scale(${s}) rotate(${rot}deg)`;
  e.style.opacity = o; e.style.filter = b > 0.05 ? `blur(${b}px)` : 'none'; e.style.visibility = o < 0.003 ? 'hidden' : 'visible';
}
const WM = (px, col, ap = '#C39A4B') => `<span class="gv" style="font-size:${px}px;color:${col};line-height:1.1">Tuana<span style="color:${ap};font-size:.7em;vertical-align:.08em">’</span><span class="pa" style="font-size:.84em;margin-left:-.01em">s</span></span>`;

// ---------- layers ----------
// intro logo on cream
const kmA = E('<img src="img/kmark.svg" style="width:170px;display:block">');
const wmA = E(WM(170, BR), 'padding:0 30px');
const tagA = E('Dhurata · Kafe · Çaj · Erëza', 'font-size:30px;letter-spacing:7px;color:' + GREY, 'on');
cue(0.05, 'mark'); cue(0.5, 'write');
// burgundy wipe
const wipe = E('', `border-radius:50%;background:radial-gradient(circle at 50% 42%,#7A1C30 0%,${BR} 38%,${BR2} 100%)`);
const dots = E('', `width:1080px;height:1920px;opacity:0;background-image:radial-gradient(rgba(227,201,142,.20) 1.6px,transparent 1.8px);background-size:46px 46px`);
const rWipe = new Track(0).to(1.45, 1250, { w: 7.5, z: 1 });
cue(1.45, 'wipe');
// top wordmark (cream)
const wmB = E(WM(92, CREAM, GOLDL), 'padding:0 20px');
cue(1.75, 'pluck', { n: 0 });
// headline (3 sets, blur swaps)
const HEAD = [
  ['Për çdo rast,', `një <span style="color:${GOLDL}">dhuratë.</span>`, 2.0, 2.5, 13.0],
  ['Ta sjellim', `në <span style="color:${GOLDL}">derë.</span>`, 13.0, 13.25, 15.5],
  ['Gati për ta bërë', `dikë të <span style="color:${GOLDL}">lumtur?</span>`, 15.5, 15.75, 17.2],
];
const hEls = HEAD.map(h => [E(h[0], `font-size:88px;color:${CREAM};letter-spacing:-1px`, 'pf'), E(h[1], `font-size:88px;color:${CREAM};letter-spacing:-1px`, 'pf')]);
HEAD.forEach((h, i) => { cue(h[2], 'word', { i: i * 2 }); cue(h[3], 'word', { i: i * 2 + 1 }); });

// the card: one shape, never cut
const card = E('', 'box-shadow:0 40px 90px rgba(30,4,10,.35)');
const cx = new Track(540), cy = new Track(2500), cw = new Track(940), ch = new Track(900), cr = new Track(60), csc = new Track(1);
cy.to(2.45, 1015, SPC); cue(2.45, 'card');
cy.to(13.0, 1010, SPC); ch.to(13.0, 800, SPC);
cy.to(15.5, 1070, SPC); cw.to(15.5, 660, SPC); ch.to(15.5, 160, SPC); cr.to(15.5, 80, SPC);
csc.to(16.45, 0.93, { w: 40, z: 1 }).to(16.6, 1, { w: 18, z: 0.5 });
cy.to(17.2, 960, { w: 9, z: 1 }); cw.to(17.2, 1500, { w: 9, z: 1 }); ch.to(17.2, 2600, { w: 9, z: 1 }); cr.to(17.2, 0, { w: 9, z: 1 });
cue(13.0, 'morph'); cue(15.5, 'morph'); cue(17.2, 'expand');

// occasions
const OCC = [
  { k: 'Fejesë', f: 't-fejese', name: 'Tabaka e fejesës', sub: 'Tabaka e artë drejtkëndëshe', col: '#FAEEF0' },
  { k: 'Bajram', f: 't-bajram', name: 'Tabaka e Bajramit', sub: 'Tabaka e artë drejtkëndëshe', col: '#FBF4E4' },
  { k: 'Ditëlindje', f: 't-ditelindje', name: 'Gëzuar ditëlindjen', sub: 'Tabaka kristali e rrumbullakët', col: '#EFF4EF' },
  { k: 'Lindje', f: 't-lindje', name: 'Mirë se erdhe, bebe', sub: 'Tabaka e vogël kristali', col: '#EDF2F9' },
  { k: 'Faleminderit', f: 't-faleminderit', name: 'Faleminderit, kristal', sub: 'Tabaka kristali e rrumbullakët', col: '#F8EFE4' },
];
const T0 = 3.0, SLOT = 2.0, TEND = 13.0;
OCC.forEach((o, i) => {
  o.t = T0 + i * SLOT; o.tn = i < OCC.length - 1 ? o.t + SLOT : TEND;
  o.title = E(o.k, `font-size:66px;color:${BR}`, 'pf');
  o.l1 = E(o.name, `font-size:38px;font-weight:600;color:${INK}`, 'on');
  o.l2 = E(o.sub, `font-size:31px;line-height:1;color:${GREY}`, 'on');
  o.tray = E('', 'width:620px;height:651px', 'tray');
  o.tx = new Track(980).to(o.t, 0, SP).to(o.tn, -980, SPF);
  o.tr = new Track(16).to(o.t, 0, SP).to(o.tn, -16, SPF);
  cue(o.t, 'swap', { i });
});
// chips row (mirrors the site's occasion switcher)
const chipBox = E('', `height:84px;border-radius:42px;background:rgba(0,0,0,.20);border:1.5px solid rgba(227,201,142,.28)`);
const chipPill = E('', `height:66px;border-radius:33px;background:${GOLDL}`);
const chipEls = OCC.map(o => E(o.k, `font-size:31px;font-weight:500;color:${CREAM}`, 'on'));
// feature rows
const ICON = {
  truck: '<path d="M2.5 6.5h11v9h-11z"/><path d="M13.5 9.5h4l3 3.2v2.8h-7z"/><circle cx="6.5" cy="17" r="1.9"/><circle cx="16.8" cy="17" r="1.9"/>',
  cash: '<rect x="2.5" y="6" width="19" height="12" rx="2"/><circle cx="12" cy="12" r="3"/><path d="M5.5 9v0M18.5 15v0"/>',
  card: '<rect x="3" y="5.5" width="18" height="13" rx="2"/><path d="M3.5 7.5l8.5 6 8.5-6"/>',
  hand: '<path d="M12 20s-7.5-4.6-7.5-10.2A4.1 4.1 0 0 1 12 7.4a4.1 4.1 0 0 1 7.5 2.4C19.5 15.4 12 20 12 20z"/>',
};
const ROWS = [['truck', 'Dërgesa në Ballkan', 'Në 6 vende'], ['cash', 'Pagesa në dorëzim', 'Paguan kur e merr'], ['card', 'Kartolinë falas', 'Me mesazhin tënd'], ['hand', 'Përgatitur me dorë', 'Ditën e dërgesës']]
  .map(([ic, a, b], j) => ({ t: 13.5 + j * 0.5, el: E(`<div style="display:flex;align-items:center;gap:34px"><div style="width:104px;height:104px;border-radius:52px;background:#F3E6C4;display:flex;align-items:center;justify-content:center"><svg width="54" height="54" viewBox="0 0 24 24" fill="none" stroke="${BR}" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round">${ICON[ic]}</svg></div><div><div style="font-size:44px;font-weight:600;color:${INK};line-height:1.15">${a}</div><div style="font-size:32px;color:${GREY};line-height:1.3">${b}</div></div></div>`, '', 'on') }));
ROWS.forEach((r, j) => cue(r.t, 'row', { i: j }));
// CTA
const cta = E(`<span style="display:inline-flex;align-items:center;gap:20px"><svg width="54" height="54" viewBox="0 0 24 24" fill="none" stroke="${BR}" stroke-width="1.9" stroke-linecap="round"><circle cx="12" cy="12" r="9.2"/><path d="M12 8v8M8 12h8"/></svg>Krijo tabakanë</span>`, `font-size:52px;font-weight:600;color:${BR}`, 'on');
const ripple = E('', 'border-radius:50%;background:rgba(255,255,255,.55)');
cue(15.75, 'cta'); cue(16.45, 'tap');
// outro on cream
const kmC = E('<img src="img/kmark.svg" style="width:180px;display:block">');
const wmC = E(WM(176, BR), 'padding:0 30px');
const tagC = E('Dhurata, kafe, çaj dhe erëza.', `font-size:46px;color:${INK}`, 'pf');
const url = E('tuanasks.com', `font-size:48px;font-weight:600;color:${CREAM};background:${BR};padding:26px 64px;border-radius:60px;letter-spacing:.5px`, 'on');
const small = E('Dërgesë në 6 vende të Ballkanit · Pagesa në dorëzim', `font-size:29px;color:${GREY}`, 'on');
cue(17.5, 'logo'); cue(17.75, 'write'); cue(18.25, 'word', { i: 6 }); cue(18.5, 'url'); cue(18.75, 'pluck', { n: 2 });

// stacking order
[kmA, wmA, tagA, wipe, dots, wmB, ...hEls.flat(), chipBox, chipPill, ...chipEls, card, ...OCC.flatMap(o => [o.title, o.l1, o.l2, o.tray]), ...ROWS.map(r => r.el), cta, ripple, kmC, wmC, tagC, url, small]
  .forEach((e, i) => { e.style.zIndex = i + 1; });

// tray fill choreography (set after svgs load)
function prepTray(o, i) {
  const svg = o.tray.querySelector('svg');
  o.comps = [...svg.querySelectorAll(':scope > g.sl[clip-path]')].map(g => g.querySelector(':scope > g'));
  o.bow = svg.querySelector(':scope > g.bw');
  const step = i < 2 ? 0.125 : 0.0625;
  o.ct = o.comps.map((_, k) => o.t + 0.25 + k * step);
  o.bt = o.ct[o.ct.length - 1] + (i < 2 ? 0.25 : 0.19);
  o.ct.forEach((tt, k) => cue(tt, 'pop', { k, i }));
  cue(o.bt, 'bow', { i });
}

// ---------- seek ----------
window.seek = function (t) {
  // intro
  { const s = stepR(t - 0.05, { w: 14, z: 0.62 }); place(kmA, 540, 760, clamp(s * 3), lerp(0.4, 1, s), (1 - clamp(s)) * 6);
    const u = sm((t - 0.5) / 0.8); wmA.style.clipPath = `inset(-20% ${(1 - u) * 100}% -20% 0)`; place(wmA, 540, 1010, u > 0 ? 1 : 0);
    const v = vis(t, 0.95, null); place(tagA, 540, 1135 + v.dy, v.o, 1, v.b); }
  { const r = rWipe.at(t); wipe.style.width = wipe.style.height = 2 * r + 'px'; place(wipe, 540, 800, r > 1 ? 1 : 0);
    place(dots, 540, 960, 0.5 * sm((t - 1.6) / 0.8) * (1 - sm((t - 17.2) / 0.3))); }
  { const v = vis(t, 1.75, 17.2); place(wmB, 540, 235 + v.dy, v.o, 1, v.b); }
  HEAD.forEach((h, i) => { const a = vis(t, h[2], h[4]), b = vis(t, h[3], h[4]);
    place(hEls[i][0], 540, 350 + a.dy, a.o, 1, a.b); place(hEls[i][1], 540, 448 + b.dy, b.o, 1, b.b); });
  // card colour
  let col = '#FFFDF9';
  for (const [tk, cc] of [...OCC.map(o => [o.t - 0.3, o.col]), [12.7, '#FFFDF9'], [15.3, GOLDL], [17.0, CREAM]])
    if (t >= tk) { const k = sm((t - tk) / 0.35); col = k >= 1 ? cc : mix(col, cc, k); }
  card.style.background = col; card.style.borderRadius = cr.at(t) + 'px';
  card.style.width = cw.at(t) + 'px'; card.style.height = ch.at(t) + 'px';
  place(card, cx.at(t), cy.at(t), t > 2.3 ? 1 : 0, csc.at(t));
  // occasions
  OCC.forEach((o, i) => {
    const v1 = vis(t, o.t + 0.05, o.tn), v2 = vis(t, o.t + 0.4, o.tn), v3 = vis(t, o.t + 0.5, o.tn);
    place(o.title, 540, 640 + v1.dy, v1.o, 1, v1.b);
    place(o.l1, 540, 1335 + v2.dy, v2.o, 1, v2.b);
    place(o.l2, 540, 1402 + v3.dy, v3.o, 1, v3.b);
    const x = o.tx.at(t); place(o.tray, 540 + x, 982 + Math.abs(x) * 0.04, Math.abs(x) < 1100 ? 1 : 0, 1, 0, o.tr.at(t));
    if (o.comps) {
      o.comps.forEach((g, k) => { const tt = o.ct[k]; if (t < tt) { g.style.opacity = 0; return; }
        const s = stepR(t - tt, { w: 24, z: 0.55 }); g.style.opacity = clamp((t - tt) / 0.05);
        g.style.transform = `translateY(${(1 - s) * -22}px) scale(${lerp(0.55, 1, s)})`; });
      if (t < o.bt) o.bow.style.opacity = 0; else { const s = stepR(t - o.bt, { w: 20, z: 0.5 });
        o.bow.style.opacity = clamp((t - o.bt) / 0.04); o.bow.style.transform = `scale(${lerp(0.3, 1, s)}) rotate(${(1 - s) * -10}deg)`; }
    }
  });
  // chips
  { const v = vis(t, 3.0, TEND); const ws = chipEls.map(e => e.offsetWidth + 56); const W = ws.reduce((a, b) => a + b, 0) + 16;
    let x = 540 - W / 2 + 8; const xs = ws.map(w => { const c = x + w / 2; x += w; return c; });
    place(chipBox, 540, 1560 + v.dy, v.o, 1, v.b); chipBox.style.width = W + 'px';
    let L = xs[0] - ws[0] / 2, R = xs[0] + ws[0] / 2;
    OCC.forEach((o, i) => { if (i === 0) return; const fast = { w: 26, z: 0.9 }, slow = { w: 15, z: 0.9 };
      const dl = xs[i] - ws[i] / 2 - (xs[i - 1] - ws[i - 1] / 2), dr = xs[i] + ws[i] / 2 - (xs[i - 1] + ws[i - 1] / 2);
      L += dl * stepR(t - o.t, slow); R += dr * stepR(t - o.t, fast); });
    chipPill.style.width = (R - L - 6) + 'px'; place(chipPill, (L + R) / 2, 1560 + v.dy, v.o, 1, v.b);
    let act = 0; OCC.forEach((o, i) => { if (t >= o.t + 0.08) act = i; });
    chipEls.forEach((e, i) => { e.style.color = i === act ? BR : CREAM; e.style.fontWeight = i === act ? 600 : 500; place(e, xs[i], 1560 + v.dy, v.o, 1, v.b); }); }
  // rows
  ROWS.forEach((r, j) => { const v = vis(t, r.t, 15.45); place(r.el, 120 + r.el.offsetWidth / 2 + (1 - v.e) * 70, 720 + j * 196 + v.dy * 0.3, v.o, 1, v.b); });
  // CTA + tap
  { const v = vis(t, 15.75, 17.15); place(cta, 540, 1070, v.o, csc.at(t) * (0.92 + 0.08 * v.e), v.b);
    const d = t - 16.45; const rr = d > 0 ? 40 + 300 * (1 - Math.exp(-d * 6)) : 0; ripple.style.width = ripple.style.height = 2 * rr + 'px';
    place(ripple, 540, 1070, d > 0 && t < 17.2 ? 0.5 * Math.exp(-d * 4) : 0);
    ripple.style.clipPath = 'none'; }
  // outro
  { const s = stepR(t - 17.5, { w: 14, z: 0.62 }); place(kmC, 540, 660, t > 17.5 ? clamp(s * 3) : 0, lerp(0.4, 1, s), (1 - clamp(s)) * 6);
    const u = sm((t - 17.75) / 0.7); wmC.style.clipPath = `inset(-20% ${(1 - u) * 100}% -20% 0)`; place(wmC, 540, 920, u > 0 ? 1 : 0);
    const a = vis(t, 18.25, null), b = vis(t, 18.5, null), c = vis(t, 18.75, null);
    place(tagC, 540, 1060 + a.dy, a.o, 1, a.b); place(url, 540, 1200 + b.dy, b.o, 0.9 + 0.1 * b.e, b.b); place(small, 540, 1330 + c.dy, c.o, 1, c.b); }
};

Promise.all([document.fonts.ready, ...OCC.map((o, i) => fetch('img/' + o.f + '.svg').then(r => r.text()).then(s => { o.tray.innerHTML = s; prepTray(o, i); })),
  ...[...document.images].map(i => i.complete ? 1 : new Promise(r => { i.onload = i.onerror = r; }))])
  .then(() => document.fonts.ready).then(() => { cues.sort((a, b) => a.t - b.t); window.M = { dur: DUR, cues }; window.seek(0); window.READY = true; });
})();
