// PasaDoner launch film. Every pixel is a pure function of t inside seek(t).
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
class CTrack { // colour on springs (rgb)
  constructor(hex) { const c = rgb(hex); this.r = new Track(c[0]); this.g = new Track(c[1]); this.b = new Track(c[2]); }
  to(t, hex, sp) { const c = rgb(hex); this.r.to(t, c[0], sp); this.g.to(t, c[1], sp); this.b.to(t, c[2], sp); return this; }
  at(t) { return `rgb(${clamp(this.r.at(t), 0, 255) | 0},${clamp(this.g.at(t), 0, 255) | 0},${clamp(this.b.at(t), 0, 255) | 0})`; }
}
function rgb(h) { h = h.replace('#', ''); return [0, 2, 4].map(i => parseInt(h.substr(i, 2), 16)); }
function vis(t, tin, tout, dOut = 0.12) {
  const e = stepR(t - tin, { w: 26, z: 1 }), x = tout == null ? 0 : clamp((t - tout) / dOut), xo = x * x;
  return { o: e * (1 - xo), b: (1 - e) * 10 + xo * 10, dy: (1 - e) * 16 - xo * 10, e };
}
const SP = { w: 14, z: 0.82 }, SPS = { w: 10, z: 0.86 }, SC = { w: 6.5, z: 1 }, ST = { w: 26, z: 1 }, SK = { w: 20, z: 0.78 };
const INK = '#17120F', CREAM = '#F1EDD7', ORANGE = '#FF3F00', WHITE = '#FFFCF2', YEL = '#DDA302', MEAT = '#8A4519';

// ---------- cues (single source of truth for sound) ----------
const cues = [];
const cue = (t, type, extra = {}) => cues.push({ t, type, ...extra });

// ---------- DOM ----------
const world = document.getElementById('world'), hud = document.getElementById('hud');
function el(tag, cls, parent, html) { const e = document.createElement(tag); if (cls) e.className = cls; if (html != null) e.innerHTML = html; (parent || world).appendChild(e); return e; }
function place(e, x, y, o = 1, s = 1, b = 0, rot = 0) {
  e.style.transform = `translate(${x}px,${y}px) translate(-50%,-50%) rotate(${rot}deg) scale(${s})`;
  e.style.opacity = o; e.style.filter = b > 0.05 ? `blur(${b}px)` : 'none';
  e.style.visibility = o < 0.003 ? 'hidden' : 'visible';
}

// world-level elements behind the shape
const rod = el('div', 'abs'); rod.style.cssText += 'width:16px;border-radius:8px;background:#8C8F94';
const sideLabel = el('div', 'c amr'); sideLabel.style.fontSize = '64px';
const callLabel = el('div', 'c amr', null, 'Na telefononi'); callLabel.style.fontSize = '58px';
const tagLine = el('div', 'c amr', null, 'Gjithmonë e freskët!'); tagLine.style.cssText += 'font-size:72px;color:' + ORANGE;
const urlLine = el('div', 'c', null, 'pasadonerks.com'); urlLine.style.cssText += 'font-size:38px;font-weight:600;color:#5b5148;letter-spacing:.5px';

// the wall of tiles (behind the shape)
const MENU = [ // name, img  (the real PasaDoner menu)
  ['DoneRoll Chicken', 'ChickenRoll.png'], ['DoneRoll Beef', 'BeefRoll.png'], ['DoneRoll Mix', 'MixRoll-L-XL.png'],
  ["Chickn'Buk", 'DONERNBUK-2-e1762986501342.png'], ['Chicken Plate', 'Chicken_fries_plate.png'], ['Iskender', 'ISKENDERPASA.png'],
  ['Beef Plate', 'Doner-Vici-ne-pjate.png'], ['Big Chicken Meal', 'BIGChickenMealXL.png'], ['Big Beef Meal', 'BIGBeefMealXL.png'],
  ['PasaFRIES', 'pomfriti1.png'], ['Ajran', 'Ajran6.png'], ['Garlic Sos', 'Garlic_Sos.png'], ['Chilli Sos', 'Chilli_Sos.png'],
  ['Cocktail Sos', 'Cocktail_Sos.png'],
];
const GX = c => (c - 2) * 310, GY = r => (r - 1) * 330;
// slot order: spiral-ish around the centre (centre = the shape, Big MIX Meal)
const SLOTS = [[1, 1], [3, 1], [2, 0], [2, 2], [0, 1], [4, 1], [1, 0], [3, 2], [3, 0], [1, 2], [0, 0], [4, 2], [4, 0], [0, 2]];
const SLAM = [16.5, 17, 17.5, 18, 18.5, 19, 19.5, 20, 20.25, 20.5, 20.75, 21, 21.125, 21.25];
const tiles = MENU.map((m, i) => {
  const d = el('div', 'tile', null, `<img src="img/${m[1]}"><div class="nm">${m[0]}</div>`);
  const [c, r] = SLOTS[i];
  const tt = SLAM[i];
  cue(tt, 'slam', { i, n: MENU.length });
  return { d, x: GX(c), y: GY(r), tt, col: new CTrack(ORANGE).to(tt + 0.06, WHITE, { w: 12, z: 1 }), s: new Track(0).to(tt, 1, { w: 17, z: 0.74 }) };
});

// ---------- THE SHAPE ----------
const S = el('div'); S.id = 'S';
const sx = new Track(0), sy = new Track(0), sw = new Track(380), sh = new Track(124), sr = new Track(62);
const scol = new CTrack(INK);
// content layers (positioned relative to shape centre)
function inS(html, cls = 'c') { return el('div', cls, S, html); }
const cHungry = inS('Ke uri?', 'c amr'); cHungry.style.cssText += 'font-size:64px;color:' + CREAM;
const cRing = inS('<svg width="76" height="76" viewBox="0 0 76 76"><circle cx="38" cy="38" r="30" fill="none" stroke="rgba(241,237,215,.18)" stroke-width="7"/><path d="M38 8 A30 30 0 0 1 68 38" fill="none" stroke="#FF3F00" stroke-width="7" stroke-linecap="round"/></svg>');
const cMeat = inS(''); cMeat.style.cssText += 'width:260px;height:640px;background:repeating-linear-gradient(176deg,#9C5526 0 22px,#7A3B17 22px 34px,#B86A2E 34px 46px,#8F4C20 46px 60px)';
const cShine = inS(''); cShine.style.cssText += 'width:34px;height:470px;border-radius:17px;background:rgba(255,236,200,.22)';
const cShave = inS(''); cShave.style.cssText += 'width:64px;border-radius:32px;background:#E0A35A';
// tabs
const TABS = ['Beef', 'Chicken', 'Mix'];
const cInd = inS(''); cInd.style.cssText += 'height:98px;border-radius:49px;background:' + ORANGE;
const cTabs = TABS.map(n => { const d = inS(n, 'c amr'); d.style.fontSize = '54px'; return d; });
// product card
const cImg = {
  roll: inS('<img src="img/MixRoll-L-XL.png" style="height:400px;display:block">'),
  fries: inS('<img src="img/pomfriti1.png" style="height:370px;display:block">'),
  ajran: inS('<img src="img/Ajran6.png" style="height:350px;display:block">'),
};
const cTitle = inS('', 'c amr'); cTitle.style.cssText += 'font-size:76px;color:' + INK;
const cCaret = inS(''); cCaret.style.cssText += 'width:5px;height:66px;border-radius:3px;background:' + ORANGE;
const cSub = inS('Beef + Chicken'); cSub.style.cssText += 'font-size:32px;font-weight:500;color:#7a6f63';
const cSub2 = inS('DoneRoll + PasaFRIES + Ajran'); cSub2.style.cssText += 'font-size:32px;font-weight:500;color:#7a6f63';
const SAUCES = [['Garlic', '#17120F'], ['Chilli', ORANGE], ['Cocktail', '#E8833A']];
const cChips = SAUCES.map(([n]) => {
  const d = inS(`<span class="ck" style="display:inline-block;overflow:hidden;vertical-align:middle;width:0px"><svg width="30" height="30" viewBox="0 0 30 30" style="display:block"><path d="M6 15.5l6 6L24 9" fill="none" stroke="#F1EDD7" stroke-width="3.6" stroke-linecap="round" stroke-linejoin="round"/></svg></span><span class="lb">${n}</span>`);
  d.style.cssText += 'height:70px;line-height:70px;padding:0 24px;border-radius:35px;font-size:32px;font-weight:700;box-sizing:border-box;display:flex;align-items:center;gap:0px';
  return d;
});
const TOG = [['+ PasaFRIES'], ['+ Ajran']];
const cTog = TOG.map(([n]) => {
  const d = inS(`<span style="font-size:36px;font-weight:700">${n}</span><span class="sw" style="position:relative;display:inline-block;width:96px;height:54px;border-radius:27px;margin-left:18px"><span class="kn" style="position:absolute;top:6px;height:42px;border-radius:21px;background:#fff"></span></span>`);
  d.style.cssText += 'display:flex;align-items:center';
  return d;
});
const cBtn = inS('Shijoje!', 'c amr'); cBtn.style.cssText += `font-size:46px;color:${CREAM};background:${INK};height:96px;line-height:96px;padding:0 64px;border-radius:48px`;
// tile state of the shape
const cTileImg = inS('<img src="img/BIGMixMealXL.png" style="max-width:230px;max-height:180px;display:block">');
const cTileNm = inS('Big MIX Meal', 'c amr'); cTileNm.style.cssText += 'font-size:30px;color:' + INK;
// slogan pill
const WORDS = ['Gjithmonë', 'e', 'freskët!'];
const cWords = WORDS.map(w => { const d = inS(w, 'c amr'); d.style.cssText += 'font-size:116px;color:' + CREAM; return d; });
// call pill
const cPhone = inS(`<svg width="62" height="62" viewBox="0 0 24 24" style="display:block"><path d="M6.6 3.5h2.6l1.4 4-2 1.5a12 12 0 0 0 6.4 6.4l1.5-2 4 1.4v2.6a2 2 0 0 1-2 2A16.5 16.5 0 0 1 4.6 5.5a2 2 0 0 1 2-2z" fill="none" stroke="#F1EDD7" stroke-width="1.9" stroke-linejoin="round"/></svg>`);
const cPhoneBg = inS(''); cPhoneBg.style.cssText += 'width:124px;height:124px;border-radius:62px;background:' + ORANGE;
S.insertBefore(cPhoneBg, cPhone);
const PHONE = '+383 45 10 20 32';
const cNum = inS(''); cNum.style.cssText += `font-size:76px;font-weight:800;color:${CREAM};height:92px;line-height:92px;letter-spacing:1px;font-variant-numeric:tabular-nums`;
const odo = [];
for (const ch of PHONE) {
  if (/\d/.test(ch)) {
    const s = document.createElement('span'); s.className = 'slot'; s.style.height = '92px';
    const st = document.createElement('span'); st.className = 'strip';
    for (let k = 0; k < 30; k++) { const q = document.createElement('span'); q.textContent = k % 10; q.style.height = '92px'; st.appendChild(q); }
    s.appendChild(st); cNum.appendChild(s); odo.push({ s, st, d: +ch });
  } else { const s = document.createElement('span'); s.textContent = ch === ' ' ? '  ' : ch; s.style.display = 'inline-block'; cNum.appendChild(s); }
}
// logo
const cLogo = el('div', 'c', null, '<img src="img/cropped-cropped-Logo_Some.png" style="width:780px;display:block">');

// ---------- CURSOR (screen space, world-anchored) ----------
const cur = el('div', 'abs', hud, `<svg width="46" height="54" viewBox="0 0 46 54" style="display:block;overflow:visible"><path d="M4 3 L4 41 L14.5 31.5 L21 47 L28 44 L21.5 29 L36 29 Z" fill="#17120F" stroke="#FFFCF2" stroke-width="3" stroke-linejoin="round"/></svg>`);
const pill = el('div', 'abs', hud, 'Ti'); pill.style.cssText += `background:${ORANGE};color:#FFFCF2;font:700 24px Inter,sans-serif;padding:8px 18px;border-radius:20px`;
const ripple = el('div', 'abs', hud); ripple.style.cssText += 'width:100px;height:100px;border-radius:50%;border:4px solid ' + ORANGE + ';box-sizing:border-box';
const caretCanvas = null;

// ---------- TIMELINE ----------
// camera
const cx = new Track(0), cy = new Track(0), lz = new Track(Math.log(2.05));
lz.to(0.0, Math.log(2.3), { w: 2.2, z: 1 });
// cursor (world coords)
const ax = new Track(620), ay = new Track(430), aOn = new Track(0);
const clicks = [];   // press times
const holds = [];    // [down, up]
function click(t, kind = 'click') { clicks.push(t); cue(t, kind); }

// S0 intro: "Ke uri?" pill, cursor clicks on beat 3
cue(0.0, 'pop');
aOn.to(0.25, 1, ST); ax.to(0.3, 40, { w: 5.5, z: 1 }); ay.to(0.3, 30, { w: 5.5, z: 1 });
click(1.5);
// S1 loader -> spit
sw.to(1.55, 132, SP); sh.to(1.55, 132, SP); sr.to(1.55, 66, SP); cue(1.55, 'morph');
sw.to(2.45, 250, SP); sh.to(2.45, 560, SP); sr.to(2.45, 92, SP); scol.to(2.45, MEAT, SPS); cue(2.45, 'whoosh');
lz.to(2.4, Math.log(1.32), SC); cx.to(2.4, 190, SC); cy.to(2.4, 0, SC);
cue(2.75, 'word'); cue(3.0, 'word'); cue(3.25, 'word');
ax.to(2.9, 0, { w: 7, z: 1 }); ay.to(2.9, -250, { w: 7, z: 1 });
// knife drag down the spit 3.5 -> 4.5
holds.push([3.5, 4.5]); cue(3.5, 'press'); cue(3.5, 'shave', { dur: 0.95 });
ay.to(3.56, 245, { w: 6.5, z: 1 });
cue(4.5, 'release');
// S2 tabs
sw.to(4.5, 990, SP); sh.to(4.5, 136, SP); sr.to(4.5, 68, SP); scol.to(4.5, WHITE, SPS); cue(4.52, 'whoosh');
lz.to(4.45, Math.log(1.5), SC); cx.to(4.45, 0, SC);
const indL = new Track(-460), indR = new Track(-160);
ax.to(4.7, 0, { w: 6, z: 1 }); ay.to(4.7, 12, { w: 6, z: 1 });
click(5.5); indR.to(5.5, 160, { w: 30, z: 0.9 }); indL.to(5.5, -140, { w: 15, z: 0.9 });
ax.to(5.75, 312, { w: 7, z: 1 }); ay.to(5.75, 10, { w: 7, z: 1 });
click(6.5); indR.to(6.5, 465, { w: 30, z: 0.9 }); indL.to(6.5, 165, { w: 15, z: 0.9 });
cue(5.5, 'tab'); cue(6.5, 'tab'); cue(4.75, 'blip');
// S3 product card
sw.to(7.0, 640, SP); sh.to(7.0, 830, SP); sr.to(7.0, 60, SP); cue(7.0, 'whoosh');
lz.to(6.95, Math.log(1.2), SC); cx.to(6.95, 0, SC); cy.to(6.95, 10, SC);
cue(7.1, 'pop'); cue(8.0, 'tick'); cue(8.25, 'tick'); cue(8.5, 'tick');
const CHIPX = [-196, 0, 196], CHIPY = 262;
ax.to(7.5, -196, { w: 5.5, z: 1 }); ay.to(7.5, CHIPY + 6, { w: 5.5, z: 1 });
click(9.0); cue(9.0, 'chip', { k: 0 });
ax.to(9.1, 8, { w: 9, z: 1 }); ay.to(9.1, CHIPY + 6, { w: 9, z: 1 });
click(9.5); cue(9.5, 'chip', { k: 1 });
// toggles replace chips at 10.0
const TOGX = [-180, 190], TOGY = 262, SWOFF = [96, 63]; // switch centre offset from group centre (measured below)
const kL = [new Track(6), new Track(6)], kR = [new Track(48), new Track(48)];
ax.to(9.65, -97, { w: 8, z: 1 }); ay.to(9.65, TOGY + 4, { w: 8, z: 1 });
click(10.5); kR[0].to(10.5, 90, { w: 34, z: 0.9 }); kL[0].to(10.5, 48, { w: 16, z: 0.9 }); cue(10.5, 'toggle');
ax.to(10.62, 270, { w: 9, z: 1 }); ay.to(10.62, TOGY + 4, { w: 9, z: 1 });
click(11.0); kR[1].to(11.0, 90, { w: 34, z: 0.9 }); kL[1].to(11.0, 48, { w: 16, z: 0.9 }); cue(11.0, 'toggle');
sw.to(10.5, 930, SP); sw.to(11.0, 1200, SP); cue(10.52, 'swell'); cue(11.02, 'swell');
lz.to(10.9, Math.log(1.13), SC);
const rollX = new Track(0).to(10.5, 130, SP).to(11.0, 10, SP);
const friesX = new Track(-60).to(10.5, -190, SP).to(11.0, -350, SP);
const ajranX = new Track(80).to(11.0, 370, SP);
// hops on the beat during the build
const HOPS = { roll: [12.0, 13.5], fries: [12.5, 13.5], ajran: [13.0, 13.5] };
for (const k in HOPS) for (const h of HOPS[k]) cue(h, 'hop', { k });
// build: slow push-in
lz.to(12.0, Math.log(1.27), { w: 1.3, z: 1 }); cy.to(12.0, 40, { w: 1.3, z: 1 });
// title: delete on 32nds, type on 16ths
const T1 = 'DoneRoll Mix', T2 = 'Big MIX Meal';
const DEL0 = 13.5, DELD = 0.03125, TYP0 = 14.0, TYPD = 0.125;
for (let i = 0; i < T1.length; i++) cue(DEL0 + i * DELD, 'key', { soft: 1 });
for (let i = 0; i < T2.length; i++) cue(TYP0 + i * TYPD, 'key');
// button: hover, press & hold through the gap, release = DROP
ax.to(12.6, 24, { w: 5, z: 1 }); ay.to(12.6, 290, { w: 5, z: 1 });
holds.push([15.5, 16.0]); cue(15.5, 'press'); cue(16.0, 'release');
// S5 DROP: the card becomes one tile of the wall
sw.to(16.0, 280, { w: 16, z: 0.8 }); sh.to(16.0, 300, { w: 16, z: 0.8 }); sr.to(16.0, 36, SP);
lz.to(16.0, Math.log(1.0), { w: 9, z: 0.9 }); cx.to(16.0, 0, { w: 9, z: 1 }); cy.to(16.0, 0, { w: 9, z: 1 });
aOn.to(16.15, 0, ST);
cue(16.0, 'drop');
lz.to(19.0, Math.log(1.04), { w: 1.0, z: 1 });
// S6 gather into the slogan pill
sw.to(22.0, 1240, SP); sh.to(22.0, 230, SP); sr.to(22.0, 115, SP); scol.to(22.0, ORANGE, SPS); cue(22.0, 'gather');
lz.to(22.0, Math.log(1.3), SC);
cue(22.25, 'word'); cue(22.5, 'word'); cue(22.75, 'word');
const pulse = new Track(0).to(23.5, 1, { w: 30, z: 1 }).to(23.62, 0, { w: 18, z: 0.8 }); cue(23.5, 'thump');
// S7 call pill + odometer
sw.to(24.0, 1010, SP); sh.to(24.0, 172, SP); sr.to(24.0, 86, SP); scol.to(24.0, INK, SPS); cue(24.0, 'whoosh');
lz.to(24.0, Math.log(1.38), SC); cy.to(24.0, -40, SC);
const ODO0 = 24.15;
odo.forEach((o, i) => cue(ODO0 + 0.55 + i * 0.035, 'odo', { i }));
aOn.to(24.2, 1, ST);
ax.to(24.0, 620, { w: 40, z: 1 }); ay.to(24.0, 330, { w: 40, z: 1 });
ax.to(24.6, -404, { w: 5.5, z: 1 }); ay.to(24.6, 6, { w: 5.5, z: 1 });
click(25.5); cue(25.5, 'ring');
// S8 logo
const LOGOW = 780, LOGOD = 370 / 442 * LOGOW, LOGOX = -0.0475 * LOGOW;
sw.to(26.0, LOGOD, SP); sh.to(26.0, LOGOD, SP); sr.to(26.0, LOGOD / 2, SP); scol.to(25.95, YEL, SPS);
sx.to(26.0, LOGOX, SP);
cue(26.0, 'logo');
lz.to(25.95, Math.log(1.0), { w: 9, z: 0.85 }); cx.to(25.95, 0, SC); cy.to(25.95, 0, SC);
ax.to(25.9, 900, { w: 4, z: 1 }); ay.to(25.9, 620, { w: 4, z: 1 }); aOn.to(26.3, 0, ST);
lz.to(27.4, Math.log(0.92), { w: 2.5, z: 1 }); cy.to(27.4, 90, { w: 2.5, z: 1 });
cue(28.0, 'chime'); cue(28.5, 'tick');
lz.to(28.8, Math.log(0.95), { w: 0.6, z: 1 });

// ---------- seek(t) ----------
function hop(t, list) { let y = 0; for (const h of list) { const d = t - h; if (d > 0 && d < 0.6) y -= 26 * Math.exp(-d * 9) * Math.sin(Math.min(Math.PI, d * 14)); } return y; }
function pressS(t) {
  let s = 1;
  for (const c of clicks) s -= 0.16 * Math.exp(-(((t - c) / 0.05) ** 2));
  for (const [a, b] of holds) s -= 0.14 * (stepR(t - a, { w: 40, z: 1 }) - stepR(t - b, { w: 30, z: 0.7 }));
  return s;
}
function shapePress(t) { // the shape itself gives a little under the click
  let s = 1;
  for (const c of clicks) if (c < 7 || c > 25) s -= 0.05 * Math.exp(-(((t - c - 0.02) / 0.07) ** 2));
  s -= 0.045 * (stepR(t - 15.5, { w: 30, z: 1 }) - stepR(t - 16.0, { w: 25, z: 0.6 }));
  return s;
}

window.seek = function (t) {
  const z = Math.exp(lz.at(t)), CX = cx.at(t), CY = cy.at(t);
  world.style.transform = `translate(960px,540px) scale(${z}) translate(${-CX}px,${-CY}px)`;
  // background light pools
  const p1 = document.getElementById('p1'), p2 = document.getElementById('p2');
  const warm = 0.10 + 0.06 * stepR(t - 16, { w: 4, z: 1 }) - 0.06 * stepR(t - 26, { w: 3, z: 1 });
  p1.style.background = `radial-gradient(closest-side, rgba(255,63,0,${warm}), rgba(255,63,0,0))`;
  p2.style.background = `radial-gradient(closest-side, rgba(246,180,0,.16), rgba(246,180,0,0))`;
  p1.style.transform = `translate(${-250 + 120 * Math.sin(t * 0.25)}px,${-500 + 80 * Math.cos(t * 0.2)}px)`;
  p2.style.transform = `translate(${900 + 100 * Math.cos(t * 0.22)}px,${100 + 90 * Math.sin(t * 0.27)}px)`;

  // ---- shape ----
  const app = stepR(t, { w: 16, z: 0.8 });
  const W = sw.at(t), H = sh.at(t), R = sr.at(t), X = sx.at(t), Y = sy.at(t);
  let ss = app * shapePress(t) * (1 + 0.05 * pulse.at(t));
  // drop: shape gets a hit at the release
  S.style.width = W + 'px'; S.style.height = H + 'px'; S.style.borderRadius = Math.min(R, W / 2, H / 2) + 'px';
  S.style.background = scol.at(t);
  const isCard = t > 4.4 && t < 22.1;
  S.style.boxShadow = isCard ? `0 ${18}px ${50}px rgba(80,40,10,${0.13 * clamp((t - 4.5) * 3) * clamp((22.1 - t) * 4)})` : 'none';
  S.style.transform = `translate(${X - W / 2}px,${Y - H / 2}px) scale(${ss})`;
  S.style.transformOrigin = `${W / 2}px ${H / 2}px`;
  const C = (e, x, y, v, s = 1, rot = 0) => place(e, W / 2 + x, H / 2 + y, v.o, s, v.b, rot);

  // S0
  C(cHungry, 0, vis(t, 0.12, 1.55).dy, vis(t, 0.12, 1.55));
  // loader
  { const v = vis(t, 1.62, 2.42, 0.1); C(cRing, 0, 0, v, 1, (t - 1.6) * 600); }
  // spit
  { const v = vis(t, 2.5, 4.48, 0.1);
    C(cMeat, 0, 0, { o: v.o, b: v.b }); cMeat.style.backgroundPosition = `0 ${-(t * 70)}px`;
    C(cShine, -62, 0, { o: v.o * 0.9, b: v.b });
    const cutY = ay.at(t) - Y; const top = -H / 2 + 20;
    const hv = clamp((t - 3.5) / 0.05) * (1 - clamp((t - 4.5) / 0.08));
    const len = Math.max(0, Math.min(cutY, H / 2 - 20) - top);
    cShave.style.height = len + 'px'; C(cShave, 0, top + len / 2, { o: hv * v.o, b: 0 });
    const rv = vis(t, 2.55, 4.45, 0.1);
    rod.style.height = (H + 170) + 'px';
    place(rod, X, Y, rv.o * app, 1, rv.b);
    const lab = t < 3.0 ? 'Duke' : t < 3.25 ? 'Duke u' : 'Duke u pjekur…';
    sideLabel.textContent = lab;
    const lv = vis(t, 2.75, 4.42, 0.1);
    sideLabel.style.transformOrigin = '0 50%';
    sideLabel.style.transform = `translate(${X + 190}px,${Y - 40 + lv.dy}px) translate(0,-50%)`;
    sideLabel.style.opacity = lv.o; sideLabel.style.filter = lv.b > .05 ? `blur(${lv.b}px)` : 'none';
    sideLabel.style.visibility = lv.o < .003 ? 'hidden' : 'visible';
  }
  // tabs
  { const v = vis(t, 4.68, 6.95, 0.1);
    const iv = vis(t, 4.75, 6.95, 0.1);
    const L = indL.at(t), Rr = indR.at(t);
    cInd.style.width = Math.max(60, Rr - L) + 'px';
    C(cInd, (L + Rr) / 2, 0, { o: iv.o, b: iv.b }, 0.6 + 0.4 * iv.e);
    const mid = (L + Rr) / 2;
    TABS.forEach((n, i) => {
      const tx = (i - 1) * 305; const near = clamp(1 - Math.abs(mid - tx) / 200) * iv.o;
      cTabs[i].style.color = `rgb(${lerp(23, 255, near) | 0},${lerp(18, 252, near) | 0},${lerp(15, 242, near) | 0})`;
      const vi = vis(t, 4.68 + i * 0.06, 6.95, 0.1);
      C(cTabs[i], tx, vi.dy, vi);
    });
  }
  // product card
  { const vR = vis(t, 7.12, 16.0, 0.1), vF = vis(t, 10.55, 16.0, 0.1), vA = vis(t, 11.05, 16.0, 0.1);
    const bob = Math.sin(t * 2.4) * 4;
    const cardY = -150;
    C(cImg.roll, rollX.at(t), cardY + hop(t, HOPS.roll) + bob + vR.dy * 2, vR, 0.85 + 0.15 * vR.e);
    C(cImg.fries, friesX.at(t), cardY + 12 + hop(t, HOPS.fries) - bob * 0.7 + vF.dy * 2, vF, 0.8 + 0.2 * vF.e, -4 * (1 - vF.e));
    C(cImg.ajran, ajranX.at(t), cardY + 20 + hop(t, HOPS.ajran) + bob * 0.5 + vA.dy * 2, vA, 0.8 + 0.2 * vA.e, 4 * (1 - vA.e));
    // title with delete/type
    let txt = T1;
    if (t >= DEL0) txt = T1.slice(0, Math.max(0, T1.length - Math.floor((t - DEL0) / DELD + 1)));
    if (t >= TYP0) txt = T2.slice(0, Math.min(T2.length, Math.floor((t - TYP0) / TYPD) + 1));
    cTitle.textContent = txt;
    const vT = vis(t, 7.28, 16.0, 0.1);
    C(cTitle, 0, 98 + vT.dy, vT);
    const typing = t > DEL0 - 0.05 && t < 16.0;
    const cw = cTitle.offsetWidth;
    const blink = (t > TYP0 + T2.length * TYPD) ? (Math.floor((t - 15.4) * 4) % 2 ? 0.15 : 1) : 1;
    C(cCaret, cw / 2 + 10, 98, { o: typing ? blink * vT.o : 0, b: 0 });
    const v1 = vis(t, 7.45, 11.42, 0.1); C(cSub, 0, 164 + v1.dy, v1);
    const v2 = vis(t, 11.55, 16.0, 0.1); C(cSub2, 0, 164 + v2.dy, v2);
    // chips
    cChips.forEach((d, k) => {
      const v = vis(t, 8.0 + k * 0.25, 9.92, 0.1);
      const on = k < 2 ? stepR(t - (9.0 + k * 0.5), { w: 22, z: 0.85 }) : 0;
      const [n, col] = SAUCES[k]; const c0 = rgb('#EFE9D6'), c1 = rgb(col);
      d.style.background = `rgb(${lerp(c0[0], c1[0], clamp(on)) | 0},${lerp(c0[1], c1[1], clamp(on)) | 0},${lerp(c0[2], c1[2], clamp(on)) | 0})`;
      d.style.color = on > 0.5 ? CREAM : INK;
      d.querySelector('.ck').style.width = (34 * clamp(on, 0, 1.2)) + 'px';
      C(d, CHIPX[k] + (k === 0 ? -14 : k === 2 ? 14 : 0), CHIPY + v.dy, v, 1 + 0.06 * Math.exp(-(((t - 9.0 - k * 0.5) / 0.08) ** 2)) * (k < 2));
    });
    // toggles
    cTog.forEach((d, k) => {
      const v = vis(t, 10.0 + k * 0.12, 13.42, 0.1);
      const sw_ = d.querySelector('.sw'), kn = d.querySelector('.kn');
      const L = kL[k].at(t), Rr = kR[k].at(t);
      const on = clamp((L - 6) / 42);
      const c0 = rgb('#D9D1BC'), c1 = rgb(ORANGE);
      sw_.style.background = `rgb(${lerp(c0[0], c1[0], on) | 0},${lerp(c0[1], c1[1], on) | 0},${lerp(c0[2], c1[2], on) | 0})`;
      kn.style.left = L + 'px'; kn.style.width = Math.max(42, Rr - L) + 'px';
      C(d, TOGX[k], TOGY + v.dy, v);
    });
    const vB = vis(t, 13.5, 16.0, 0.08);
    C(cBtn, 0, 290 + vB.dy, vB, (0.9 + 0.1 * vB.e) * pressS(t) ** 0.6);
  }
  // tile state
  { const v = vis(t, 16.06, 21.95, 0.1), vn = vis(t, 16.12, 21.95, 0.1);
    C(cTileImg, 0, -22 + v.dy, v, 0.85 + 0.15 * v.e); C(cTileNm, 0, 100 + vn.dy, vn); }
  // tiles of the wall
  tiles.forEach(T => {
    const s = T.s.at(t);
    const g = stepR(t - 21.95, { w: 13, z: 1 });
    const x = lerp(T.x, 0, g), y = lerp(T.y, 0, g);
    const o = clamp((t - T.tt) / 0.04) * (1 - clamp((t - 22.0) / 0.22));
    T.d.style.background = T.col.at(t);
    const slam = 1 + 0.32 * (1 - clamp(s, 0, 1.2));
    place(T.d, x, y, o, Math.max(0, (t < T.tt ? 0 : slam * (1 - 0.6 * g))), 0);
  });
  // slogan words
  { let off = -540; const gaps = [0, 0, 0];
    const ws = cWords.map(d => d.offsetWidth); const total = ws.reduce((a, b) => a + b, 0) + 2 * 34;
    let x = -total / 2;
    cWords.forEach((d, i) => {
      const v = vis(t, 22.25 + i * 0.25, 23.9, 0.1);
      C(d, x + ws[i] / 2, v.dy * 1.4, v, 0.9 + 0.1 * v.e); x += ws[i] + 34;
    });
  }
  // call pill
  { const v = vis(t, 24.1, 25.95, 0.1);
    const ring = Math.exp(-(((t - 25.6) / 0.25) ** 2));
    C(cPhoneBg, -W / 2 + 24 + 62, 0, v, 0.8 + 0.2 * v.e + 0.08 * Math.exp(-(((t - 25.52) / 0.08) ** 2)));
    C(cPhone, -W / 2 + 24 + 62, 0, v, 1, 14 * Math.sin((t - 25.5) * 40) * ring * (t > 25.5));
    const vn = vis(t, ODO0, 25.95, 0.1);
    C(cNum, 70, vn.dy, vn);
    odo.forEach((o, i) => {
      const t0 = ODO0 + i * 0.035; const k = stepR(t - t0, { w: 9, z: 1 });
      const target = 20 + o.d; const val = target * k;
      o.st.style.transform = `translateY(${-val * 92}px)`;
      o.s.style.width = '46px';
    });
    const lv = vis(t, 24.3, 25.92, 0.1);
    place(callLabel, X, Y - 165 + lv.dy, lv.o, 1, lv.b);
  }
  // logo
  { const v = vis(t, 26.0, null);
    const s = stepR(t - 26.0, { w: 15, z: 0.72 });
    place(cLogo, X - LOGOX, Y, clamp((t - 26.0) / 0.05), lerp(1.14, 1, s), (1 - s) * 6, lerp(-7, 0, stepR(t - 26.0, { w: 11, z: 0.8 })) + 0.8 * Math.sin((t - 26) * 1.3) * clamp((t - 27) / 2));
    const tv = vis(t, 28.0, null); place(tagLine, 0, 430 + tv.dy, tv.o, 1, tv.b);
    const uv = vis(t, 28.5, null); place(urlLine, 0, 512 + uv.dy, uv.o, 1, uv.b);
  }

  // ---- cursor (screen space) ----
  const wx = ax.at(t), wy = ay.at(t);
  const scx = 960 + (wx - CX) * z, scy = 540 + (wy - CY) * z;
  const dt = 1 / 120;
  const vx = ((960 + (ax.at(t + dt) - CX) * z) - (960 + (ax.at(t - dt) - CX) * z)) / (2 * dt);
  const lean = clamp(-vx * 0.0045, -14, 14);
  const ps = pressS(t), on = clamp(aOn.at(t));
  cur.style.transform = `translate(${scx - 4}px,${scy - 3}px) rotate(${lean}deg) scale(${ps})`;
  cur.style.transformOrigin = '4px 3px';
  cur.style.opacity = on;
  const pdx = clamp(-vx * 0.012, -40, 40);
  pill.style.transform = `translate(${scx + 30 + pdx}px,${scy + 44}px) scale(${0.7 + 0.3 * on})`;
  pill.style.opacity = on;
  let rp = 0, rs = 0;
  for (const c of clicks) { const d = t - c; if (d >= 0 && d < 0.4) { rp = 1 - d / 0.4; rs = 0.3 + 1.2 * stepR(d, { w: 14, z: 1 }); } }
  for (const [a] of holds) { const d = t - a; if (d >= 0 && d < 0.4) { rp = 1 - d / 0.4; rs = 0.3 + 1.2 * stepR(d, { w: 14, z: 1 }); } }
  ripple.style.transform = `translate(${scx - 50}px,${scy - 50}px) scale(${rs})`;
  ripple.style.opacity = rp * 0.85 * on;
};

window.M = { dur: DUR, cues: cues.sort((a, b) => a.t - b.t) };
document.fonts.ready.then(() => {
  Promise.all([...document.images].map(i => i.complete ? 1 : new Promise(r => { i.onload = i.onerror = r; }))).then(() => {
    window.seek(0); window.READY = true;
  });
});
