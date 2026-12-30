// Yerel Tesseract bağlayıcısı. Kabuk yok (execFile), zaman aşımı var, aynı anda tek iş, geçici dosyalar finally ile silinir.
import { execFile } from 'node:child_process';
import { existsSync, mkdtempSync, rmSync, writeFileSync, readdirSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { AppError } from '../db/db.ts';
import type { Extraction, Extractor } from './index.ts';
import { readFields } from './z.ts';
import type { Own, Part } from './alanlar.ts';

function run(cmd: string, args: string[], timeoutMs: number): Promise<string> {
  return new Promise((resolve, reject) => {
    // Tek iş parçacığı: işlemci doluyken Tesseract'ın iş parçacıkları birbirini bekleyip zaman aşımına düşüyordu
    execFile(cmd, args, { timeout: timeoutMs, maxBuffer: 16 * 1024 * 1024, killSignal: 'SIGKILL', env: { ...process.env, OMP_THREAD_LIMIT: '1' } }, (err, stdout) => {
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

const WANTED_LANGS = ['eng', 'sqi', 'tur'];
const WINDOWS_PATHS = ['C:\\Program Files\\Tesseract-OCR\\tesseract.exe', 'C:\\Program Files (x86)\\Tesseract-OCR\\tesseract.exe'];

/** Tesseract yolu: TESSERACT_BIN > Windows varsayılan kurulum yolları > PATH'teki 'tesseract'. PATH ayarı gerekmez. */
export function pickBin(env: Record<string, string | undefined>, platform: string, exists: (p: string) => boolean): string {
  const given = env.TESSERACT_BIN?.trim();
  if (given) return given;
  if (platform === 'win32') for (const p of WINDOWS_PATHS) if (exists(p)) return p;
  return 'tesseract';
}
/** Kurulu dillerden istenenleri seç ('--list-langs' çıktısı). Hiçbiri yoksa null. */
export function pickLangs(listOutput: string, override?: string): { langs: string; missing: string[] } | null {
  if (override?.trim()) return { langs: override.trim(), missing: [] };
  const have = new Set(listOutput.split(/\r?\n/).map((x) => x.trim()).filter((x) => x && !x.startsWith('List of')));
  const use = WANTED_LANGS.filter((l) => have.has(l));
  if (use.length === 0) return null;
  return { langs: use.join('+'), missing: WANTED_LANGS.filter((l) => !have.has(l)) };
}

/** TSV → satırlar (blok/paragraf/satır anahtarıyla gruplanır, güven 0..1). */
export function tsvToLines(tsv: string): Part[] {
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
export function serialize<T>(fn: () => Promise<T>): Promise<T> {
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

  private resolved: { bin: string; langs: string } | null = null;
  private async resolve(): Promise<{ bin: string; langs: string }> {
    if (this.resolved) return this.resolved;
    const bin = this.opts.bin ?? pickBin(process.env, process.platform, existsSync);
    const list = await run(bin, ['--list-langs'], 10_000); // ENOENT → OCR_UNAVAILABLE (elle giriş)
    const pick = pickLangs(list, this.opts.langs ?? process.env.TESSERACT_LANGS);
    if (!pick) throw new AppError(503, 'OCR_UNAVAILABLE', 'Tesseract dil verisi (eng/sqi/tur) bulunamadı; elle giriş yapın');
    if (pick.missing.length) console.warn(`[ocr] Eksik dil verisi: ${pick.missing.join(', ')} (kurulu olanlarla çalışılıyor: ${pick.langs})`);
    this.resolved = { bin, langs: pick.langs };
    return this.resolved;
  }

  async version(): Promise<string> {
    const out = await run((await this.resolve().catch(() => null))?.bin ?? this.opts.bin ?? 'tesseract', ['--version'], 10_000).catch(() => '');
    return out.split('\n')[0]?.trim() || 'unknown';
  }

  extract(image: Buffer, mime: string, own?: Own): Promise<Extraction | null> {
    return serialize(async () => {
      const { bin, langs } = await this.resolve();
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
        const tsv = await run(bin, [input, 'stdout', '-l', langs, '--psm', '6', '-c', 'tessedit_create_tsv=1'], timeout);
        const lines = tsvToLines(tsv);
        if (lines.length === 0) throw new AppError(422, 'OCR_EMPTY', 'Metin okunamadı; daha net, düz ve iyi aydınlatılmış fotoğraf isteyin');
        return { engine: this.name, version: await this.version(), fields: readFields(lines, own) };
      } finally {
        rmSync(dir, { recursive: true, force: true });
      }
    });
  }
}
