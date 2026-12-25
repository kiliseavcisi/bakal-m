/* Yönetmen yardımcıları. film.html içine aynen gömülür. */
const sinirla = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
const karistir = (a, b, p) => a + (b - a) * p;
/** t, a ile b arasında 0'dan 1'e gider */
const ara = (t, a, b) => sinirla((t - a) / (b - a));
/** yavaş başla, yavaş dur */
const yumusak = (p) => { p = sinirla(p); return p * p * p * (p * (6 * p - 15) + 10); };
/** hızlı çık, yavaş dur */
const yavasDur = (p) => 1 - Math.pow(1 - sinirla(p), 4);
/** yavaş başla, hızlan (düşme) */
const hizlan = (p) => { p = sinirla(p); return p * p; };
/** 0 → -geri → 1 : önce ters yöne çekilir, sonra fırlar. pay: çekilmenin süredeki oranı */
const gerilFirla = (p, geri = 0.12, pay = 0.35) => {
  p = sinirla(p);
  return p < pay ? -geri * yumusak(p / pay) : karistir(-geri, 1, yavasDur((p - pay) / (1 - pay)));
};
/** durduktan sonra sönerek sallanma; dt = duruştan beri geçen saniye */
const salinim = (dt, genlik = 1, hiz = 2.2, sonum = 3) =>
  dt <= 0 ? 0 : genlik * Math.exp(-sonum * dt) * Math.sin(dt * hiz * Math.PI * 2);
/** bağlı parça: konum(t) fonksiyonunu i. halka için gecikmeyle izler */
const takip = (konum, t, i, gecikme = 0.05) => konum(t - i * gecikme);
/** kamera ya da başka değer için anahtarlar: [[sn, değer], ...], aralar yumuşak */
const anahtar = (t, k) => {
  if (t <= k[0][0]) return k[0][1];
  for (let i = 1; i < k.length; i++)
    if (t < k[i][0]) return karistir(k[i - 1][1], k[i][1], yumusak(ara(t, k[i - 1][0], k[i][0])));
  return k[k.length - 1][1];
};
/** tohumlu rastgele: const r = rastgele(7); r() */
const rastgele = (tohum) => () => {
  tohum = (tohum + 0x6d2b79f5) | 0;
  let x = Math.imul(tohum ^ (tohum >>> 15), 1 | tohum);
  x = (x + Math.imul(x ^ (x >>> 7), 61 | x)) ^ x;
  return ((x ^ (x >>> 14)) >>> 0) / 4294967296;
};

const Yonetmen = (() => {
  const HZ = 44100, TAU = Math.PI * 2;
  const uretici = {
    tok: (o) => { const s = o.sure ?? 0.9, f = o.ton ?? 55; let a = 0;
      return [s, (t, g) => { a += TAU * f * (1 + 1.6 * Math.exp(-t * 28)) / HZ;
        return Math.sin(a) * Math.exp(-t * 5.5) + g(500) * 0.5 * Math.exp(-t * 38); }]; },
    vurus: (o) => { const s = o.sure ?? 0.25, f = o.ton ?? 190;
      return [s, (t, g) => Math.sin(TAU * f * t) * Math.exp(-t * 30) * 0.8 + g(2600) * 0.8 * Math.exp(-t * 60)]; },
    esinti: (o) => { const s = o.sure ?? 0.6, f = o.ton ?? 900;
      return [s, (t, g) => { const z = Math.sin(Math.PI * t / s) ** 2; return g(f * (0.35 + z)) * z * 1.5; }]; },
    parilti: (o) => { const s = o.sure ?? 1.8, f = o.ton ?? 880;
      return [s, (t) => [1, 1.5, 2, 2.52, 3].reduce((y, k, i) => { const d = t - i * 0.055;
        return d < 0 ? y : y + Math.sin(TAU * f * k * d) * Math.exp(-d * (3 + i)) * 0.26 * Math.min(1, d * 200); }, 0)]; },
    cinlama: (o) => { const s = o.sure ?? 1.6, f = o.ton ?? 620;
      return [s, (t) => [1, 2.76, 5.4, 8.93].reduce((y, k, i) => y + Math.sin(TAU * f * k * t) * Math.exp(-t * (2.5 + i * 3)) * 0.4 / (i + 1), 0)]; },
    yukselis: (o) => { const s = o.sure ?? 1.5, f = o.ton ?? 110; let a = 0;
      return [s, (t, g) => { const p = t / s; a += TAU * f * (1 + p * p * 2) / HZ;
        return (Math.sin(a) * 0.35 + g(300 + 3500 * p * p) * 0.55) * p * p; }]; },
    yagmur: (o) => { const s = o.sure ?? 4, f = o.ton ?? 3200;
      return [s, (t, g) => g(f) * 0.5 * Math.min(1, t / 0.4, (s - t) / 0.4)]; },
    ruzgar: (o) => { const s = o.sure ?? 4, f = o.ton ?? 420;
      return [s, (t, g) => g(f * (1 + 0.45 * Math.sin(t * 1.3) + 0.2 * Math.sin(t * 3.1))) * (0.75 + 0.25 * Math.sin(t * 0.9)) * Math.min(1, t / 0.5, (s - t) / 0.5)]; },
    dalga: (o) => { const s = o.sure ?? 2.4, f = o.ton ?? 700;
      return [s, (t, g) => { const z = t < s * 0.3 ? (t / (s * 0.3)) ** 2 : Math.exp(-(t - s * 0.3) * 2.2 / s * 2); return g(f * (0.4 + z)) * z * 1.3; }]; },
    damla: (o) => { const s = o.sure ?? 0.3, f = o.ton ?? 520; let a = 0;
      return [s, (t) => { a += TAU * f * (1 + 1.4 * t / s) / HZ; return Math.sin(a) * Math.exp(-t * 16) * Math.min(1, t * 400); }]; },
  };
  /** bütün sesi tek diziye işler */
  const sesiIsle = (f) => {
    const n = Math.ceil(f.sure * HZ), y = new Float32Array(n);
    const gurultu = (r) => { let z1 = 0, z2 = 0; return (kesim) => { const k = 1 - Math.exp(-TAU * kesim / HZ);
      z1 += k * ((r() * 2 - 1) - z1); z2 += k * (z1 - z2); return z2 * Math.min(9, Math.sqrt(HZ / kesim) * 0.55); }; };
    if (f.ortam) { const g = gurultu(rastgele(3)), ton = f.ortam.ton ?? 70, guc = f.ortam.guc ?? 0.05;
      for (let i = 0; i < n; i++) { const t = i / HZ;
        y[i] += guc * (Math.sin(TAU * ton * t) * 0.6 + Math.sin(TAU * ton * 1.5 * t) * 0.25 + g(260) * 0.9) * (0.8 + 0.2 * Math.sin(t * 0.9)); } }
    // sessizlik: o ana kadar çalan her şeyin kuyruğu da susar
    const kis = (t, bas) => { let k = 1; for (const [a, b] of f.sessizlik ?? [])
      if (bas < b - 0.005) k = Math.min(k, t < a ? 1 : t < b ? 1 - sinirla((t - a) / 0.06) : bas < 0 ? sinirla((t - b) / 0.5) : 0); return k; };
    for (let i = 0; i < n; i++) y[i] *= kis(i / HZ, -1);
    (f.sesler ?? []).forEach((o, sira) => {
      if (!uretici[o.ses]) throw new Error(`Bilinmeyen ses: ${o.ses}. Var olanlar: ${Object.keys(uretici).join(', ')}`);
      const [s, cal] = uretici[o.ses](o), g = gurultu(rastgele(100 + sira)), bas = Math.round(o.t * HZ);
      for (let i = 0; i < s * HZ; i++) { const t = i / HZ, son = Math.min(1, (s - t) / 0.02), v = cal(t, g) * (o.guc ?? 0.6) * son;
        if (bas + i >= 0 && bas + i < n) y[bas + i] += v * kis(o.t + t, o.t); }
    });
    let tepe = 0; for (const v of y) tepe = Math.max(tepe, Math.abs(v));
    const k = tepe > 0.89 ? 0.89 / tepe : 1;
    for (let i = 0; i < n; i++) y[i] *= k * Math.min(1, (n - i) / (0.25 * HZ));
    return y;
  };
  const wav = (y) => {
    const b = new DataView(new ArrayBuffer(44 + y.length * 2)), yaz = (o, s) => [...s].forEach((c, i) => b.setUint8(o + i, c.charCodeAt(0)));
    yaz(0, 'RIFF'); b.setUint32(4, 36 + y.length * 2, true); yaz(8, 'WAVEfmt '); b.setUint32(16, 16, true); b.setUint16(20, 1, true); b.setUint16(22, 1, true);
    b.setUint32(24, HZ, true); b.setUint32(28, HZ * 2, true); b.setUint16(32, 2, true); b.setUint16(34, 16, true); yaz(36, 'data'); b.setUint32(40, y.length * 2, true);
    y.forEach((v, i) => b.setInt16(44 + i * 2, sinirla(v, -1, 1) * 32767, true));
    const u = new Uint8Array(b.buffer); let s = ''; for (let i = 0; i < u.length; i += 8192) s += String.fromCharCode(...u.subarray(i, i + 8192));
    return btoa(s);
  };
  const baslat = (f) => {
    window.DURATION = f.sure;
    window.seek = (t) => f.ciz(sinirla(t, 0, f.sure));
    window.sesWav = () => wav(sesiIsle(f));
    if (new URLSearchParams(location.search).has('kayit')) { window.seek(0); return; }
    // tarayıcıda izleme: tıklayınca baştan, sesli oynar
    let bas = performance.now(), ctx, kaynak;
    const cal = () => { ctx ??= new AudioContext(); kaynak?.stop(); const y = sesiIsle(f), b = ctx.createBuffer(1, y.length, HZ); b.copyToChannel(y, 0);
      kaynak = ctx.createBufferSource(); kaynak.buffer = b; kaynak.loop = true; kaynak.connect(ctx.destination); kaynak.start(); bas = performance.now(); };
    addEventListener('click', cal);
    const dongu = () => { window.seek(((performance.now() - bas) / 1000) % f.sure); requestAnimationFrame(dongu); };
    dongu();
  };
  return { baslat };
})();
