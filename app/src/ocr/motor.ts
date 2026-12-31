// Okuma motoru: PP-OCRv6 ile yazıyı bulur ve tanır. İş parçacığı içinde de doğrudan da çağrılabilir (docs/OKUMA_MOTORU_V1.md §2, adım 2-5).
import { readFileSync } from 'node:fs';
import { availableParallelism } from 'node:os';
import { join } from 'node:path';
import * as ort from 'onnxruntime-web';
import { crop, decodeImage, fit, resize, rotate, toRgb } from './goruntu.ts';
import type { Img, Quad } from './goruntu.ts';

/** Belgedeki bir yazı parçası. x,y: sol üst; ang: eğim (radyan); W,H: sayfa. */
export interface Piece { text: string; conf: number; x: number; y: number; w: number; h: number; ang: number }
export interface Page { w: number; h: number; pieces: Piece[] }
export interface RawImage { data: Uint8Array | Uint8ClampedArray; w: number; h: number; ch: 1 | 3 | 4 }

const LETTERS = ' !"#%&\'()*+,-./0123456789:;<=>@ABCDEFGHIJKLMNOPQRSTUVWXYZ[]_abcdefghijklmnopqrstuvwxyz|€£$°№×–—“”’„•ËëÇçŞşĞğıİÖöÜüČčĆćŽžŠšĐđ';

export class Motor {
  private readonly det: ort.InferenceSession; private readonly rec: ort.InferenceSession; private readonly chars: string[]; private readonly allowed: number[];
  private constructor(det: ort.InferenceSession, rec: ort.InferenceSession, chars: string[]) {
    this.det = det; this.rec = rec; this.chars = chars; this.allowed = chars.flatMap((c, i) => c.length === 1 && LETTERS.includes(c) ? [i] : []);
  }
  static async open(dir: string): Promise<Motor> {
    ort.env.wasm.numThreads = Math.max(1, Math.min(4, availableParallelism() - 1)); ort.env.logLevel = 'error';
    const recBytes = readFileSync(join(dir, 'tani.onnx'));
    const opt: ort.InferenceSession.SessionOptions = { executionProviders: ['wasm'], graphOptimizationLevel: 'all' };
    const det = await ort.InferenceSession.create(new Uint8Array(readFileSync(join(dir, 'bul.onnx'))), opt), rec = await ort.InferenceSession.create(new Uint8Array(recBytes), opt);
    return new Motor(det, rec, ['', ...charList(recBytes), ' ']);
  }

  /** Yazı bölgeleri, im koordinatlarında. */
  private async find(im: Img): Promise<Quad[]> {
    const s = Math.max(Math.min(1, 1600 / Math.max(im.w, im.h)), Math.min(3, 640 / Math.min(im.w, im.h)));
    const r32 = (n: number): number => Math.max(32, Math.round(n * s / 32) * 32); const W = r32(im.w), H = r32(im.h);
    const t = tensor([resize(im, W, H)], W, H); const o = (await this.det.run({ [this.det.inputNames[0] as string]: t }))[this.det.outputNames[0] as string] as ort.Tensor;
    return regions(o.data as Float32Array, W, H).map((q) => scale(q, im.w / W, im.h / H));
  }
  private async read(crops: Img[]): Promise<Array<{ text: string; conf: number }>> {
    const out: Array<{ text: string; conf: number }> = Array.from({ length: crops.length }, () => ({ text: '', conf: 0 }));
    const order = crops.map((_, i) => i).sort((a, b) => (crops[a] as Img).w - (crops[b] as Img).w);
    for (let b = 0; b < order.length;) {
      const g: number[] = []; let W = 0; // benzer genişliktekiler birlikte; toplam alan sınırlı
      while (b < order.length && g.length < 8) { const w = (crops[order[b] as number] as Img).w; if (g.length && Math.max(W, w) * (g.length + 1) > 2600) break; W = Math.max(W, w, 64); g.push(order[b++] as number); }
      W = Math.ceil(W / 8) * 8;
      const o = (await this.rec.run({ [this.rec.inputNames[0] as string]: tensor(g.map((i) => crops[i] as Img), W, 48) }))[this.rec.outputNames[0] as string] as ort.Tensor;
      const [, T, C] = o.dims as [number, number, number], p = o.data as Float32Array;
      g.forEach((idx, n) => {
        let text = '', prev = 0, sum = 0, cnt = 0;
        for (let t = 0; t < T; t++) {
          const at = (n * T + t) * C; let best = 0, bp = p[at] as number, tot = bp;
          for (const c of this.allowed) { const v = p[at + c] as number; tot += v; if (v > bp) { bp = v; best = c; } }
          if (best !== 0 && best !== prev) { text += this.chars[best]; sum += tot > 0 ? bp / tot : 0; cnt++; }
          prev = best;
        }
        out[idx] = { text: text.trim(), conf: cnt ? sum / cnt : 0 };
      });
    }
    return out;
  }
  private strip(im: Img, q: Quad): Img { return crop(im, q, 48, 1600); }

  async page(input: Buffer | RawImage): Promise<Page> {
    let im = Buffer.isBuffer(input) ? decodeImage(input) : fit(toRgb(input.data, input.w, input.h, input.ch), 3000);
    let qs = await this.find(im);
    // Yön: satırların çoğu dikse çeyrek tur; sonra en uzun satırlarla düz mü ters mi denenir.
    const weight = (f: (q: Quad) => boolean): number => qs.filter(f).reduce((a, q) => a + Math.max(q.hw, q.hh), 0);
    const tall = weight((q) => q.hh > 1.8 * q.hw), wide = weight((q) => q.hw > 1.8 * q.hh);
    if (tall > 1.5 * wide) { im = rotate(im, 1); qs = await this.find(im); }
    if (qs.length) {
      const top = [...qs].sort((a, b) => b.hw - a.hw).slice(0, 6), avg = (r: Array<{ conf: number; text: string }>): number => r.reduce((a, x) => a + x.conf * Math.min(1, x.text.length / 4), 0) / r.length;
      const up = avg(await this.read(top.map((q) => this.strip(im, q))));
      if (up < 0.85) {
        const down = avg(await this.read(top.map((q) => this.strip(im, { ...q, ux: -q.ux, uy: -q.uy }))));
        if (down > up + 0.1) { im = rotate(im, 2); qs = qs.map((q) => ({ ...q, cx: im.w - q.cx, cy: im.h - q.cy })); }
      }
    }
    const txt = await this.read(qs.map((q) => this.strip(im, q)));
    const pieces = qs.flatMap((q, i): Piece[] => { const r = txt[i] as { text: string; conf: number }; return r.text && r.conf >= 0.5 ? [{ ...r, x: q.cx - q.hw * q.ux + q.hh * q.uy, y: q.cy - q.hh, w: 2 * q.hw, h: 2 * q.hh, ang: Math.atan2(q.uy, q.ux) }] : []; });
    return { w: im.w, h: im.h, pieces };
  }
}

/** ONNX üst verisindeki "character" alanı (satır başına bir karakter). */
export function charList(onnx: Buffer): string[] {
  const key = Buffer.from('character', 'latin1');
  for (let p = onnx.lastIndexOf(key); p > 0; p = onnx.lastIndexOf(key, p - 1)) {
    if (onnx[p + 9] !== 0x12) continue;
    let n = 0, i = p + 10; for (let s = 0; ; s += 7) { const c = onnx[i++] as number; n |= (c & 127) << s; if (c < 128) break; }
    const list = onnx.toString('utf8', i, i + n).split('\n'); if (list.at(-1) === '') list.pop(); if (list.length > 1000) return list;
  }
  throw new Error('karakter listesi yok');
}

/** BGR, -1..1, sağı sıfırla doldurulmuş. */
function tensor(ims: Img[], W: number, H: number): ort.Tensor {
  const P = W * H, a = new Float32Array(ims.length * 3 * P);
  ims.forEach((im, n) => { for (let y = 0; y < im.h; y++) for (let x = 0, s = y * im.w * 3, o = n * 3 * P + y * W; x < im.w; x++, s += 3, o++) { a[o] = (im.d[s + 2] as number) / 127.5 - 1; a[o + P] = (im.d[s + 1] as number) / 127.5 - 1; a[o + 2 * P] = (im.d[s] as number) / 127.5 - 1; } });
  return new ort.Tensor('float32', a, [ims.length, 3, H, W]);
}
function scale(q: Quad, kx: number, ky: number): Quad {
  const ex = q.ux * kx, ey = q.uy * ky, l = Math.hypot(ex, ey); return { cx: q.cx * kx, cy: q.cy * ky, ux: ex / l, uy: ey / l, hw: q.hw * l, hh: q.hh * Math.hypot(q.uy * kx, q.ux * ky) };
}

/** Olasılık haritası → en küçük dörtgenler (eşik 0.3, kutu eşiği 0.5, genişletme 1.6; PP-OCR ayarları). */
export function regions(prob: Float32Array, W: number, H: number, max = 400): Quad[] {
  const on = new Uint8Array(W * H); // 2x2 genişletme
  for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) if ((prob[y * W + x] as number) > 0.3) { const i = y * W + x; on[i] = 1; if (x + 1 < W) on[i + 1] = 1; if (y + 1 < H) { on[i + W] = 1; if (x + 1 < W) on[i + W + 1] = 1; } }
  const stack = new Int32Array(W * H), out: Quad[] = [];
  for (let start = 0; start < on.length && out.length < max; start++) {
    if (on[start] !== 1) continue;
    let sp = 0, sum = 0, cnt = 0; stack[sp++] = start; on[start] = 2; const lo = new Map<number, number>(), hi = new Map<number, number>();
    while (sp) {
      const i = stack[--sp] as number, y = (i / W) | 0, x = i - y * W; sum += prob[i] as number; cnt++;
      if (x < (lo.get(y) ?? W)) lo.set(y, x); if (x > (hi.get(y) ?? -1)) hi.set(y, x);
      for (let dy = -1; dy <= 1; dy++) for (let dx = -1; dx <= 1; dx++) { const X = x + dx, Y = y + dy; if (X < 0 || Y < 0 || X >= W || Y >= H) continue; const j = Y * W + X; if (on[j] === 1) { on[j] = 2; stack[sp++] = j; } }
    }
    if (cnt < 12 || sum / cnt < 0.5) continue;
    const pts: Array<[number, number]> = []; for (const [y, x] of lo) pts.push([x, y], [x, y + 1]); for (const [y, x] of hi) pts.push([x + 1, y], [x + 1, y + 1]);
    const q = minRect(pts); if (Math.min(q.hw, q.hh) < 1.5) continue;
    const grow = 4 * q.hw * q.hh * 1.6 / (4 * (q.hw + q.hh)); out.push({ ...q, hw: q.hw + grow, hh: q.hh + grow });
  }
  return out;
}

/** En küçük alanlı dörtgen; u ekseni yataya yakın seçilir. */
export function minRect(pts: Array<[number, number]>): Quad {
  pts.sort((a, b) => a[0] - b[0] || a[1] - b[1]);
  const half = (ps: Array<[number, number]>): Array<[number, number]> => { const s: Array<[number, number]> = []; for (const p of ps) { while (s.length > 1) { const a = s[s.length - 2] as [number, number], b = s[s.length - 1] as [number, number]; if ((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]) > 0) break; s.pop(); } s.push(p); } s.pop(); return s; };
  const hull = [...half(pts), ...half([...pts].reverse())]; let best: Quad | null = null, area = Infinity;
  for (let i = 0; i < hull.length; i++) {
    const a = hull[i] as [number, number], b = hull[(i + 1) % hull.length] as [number, number], l = Math.hypot(b[0] - a[0], b[1] - a[1]); if (l === 0) continue;
    let ux = (b[0] - a[0]) / l, uy = (b[1] - a[1]) / l; if (Math.abs(uy) > Math.abs(ux)) [ux, uy] = [-uy, ux]; if (ux < 0) { ux = -ux; uy = -uy; }
    let a0 = Infinity, a1 = -Infinity, c0 = Infinity, c1 = -Infinity;
    for (const [x, y] of hull) { const p = x * ux + y * uy, q = -x * uy + y * ux; if (p < a0) a0 = p; if (p > a1) a1 = p; if (q < c0) c0 = q; if (q > c1) c1 = q; }
    const A = (a1 - a0) * (c1 - c0); if (A < area - 1e-6) { area = A; const p = (a0 + a1) / 2, q = (c0 + c1) / 2; best = { cx: p * ux - q * uy, cy: p * uy + q * ux, ux, uy, hw: (a1 - a0) / 2, hh: (c1 - c0) / 2 }; }
  }
  return best ?? { cx: 0, cy: 0, ux: 1, uy: 0, hw: 0, hh: 0 };
}
