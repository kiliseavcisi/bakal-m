// Görüntü işlemleri: açma (JPEG/PNG), telefon yön bilgisi, küçültme, çevirme, eğik kesim. Yerel kitaplık yok, saf JS.
import jpeg from 'jpeg-js';
import { PNG } from 'pngjs';

/** 3 kanal, RGB, satır satır. */
export interface Img { w: number; h: number; d: Uint8Array }
/** Dörtgen: merkez, yarı eksenler (u: yazı yönü, v: aşağı). */
export interface Quad { cx: number; cy: number; ux: number; uy: number; hw: number; hh: number }

const MAX_MP = 60;

/** JPEG'teki EXIF yönü (1..8); yoksa 1. Bozuk veri 1 sayılır. */
export function exifOrientation(b: Buffer): number {
  try {
    for (let p = 2; p + 4 < b.length && b[p] === 0xff;) {
      const m = b[p + 1] as number, len = b.readUInt16BE(p + 2);
      if (m === 0xda) break;
      if (m === 0xe1 && b.toString('latin1', p + 4, p + 8) === 'Exif') {
        const t = p + 10, le = b.toString('latin1', t, t + 2) === 'II';
        const u16 = (o: number): number => le ? b.readUInt16LE(o) : b.readUInt16BE(o), u32 = (o: number): number => le ? b.readUInt32LE(o) : b.readUInt32BE(o);
        const d = t + u32(t + 4), n = u16(d);
        for (let i = 0; i < Math.min(n, 100); i++) if (u16(d + 2 + i * 12) === 0x0112) { const v = u16(d + 10 + i * 12); return v >= 1 && v <= 8 ? v : 1; }
      }
      p += 2 + len;
    }
  } catch { /* bozuk EXIF */ }
  return 1;
}

/** RGBA/RGB/gri → RGB; saydamlık beyaz üzerine. */
export function toRgb(src: Uint8Array | Uint8ClampedArray, w: number, h: number, ch: 1 | 3 | 4): Img {
  const n = w * h, d = new Uint8Array(n * 3);
  if (src.length < n * ch) throw new Error('eksik piksel');
  for (let i = 0, s = 0, o = 0; i < n; i++, s += ch, o += 3) {
    if (ch === 1) d[o] = d[o + 1] = d[o + 2] = src[s] as number;
    else if (ch === 3 || src[s + 3] === 255) { d[o] = src[s] as number; d[o + 1] = src[s + 1] as number; d[o + 2] = src[s + 2] as number; }
    else { const a = (src[s + 3] as number) / 255; for (let k = 0; k < 3; k++) d[o + k] = (src[s + k] as number) * a + 255 * (1 - a); }
  }
  return { w, h, d };
}

/** Saat yönünde k×90 derece. */
export function rotate(im: Img, k: number): Img {
  k = ((k % 4) + 4) % 4; if (k === 0) return im;
  const { w, h, d } = im, W = k === 2 ? w : h, H = k === 2 ? h : w, o = new Uint8Array(d.length);
  for (let y = 0, s = 0; y < h; y++) for (let x = 0; x < w; x++, s += 3) {
    const t = 3 * (k === 1 ? x * W + (h - 1 - y) : k === 2 ? (h - 1 - y) * W + (w - 1 - x) : (w - 1 - x) * W + y);
    o[t] = d[s] as number; o[t + 1] = d[s + 1] as number; o[t + 2] = d[s + 2] as number;
  }
  return { w: W, h: H, d: o };
}
function mirror(im: Img): Img {
  const o = new Uint8Array(im.d.length);
  for (let y = 0; y < im.h; y++) for (let x = 0; x < im.w; x++) for (let k = 0; k < 3; k++) o[(y * im.w + x) * 3 + k] = im.d[(y * im.w + im.w - 1 - x) * 3 + k] as number;
  return { ...im, d: o };
}

/** Yeniden boyutlama: küçültürken alan ortalaması, büyütürken doğrusal. */
export function resize(im: Img, W: number, H: number): Img {
  if (W === im.w && H === im.h) return im;
  const axis = (n: number, N: number): Array<[number, Float32Array]> => Array.from({ length: N }, (_, i) => {
    const s = n / N, r = Math.max(s, 1), c = (i + 0.5) * s - 0.5, a = Math.max(0, Math.ceil(c - r + 1e-6)), b = Math.min(n - 1, Math.floor(c + r - 1e-6));
    const f = new Float32Array(Math.max(1, b - a + 1)); let t = 0; for (let j = a; j <= b; j++) { const q = 1 - Math.abs(j - c) / r; f[j - a] = q; t += q; }
    if (t <= 0) { f[0] = 1; t = 1; } for (let j = 0; j < f.length; j++) f[j] = (f[j] as number) / t; return [a, f];
  });
  const xs = axis(im.w, W), ys = axis(im.h, H), mid = new Float32Array(W * im.h * 3), out = new Uint8Array(W * H * 3);
  for (let y = 0; y < im.h; y++) for (let x = 0; x < W; x++) {
    const [a, f] = xs[x] as [number, Float32Array]; let r = 0, g = 0, b = 0;
    for (let j = 0, s = (y * im.w + a) * 3; j < f.length; j++, s += 3) { const q = f[j] as number; r += q * (im.d[s] as number); g += q * (im.d[s + 1] as number); b += q * (im.d[s + 2] as number); }
    const o = (y * W + x) * 3; mid[o] = r; mid[o + 1] = g; mid[o + 2] = b;
  }
  const row = new Float32Array(W * 3);
  for (let y = 0; y < H; y++) {
    const [a, f] = ys[y] as [number, Float32Array]; row.fill(0);
    for (let j = 0; j < f.length; j++) { const q = f[j] as number, s = (a + j) * W * 3; for (let i = 0; i < row.length; i++) row[i] = (row[i] as number) + q * (mid[s + i] as number); }
    for (let i = 0, o = y * W * 3; i < row.length; i++) out[o + i] = (row[i] as number) + 0.5;
  }
  return { w: W, h: H, d: out };
}
export const fit = (im: Img, max: number): Img => { const s = max / Math.max(im.w, im.h); return s >= 1 ? im : resize(im, Math.max(1, Math.round(im.w * s)), Math.max(1, Math.round(im.h * s))); };

/** Dörtgeni H yüksekliğinde düz bir şeride çevirir; küçültürken örnekleri ortalar. */
export function crop(im: Img, q: Quad, H: number, maxW: number): Img {
  const W = Math.max(16, Math.min(maxW, Math.ceil(H * q.hw / q.hh))), o = new Uint8Array(W * H * 3), n = Math.min(4, Math.max(1, Math.ceil(2 * q.hh / H))), { w, h, d } = im;
  const sx = 2 * q.hw / W, sy = 2 * q.hh / H;
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
    let r = 0, g = 0, b = 0;
    for (let j = 0; j < n; j++) for (let i = 0; i < n; i++) {
      const a = (x + (i + 0.5) / n) * sx - q.hw, c = (y + (j + 0.5) / n) * sy - q.hh;
      const px = Math.min(w - 1.001, Math.max(0, q.cx + a * q.ux - c * q.uy - 0.5)), py = Math.min(h - 1.001, Math.max(0, q.cy + a * q.uy + c * q.ux - 0.5));
      const x0 = Math.floor(px), y0 = Math.floor(py), fx = px - x0, fy = py - y0, s = (y0 * w + x0) * 3, t = y0 + 1 < h ? s + w * 3 : s, e = x0 + 1 < w ? 3 : 0;
      const A = (1 - fx) * (1 - fy), B = fx * (1 - fy), C = (1 - fx) * fy, D = fx * fy;
      r += A * (d[s] as number) + B * (d[s + e] as number) + C * (d[t] as number) + D * (d[t + e] as number);
      g += A * (d[s + 1] as number) + B * (d[s + e + 1] as number) + C * (d[t + 1] as number) + D * (d[t + e + 1] as number);
      b += A * (d[s + 2] as number) + B * (d[s + e + 2] as number) + C * (d[t + 2] as number) + D * (d[t + e + 2] as number);
    }
    const k = (y * W + x) * 3, m = n * n; o[k] = r / m + 0.5; o[k + 1] = g / m + 0.5; o[k + 2] = b / m + 0.5;
  }
  return { w: W, h: H, d: o };
}

export function decodeImage(b: Buffer, max = 3000): Img {
  const png = b.length > 24 && b[0] === 0x89 && b[1] === 0x50;
  if (png && b.readUInt32BE(16) * b.readUInt32BE(20) > MAX_MP * 1e6) throw new Error('resim çok büyük');
  if (png) { const p = PNG.sync.read(b); return fit(toRgb(p.data, p.width, p.height, 4), max); }
  const j = jpeg.decode(b, { useTArray: true, formatAsRGBA: false, maxResolutionInMP: MAX_MP, maxMemoryUsageInMB: 1024, tolerantDecoding: true });
  let im = fit(toRgb(j.data, j.width, j.height, 3), max); const o = exifOrientation(b);
  if ([2, 4, 5, 7].includes(o)) im = mirror(im);
  return rotate(im, [0, 0, 0, 2, 2, 3, 1, 1, 3][o] as number); // 5 ve 7 aynadan sonra döner
}
