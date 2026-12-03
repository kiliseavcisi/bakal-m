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
