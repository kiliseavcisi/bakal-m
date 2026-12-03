// Anka DRS — "From one shelf to a whole store". Cinematic 3D film. Every frame = seek(t), pure.
import * as THREE from 'three';

const DUR = 32.0;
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
function vis(t, tin, tout, dOut = 0.15) {
  const e = stepR(t - tin, { w: 20, z: 1 }), x = tout == null ? 0 : clamp((t - tout) / dOut), xo = x * x;
  return { o: e * (1 - xo), b: (1 - e) * 12 + xo * 12, dy: (1 - e) * 22 - xo * 12, e };
}
const cues = []; const cue = (t, type, extra = {}) => cues.push({ t, type, ...extra });
// deterministic random
let seed = 12345; const rnd = () => (seed = (seed * 16807) % 2147483647) / 2147483647;

// ---------- renderer / scene ----------
const canvas = document.getElementById('cv');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, preserveDrawingBuffer: true });
renderer.setPixelRatio(1); renderer.setSize(1920, 1080, false);
renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.0;
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFShadowMap;
const scene = new THREE.Scene();
const BG = new THREE.Color(0x0B0D10);
scene.background = BG; scene.fog = new THREE.FogExp2(0x0B0D10, 0.045);
const camera = new THREE.PerspectiveCamera(38, 1920 / 1080, 0.05, 200);

// floor
const floor = new THREE.Mesh(new THREE.PlaneGeometry(200, 200), new THREE.MeshStandardMaterial({ color: 0x2A2E35, roughness: 0.42, metalness: 0.15 }));
floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true; scene.add(floor);
// lights
const hemi = new THREE.HemisphereLight(0xC8D2E0, 0x1A1D22, 0.0); scene.add(hemi);
const spot = new THREE.SpotLight(0xFFF1DC, 0, 14, Math.PI / 7, 0.55, 1.2);
spot.position.set(0.6, 6.5, 2.2); spot.target.position.set(0, 0.8, 0); spot.castShadow = true;
spot.shadow.mapSize.set(2048, 2048); spot.shadow.bias = -0.0004; spot.shadow.normalBias = 0.02; scene.add(spot, spot.target);
const sun = new THREE.DirectionalLight(0xFFF4E6, 0.0);
sun.position.set(6, 12, 8); sun.target.position.set(0, 0, -6); sun.castShadow = true;
Object.assign(sun.shadow.camera, { left: -16, right: 16, top: 16, bottom: -16, near: 1, far: 40 });
sun.shadow.mapSize.set(2048, 2048); sun.shadow.bias = -0.0005; sun.shadow.normalBias = 0.03; scene.add(sun, sun.target);
const rim = new THREE.DirectionalLight(0x9FD45A, 0.0); rim.position.set(-6, 3, -4); scene.add(rim); // brand-green rim

// ---------- store layout ----------
const COLS = 8, ROWS = 6, GL = 2.5, GD = 0.9, GH = 1.8, PITCHX = 2.56, PITCHZ = 2.7;
const gondolas = [];
for (let r = 0; r < ROWS; r++) for (let c = 0; c < COLS; c++) {
  const x = (c - 3) * PITCHX, z = -r * PITCHZ;
  const hero = c === 3 && r === 0;
  const d = Math.hypot(c - 3, r * 1.1);
  gondolas.push({ x, z, hero, d, r, c });
}
// assembly time for the non-hero gondolas: ripple outward, accelerating (12.0 -> 15.4)
const maxD = Math.max(...gondolas.map(g => g.d));
for (const g of gondolas) if (!g.hero) g.t0 = 12.0 + 3.4 * Math.pow(g.d / maxD, 0.75);

// parts per gondola (local coords, y up, gondola centred at x,z)
const SHELF_Y = [0.42, 0.78, 1.14, 1.50];
function partsFor(g) {
  const P = { plinth: [], upright: [], panel: [], shelf: [], strip: [] };
  const T = (k, n) => g.hero ? k : g.t0 + 0.42 * (n);   // hero: explicit beat time; others: compressed
  // hero beat schedule
  P.plinth.push({ p: [0, 0.06, 0], s: [GL, 0.12, GD], t: g.hero ? 1.5 : T(0, 0) });
  [-GL / 2, 0, GL / 2].forEach((x, i) => P.upright.push({ p: [x, GH / 2, 0], s: [0.07, GH, 0.09], t: g.hero ? 2.0 + i * 0.25 : T(0, 0.15 + i * 0.05) }));
  [-GL / 4, GL / 4].forEach((x, i) => P.panel.push({ p: [x, 0.98, 0], s: [GL / 2 - 0.07, 1.62, 0.025], t: g.hero ? 3.0 + i * 0.25 : T(0, 0.35 + i * 0.05) }));
  let k = 0;
  for (let lv = 0; lv < 4; lv++) for (const side of [1, -1]) for (const bx of [-GL / 4, GL / 4]) {
    const t = g.hero ? 3.5 + k * 0.0625 : T(0, 0.5 + k * 0.012);
    P.shelf.push({ p: [bx, SHELF_Y[lv], side * 0.24], s: [GL / 2 - 0.09, 0.03, 0.42], t, side });
    P.strip.push({ p: [bx, SHELF_Y[lv] - 0.025, side * 0.455], s: [GL / 2 - 0.09, 0.034, 0.012], t: t + 0.03, side });
    k++;
  }
  return P;
}
const TYPES = {
  plinth: new THREE.MeshStandardMaterial({ color: 0x3B414D, roughness: 0.5, metalness: 0.55 }),
  upright: new THREE.MeshStandardMaterial({ color: 0x4A5160, roughness: 0.38, metalness: 0.7 }),
  panel: new THREE.MeshStandardMaterial({ color: 0x4A5160, roughness: 0.55, metalness: 0.5 }),
  shelf: new THREE.MeshStandardMaterial({ color: 0xC9CED6, roughness: 0.35, metalness: 0.6 }),
  strip: new THREE.MeshStandardMaterial({ color: 0x60AA03, roughness: 0.5, metalness: 0.1 }),
};
const allParts = { plinth: [], upright: [], panel: [], shelf: [], strip: [] };
for (const g of gondolas) { const P = partsFor(g); for (const k in P) for (const q of P[k]) allParts[k].push({ ...q, g }); }
const box = new THREE.BoxGeometry(1, 1, 1);
const IM = {};
for (const k in allParts) {
  const m = new THREE.InstancedMesh(box, TYPES[k], allParts[k].length);
  m.castShadow = k !== 'strip'; m.receiveShadow = true; m.frustumCulled = false; scene.add(m); IM[k] = m;
}
// hero cues
cue(1.5, 'clank', { k: 0 }); [2.0, 2.25, 2.5].forEach((t, i) => cue(t, 'clank', { k: i + 1 }));
[3.0, 3.25].forEach((t, i) => cue(t, 'panel3d', { k: i }));
for (let k = 0; k < 16; k += 1) cue(3.5 + k * 0.0625, 'shelf3d', { k });

// products
const PCOL = [0x60AA03, 0xF2B705, 0xE4572E, 0x2E86AB, 0xF4F1E8, 0x8CC63F, 0xD94F70, 0xF28C28, 0x6C5CE7, 0x00A6A6];
const prods = [];
for (const g of gondolas) {
  let k = 0;
  for (let lv = 0; lv < 4; lv++) for (const side of [1, -1]) for (const bx of [-GL / 4, GL / 4]) {
    let x = bx - (GL / 2 - 0.14) / 2;
    const end = bx + (GL / 2 - 0.14) / 2;
    const gap = lv < 3 ? SHELF_Y[lv + 1] - SHELF_Y[lv] - 0.06 : 0.28;
    const fam = Math.floor(rnd() * PCOL.length);
    while (x < end - 0.08) {
      const w = 0.09 + rnd() * 0.07, h = Math.min(gap, 0.14 + rnd() * 0.16), dpt = 0.26 + rnd() * 0.1;
      if (x + w > end) break;
      const col = rnd() < 0.7 ? PCOL[fam] : PCOL[Math.floor(rnd() * PCOL.length)];
      // fill time: hero fills shelf by shelf on 8ths (8.0 -> 11.5); others right after they are built
      const tFill = g.hero ? 8.0 + lv * 0.875 + (side > 0 ? 0 : 0.4375) + (bx > 0 ? 0.22 : 0) + (x - bx) * 0.15
        : g.t0 + 0.75 + lv * 0.05 + rnd() * 0.15;
      prods.push({ g, p: [x + w / 2, SHELF_Y[lv] + 0.015 + h / 2, side * 0.24], s: [w * 0.92, h, dpt], col, t: tFill });
      x += w + 0.012; k++;
    }
  }
}
const prodMat = new THREE.MeshStandardMaterial({ roughness: 0.6, metalness: 0.0 });
const PM = new THREE.InstancedMesh(box, prodMat, prods.length); PM.castShadow = true; PM.receiveShadow = true; PM.frustumCulled = false;
prods.forEach((q, i) => PM.setColorAt(i, new THREE.Color(q.col))); scene.add(PM);
for (let lv = 0; lv < 4; lv++) for (let h = 0; h < 2; h++) cue(8.0 + lv * 0.875 + h * 0.4375, 'fill', { k: lv * 2 + h });

// ceiling light panels (rows over the aisles), slam on at the drop
const LROWS = ROWS + 1, LCOLS = COLS * 2;
const lightMat = new THREE.MeshBasicMaterial({ color: 0xffffff, toneMapped: false, fog: false, transparent: true });
const LM = new THREE.InstancedMesh(new THREE.BoxGeometry(1.1, 0.04, 0.22), lightMat, LROWS * LCOLS); LM.frustumCulled = false;
const LT = []; for (let r = 0; r < LROWS; r++) LT.push(16.0 + r * 0.25);
{ const m = new THREE.Matrix4(); let i = 0;
  for (let r = 0; r < LROWS; r++) for (let c = 0; c < LCOLS; c++) { m.makeTranslation((c - LCOLS / 2 + 0.5) * 1.28, 4.0, 1.35 - r * PITCHZ); LM.setMatrixAt(i++, m); } }
scene.add(LM);
LT.forEach((t, r) => cue(t, 'lighton', { r }));

// ---------- camera choreography (springs on position + target) ----------
const S = { w: 2.2, z: 1 }, SF = { w: 3.2, z: 1 };
const cpx = new Track(-2.6), cpy = new Track(0.55), cpz = new Track(2.6);
const ctx = new Track(0), cty = new Track(0.55), ctz = new Track(0);
const fov = new Track(34);
// 0-8: low orbit around the hero as it assembles
cpx.to(0.0, -1.6, { w: 0.6, z: 1 }); cpz.to(0.0, 3.2, { w: 0.6, z: 1 }); cpy.to(0.0, 1.0, { w: 0.7, z: 1 }); cty.to(0.0, 0.85, { w: 0.8, z: 1 });
cpx.to(3.0, 1.2, { w: 0.9, z: 1 }); cpz.to(3.0, 3.4, { w: 0.9, z: 1 }); cpy.to(3.0, 1.3, { w: 0.9, z: 1 });
cpx.to(6.0, 2.4, { w: 1.0, z: 1 }); cpz.to(6.0, 2.6, { w: 1.0, z: 1 });
// 8-12: closer, product fill, slide along the face
cpx.to(8.0, 0.9, { w: 1.4, z: 1 }); cpz.to(8.0, 2.3, { w: 1.4, z: 1 }); cpy.to(8.0, 1.15, { w: 1.4, z: 1 }); ctx.to(8.0, 0.1, S); cty.to(8.0, 0.95, S);
cpx.to(10.0, -1.0, { w: 0.9, z: 1 });
// 12-16: pull back and up, the store assembles around
cpx.to(12.0, 7.5, { w: 0.9, z: 1 }); cpy.to(12.0, 6.5, { w: 0.9, z: 1 }); cpz.to(12.0, 9.5, { w: 0.9, z: 1 });
ctx.to(12.0, 0, { w: 1.1, z: 1 }); cty.to(12.0, 0.4, { w: 1.1, z: 1 }); ctz.to(12.0, -6.0, { w: 1.1, z: 1 }); fov.to(12.0, 42, { w: 1.2, z: 1 });
// 16: DROP — swoop down into the aisle and fly along it
cpx.to(15.9, -9.5, SF); cpy.to(15.9, 1.55, SF); cpz.to(15.9, -1.35, SF);
ctx.to(15.9, -3.5, SF); cty.to(15.9, 1.2, SF); ctz.to(15.9, -1.35, SF); fov.to(15.9, 50, SF);
cpx.to(16.9, 9.0, { w: 0.55, z: 1 }); ctx.to(16.9, 14.0, { w: 0.6, z: 1 });
// 21.5-26: crane up to a top-down floor plan
cpx.to(21.5, 0.3, { w: 1.3, z: 1 }); cpy.to(21.5, 21.0, { w: 1.3, z: 1 }); cpz.to(21.5, -3.2, { w: 1.3, z: 1 });
ctx.to(21.5, 0, { w: 1.5, z: 1 }); cty.to(21.5, 0, { w: 1.5, z: 1 }); ctz.to(21.5, -6.75, { w: 1.5, z: 1 }); fov.to(21.5, 46, { w: 1.5, z: 1 });
cue(15.95, 'whoosh'); cue(21.5, 'whoosh'); cue(16.0, 'drop');

// ---------- HUD (2D type over the film) ----------
const hud = document.getElementById('hud');
const H = (html, css) => { const d = document.createElement('div'); d.className = 'c'; d.innerHTML = html; d.style.cssText += css; hud.appendChild(d); return d; };
const F = (px, w = 800, col = '#fff') => `font-family:Inter,sans-serif;font-weight:${w};font-size:${px}px;color:${col};letter-spacing:${-0.02 * px}px;`;
const LINES = [
  ['It starts with <span style="color:#7BC41C">one shelf.</span>', 1.0, 3.85],
  ['Modular. 25 mm pitch.', 4.4, 7.85],
  ['Built for what you sell.', 8.4, 11.85],
  ['Then an aisle.', 12.3, 13.85],
  ['Then a <span style="color:#7BC41C">whole store.</span>', 14.0, 15.85],
];

const hLines = LINES.map(([h]) => H(h, F(86) + 'text-shadow:0 4px 30px rgba(0,0,0,.45)'));
const hBar = H('', 'width:8px;height:96px;border-radius:4px;background:#60AA03');
// odometer
function odometer(str, px, col) {
  const box = H('', `${F(px, 800, col)}height:${px * 1.15}px;line-height:${px * 1.15}px;font-variant-numeric:tabular-nums;text-shadow:0 6px 40px rgba(0,0,0,.5)`);
  const slots = [];
  for (const ch of str) {
    if (/\d/.test(ch)) {
      const s = document.createElement('span'); s.className = 'slot'; s.style.height = px * 1.15 + 'px'; s.style.width = (px * 0.62) + 'px';
      const st = document.createElement('span'); st.className = 'strip';
      for (let k = 0; k < 30; k++) { const q = document.createElement('span'); q.textContent = k % 10; q.style.height = px * 1.15 + 'px'; st.appendChild(q); }
      s.appendChild(st); box.appendChild(s); slots.push({ st, d: +ch });
    } else { const s = document.createElement('span'); s.textContent = ch; s.style.display = 'inline-block'; box.appendChild(s); }
  }
  return { box, slots, h: px * 1.15 };
}
const odoV = (t, t0, target) => { const u = clamp((t - t0) / 0.6); return target * (1 - (1 - u) ** 3); };
const ODO0 = 16.6;
const hOdo = odometer('30,000+', 200, '#fff');
const hOdoL = H('stores equipped by Anka', F(48, 700, 'rgba(255,255,255,.85)'));
hOdo.slots.forEach((s, k) => cue(ODO0 + 0.5 + k * 0.06, 'odo', { i: k }));
const hFact = [['55+', 'countries', 22.3], ['52', 'years', 22.8], ['ISO 9001', 'certified', 23.3]].map(([a, b, t0]) => ({ d: H(`<span style="${F(110)}">${a}</span><br><span style="${F(40, 600, 'rgba(255,255,255,.8)')}">${b}</span>`, 'text-align:center;line-height:1.05;text-shadow:0 6px 40px rgba(0,0,0,.6)'), t0 }));
hFact.forEach(f => cue(f.t0, 'stat'));
const scrimB = H('', 'z-index:0;width:1920px;height:420px;background:linear-gradient(to top,rgba(8,10,12,.82),rgba(8,10,12,0))');
const scrimC = H('', 'z-index:0;width:1920px;height:1080px;background:radial-gradient(ellipse 52% 42% at 50% 50%,rgba(8,10,12,.72),rgba(8,10,12,0))');
const veil = H('', 'width:1920px;height:1080px;background:#0B0D10');
const hLogoCard = H('<img src="img/logo-color.svg" style="width:560px;display:block">', 'background:#fff;padding:56px 80px;border-radius:44px');
const hTitle = ['Market', 'Shelving', 'Systems'].map((w, i) => H(w, F(68, 800, i === 1 ? '#7BC41C' : '#fff')));
const hUrl = H('ankadrs.com  ·  +90 850 302 83 02', F(34, 600, 'rgba(255,255,255,.7)'));
cue(26.0, 'logo'); [27.0, 27.5, 28.0].forEach((t, i) => cue(t, 'word', { i })); cue(28.5, 'chime');
LINES.forEach(([, t0], i) => cue(t0, 'line', { i }));
function place(e, x, y, o = 1, s = 1, b = 0) {
  e.style.transform = `translate(${x}px,${y}px) translate(-50%,-50%) scale(${s})`;
  e.style.opacity = o; e.style.filter = b > 0.05 ? `blur(${b}px)` : 'none'; e.style.visibility = o < 0.003 ? 'hidden' : 'visible';
}

// ---------- seek ----------
const M4 = new THREE.Matrix4(), Q = new THREE.Quaternion(), V = new THREE.Vector3(), SC = new THREE.Vector3(), C3 = new THREE.Color();
const Z = new THREE.Matrix4().makeScale(0, 0, 0);
function partMatrix(q, t, drop = 0.55) {
  if (t < q.t) return Z;
  const s = stepR(t - q.t, { w: 17, z: 0.72 });
  const g = q.g;
  V.set(g.x + q.p[0], q.p[1] + (1 - s) * drop, g.z + q.p[2]);
  SC.set(q.s[0] * lerp(0.6, 1, clamp(s, 0, 1.2)), q.s[1], q.s[2] * lerp(0.6, 1, clamp(s, 0, 1.2)));
  return M4.compose(V, Q, SC);
}
window.seek = function (t) {
  // parts
  for (const k in allParts) { const arr = allParts[k], m = IM[k]; for (let i = 0; i < arr.length; i++) m.setMatrixAt(i, partMatrix(arr[i], t, k === 'plinth' ? 0.25 : 0.55)); m.instanceMatrix.needsUpdate = true; }
  for (let i = 0; i < prods.length; i++) {
    const q = prods[i];
    if (t < q.t) { PM.setMatrixAt(i, Z); continue; }
    const s = stepR(t - q.t, { w: 22, z: 0.7 });
    V.set(q.g.x + q.p[0], q.p[1] - q.s[1] / 2 + q.s[1] / 2 * clamp(s, 0, 1.3), q.g.z + q.p[2] + (1 - s) * Math.sign(q.p[2]) * 0.25);
    SC.set(q.s[0] * clamp(s, 0, 1.3), q.s[1] * clamp(s, 0, 1.3), q.s[2]);
    PM.setMatrixAt(i, M4.compose(V, Q, SC));
  }
  PM.instanceMatrix.needsUpdate = true;
  // lights
  let lit = 0; LT.forEach(tt => { lit += stepR(t - tt, { w: 30, z: 1 }); }); lit /= LT.length;
  const flick = r => { const tt = LT[r]; const d = t - tt; if (d < 0) return 0; return clamp(d / 0.03) * (d < 0.12 ? 0.55 + 0.45 * (Math.floor(d * 60) % 2) : 1); };
  { let i = 0; for (let r = 0; r < LROWS; r++) { const b = flick(r) * (t < 25.5 ? 1 : 1 - sm((t - 25.5) / 1.5)); for (let c = 0; c < LCOLS; c++) LM.setColorAt(i++, C3.setRGB(2.2 * b + 0.02, 2.2 * b + 0.02, 2.0 * b + 0.02)); } LM.instanceColor.needsUpdate = true; }
  const end = sm((t - 25.6) / 1.4);
  spot.intensity = 220 * sm((t - 0.3) / 1.2) * (1 - 0.55 * sm((t - 12) / 3)) * (1 - 0.5 * sm((t - 16) / 1)) * (1 - end);
  hemi.intensity = (0.08 + 0.3 * sm((t - 1.2) / 1.5) + 0.25 * sm((t - 8) / 3) - 0.25 * sm((t - 14.5) / 1.4) + 1.25 * lit) * (1 - 0.85 * end);
  sun.intensity = (0.25 * sm((t - 12) / 2) + 2.4 * lit) * (1 - 0.9 * end);
  rim.intensity = 0.45 * sm((t - 1) / 2) * (1 - 0.6 * lit);
  renderer.toneMappingExposure = 1.0 + 0.15 * lit; lightMat.opacity = 1 - sm((t - 21.4) / 0.9);
  // camera
  const sh = 0.02 * Math.exp(-(((t - 16.0) / 0.12) ** 2));
  camera.position.set(cpx.at(t), cpy.at(t) + sh * Math.sin(t * 90), cpz.at(t));
  camera.fov = fov.at(t); camera.updateProjectionMatrix();
  camera.lookAt(ctx.at(t), cty.at(t), ctz.at(t));
  if (t > 16 && t < 21.8) camera.rotateZ(0.03 * Math.sin((t - 16) * 0.9) * (1 - sm((t - 20.5) / 1.3)));
  renderer.render(scene, camera);

  // HUD
  LINES.forEach(([, t0, t1], i) => { const v = vis(t, t0, t1); place(hLines[i], 150 + hLines[i].offsetWidth / 2, 900 + v.dy, v.o, 1, v.b); });
  { let o = 0; LINES.forEach(([, t0, t1]) => { o = Math.max(o, vis(t, t0, t1).o); }); place(hBar, 118, 900, o, 1, 0); }
  { const v = vis(t, ODO0, 21.4); place(hOdo.box, 960, 470 + v.dy, v.o, 1, v.b);
    hOdo.slots.forEach((sl, k) => { sl.st.style.transform = `translateY(${-odoV(t, ODO0 + 0.05 + k * 0.06, 10 + sl.d) * hOdo.h}px)`; });
    const lv = vis(t, ODO0 + 0.3, 21.4); place(hOdoL, 960, 610 + lv.dy, lv.o, 1, lv.b); }
  hFact.forEach((f, i) => { const v = vis(t, f.t0, 25.5); place(f.d, 960 + (i - 1) * 470, 540 + v.dy, v.o, 0.9 + 0.1 * v.e, v.b); });
  { let o = 0; LINES.forEach(([, t0, t1]) => { o = Math.max(o, vis(t, t0, t1).o); }); place(scrimB, 960, 870, o, 1, 0);
    place(scrimC, 960, 540, Math.max(vis(t, ODO0, 21.4).o, vis(t, 22.2, 25.5).o), 1, 0); }
  place(veil, 960, 540, 0.9 * end, 1, 0);
  { const s = stepR(t - 26.0, { w: 14, z: 0.74 }); place(hLogoCard, 960, 440, clamp((t - 26.0) / 0.06), lerp(1.12, 1, s), (1 - clamp(s)) * 8);
    const ws = hTitle.map(d => d.offsetWidth); let x = 960 - (ws.reduce((a, b) => a + b, 0) + 2 * 26) / 2;
    hTitle.forEach((d, i) => { const v = vis(t, 27.0 + i * 0.5, null); place(d, x + ws[i] / 2, 690 + v.dy, v.o, 1, v.b); x += ws[i] + 26; });
    const uv = vis(t, 28.5, null); place(hUrl, 960, 780 + uv.dy, uv.o, 1, uv.b); }
};
window.M = { dur: DUR, cues: cues.sort((a, b) => a.t - b.t) };
document.fonts.ready.then(() => {
  Promise.all([...document.images].map(i => i.complete ? 1 : new Promise(r => { i.onload = i.onerror = r; }))).then(() => { window.seek(0); window.READY = true; });
});
