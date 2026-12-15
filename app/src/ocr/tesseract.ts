// Yerel Tesseract bağlayıcısı. Kabuk yok (execFile), zaman aşımı var, aynı anda tek iş, geçici dosyalar finally ile silinir.
import { execFile } from 'node:child_process';
import { mkdtempSync, rmSync, writeFileSync, readdirSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { AppError } from '../db/db.ts';
import type { Extraction, Extractor } from './index.ts';
import { parseInvoiceFields } from './parse.ts';
import type { OcrLine } from './parse.ts';

function run(cmd: string, args: string[], timeoutMs: number): Promise<string> {
  return new Promise((resolve, reject) => {
    execFile(cmd, args, { timeout: timeoutMs, maxBuffer: 16 * 1024 * 1024, killSignal: 'SIGKILL' }, (err, stdout) => {
      if (err) {
        const code = (err as NodeJS.ErrnoException).code;
        if (code === 'ENOENT') return reject(new AppError(503, 'OCR_UNAVAILABLE', `OCR aracı bulunamadı (${cmd}); elle giriş yapın`));
        if ((err as { killed?: boolean }).killed) return reject(new AppError(504, 'OCR_TIMEOUT', 'OCR zaman aşımına uğradı; elle giriş yapın'));
        return reject(new AppError(502, 'OCR_FAILED', 'OCR çalışmadı; elle giriş yapın'));
      }
      resolve(stdout);
    });
  });
}

/** TSV → satırlar (blok/paragraf/satır anahtarıyla gruplanır, güven 0..1). */
export function tsvToLines(tsv: string): OcrLine[] {
  const groups = new Map<string, { words: string[]; confs: number[] }>();
  for (const row of tsv.split('\n').slice(1)) {
    const c = row.split('\t');
    if (c.length < 12 || c[0] !== '5') continue;
    const text = (c[11] ?? '').trim();
    const conf = Number(c[10]);
    if (!text || !Number.isFinite(conf) || conf < 0) continue;
    const key = `${c[2]}-${c[3]}-${c[4]}`;
    const g = groups.get(key) ?? { words: [], confs: [] };
    g.words.push(text);
    g.confs.push(conf / 100);
    groups.set(key, g);
  }
  return [...groups.values()].map((g) => ({ text: g.words.join(' '), conf: g.confs.reduce((a, b) => a + b, 0) / g.confs.length }));
}

// Basit kuyruk: aynı anda 1 OCR işi (CPU/DoS koruması)
let chain: Promise<unknown> = Promise.resolve();
let waiting = 0;
const MAX_WAITING = 5;
function serialize<T>(fn: () => Promise<T>): Promise<T> {
  if (waiting >= MAX_WAITING) return Promise.reject(new AppError(429, 'OCR_BUSY', 'OCR meşgul; birazdan tekrar deneyin'));
  waiting++;
  const p = chain.then(fn, fn).finally(() => { waiting--; });
  chain = p.catch(() => undefined);
  return p;
}

export class TesseractExtractor implements Extractor {
  readonly name = 'tesseract';
  private readonly opts: { bin?: string; pdftoppm?: string; langs?: string; timeoutMs?: number };
  constructor(opts: { bin?: string; pdftoppm?: string; langs?: string; timeoutMs?: number } = {}) {
    this.opts = opts;
  }

  async version(): Promise<string> {
    const out = await run(this.opts.bin ?? 'tesseract', ['--version'], 10_000).catch(() => '');
    return out.split('\n')[0]?.trim() || 'unknown';
  }

  extract(image: Buffer, mime: string): Promise<Extraction | null> {
    return serialize(async () => {
      const bin = this.opts.bin ?? 'tesseract';
      const timeout = this.opts.timeoutMs ?? 45_000;
      const dir = mkdtempSync(join(tmpdir(), 'ocr-'));
      try {
        let input: string;
        if (mime === 'application/pdf') {
          const pdf = join(dir, 'in.pdf');
          writeFileSync(pdf, image, { mode: 0o600 });
          await run(this.opts.pdftoppm ?? 'pdftoppm', ['-png', '-r', '200', '-f', '1', '-l', '1', pdf, join(dir, 'page')], timeout);
          const png = readdirSync(dir).find((n) => n.startsWith('page') && n.endsWith('.png'));
          if (!png) throw new AppError(502, 'OCR_FAILED', 'PDF görüntüye çevrilemedi; elle giriş yapın');
          input = join(dir, png);
        } else {
          input = join(dir, mime === 'image/png' ? 'in.png' : 'in.jpg');
          writeFileSync(input, image, { mode: 0o600 });
        }
        const tsv = await run(bin, [input, 'stdout', '-l', this.opts.langs ?? 'eng+sqi+tur', '--psm', '6', 'tsv'], timeout);
        const lines = tsvToLines(tsv);
        if (lines.length === 0) throw new AppError(422, 'OCR_EMPTY', 'Metin okunamadı; daha net, düz ve iyi aydınlatılmış fotoğraf isteyin');
        return { engine: this.name, version: await this.version(), fields: parseInvoiceFields(lines) };
      } finally {
        rmSync(dir, { recursive: true, force: true });
      }
    });
  }
}
