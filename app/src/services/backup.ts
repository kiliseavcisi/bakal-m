// Şifreli, artımlı yedek (docs/GUVENLIK_YEDEK_KDV_V1.md §2F). Yedek deposunda hiçbir şey silinmez.
import { createHash, randomBytes } from 'node:crypto';
import { closeSync, existsSync, fsyncSync, mkdirSync, mkdtempSync, openSync, readFileSync, readdirSync, realpathSync, renameSync, rmSync, rmdirSync, statSync, writeFileSync, writeSync } from 'node:fs';
import { dirname, join, resolve, sep } from 'node:path';
import { DatabaseSync } from 'node:sqlite';
import type { DB } from '../db/db.ts';
import { AppError } from '../db/db.ts';
import { base32 } from '../core/totp.ts';
import { SEAL_OVERHEAD, open, seal } from '../core/seal.ts';

const sha = (b: Buffer): string => createHash('sha256').update(b).digest('hex');
const DAY = 24 * 3600 * 1000;
const NAME = /^yedek-(\d{4}-\d{2}-\d{2}T\d{2}-\d{2}-\d{2}-\d{3}Z)\.manifest$/;

export interface Manifest { version: 1; createdAt: string; db: string; dbSha: string; secret: string; docs: Array<{ path: string; sha256: string }> }

// ---- Anahtar / kurtarma kodu ----
export function loadBackupKey(dataDir: string): Buffer {
  const p = join(dataDir, 'backup.key');
  if (existsSync(p)) {
    const k = Buffer.from(readFileSync(p, 'utf8').trim(), 'hex');
    if (k.length !== 32) throw new Error('backup.key bozuk'); // yenisi üretilmez: eski yedekler açılamaz hale gelirdi
    return k;
  }
  mkdirSync(dataDir, { recursive: true });
  const k = randomBytes(32);
  writeFileSync(p, k.toString('hex'), { mode: 0o600, flag: 'wx' });
  return k;
}
/** 32 bayt anahtar + 3 bayt sağlama → base32, 4'lü gruplar. */
export function recoveryCode(key: Buffer): string {
  const sum = createHash('sha256').update(key).digest().subarray(0, 3);
  return (base32(Buffer.concat([key, sum])).match(/.{1,4}/g) as string[]).join('-');
}
export function parseRecoveryCode(code: string): Buffer {
  const s = code.toUpperCase().replace(/[\s-]/g, '');
  const bad = (): never => { throw new Error('Kurtarma kodu hatalı; tamamını eksiksiz girin'); };
  if (!/^[A-Z2-7]{56}$/.test(s)) return bad();
  let bits = 0, val = 0;
  const out: number[] = [];
  for (const c of s) {
    val = (val << 5) | 'ABCDEFGHIJKLMNOPQRSTUVWXYZ234567'.indexOf(c); bits += 5;
    if (bits >= 8) { out.push((val >>> (bits - 8)) & 255); bits -= 8; }
    val &= (1 << bits) - 1;
  }
  const b = Buffer.from(out);
  const key = b.subarray(0, 32);
  return createHash('sha256').update(key).digest().subarray(0, 3).equals(b.subarray(32, 35)) ? key : bad();
}

// ---- Dosya yardımcıları ----
function writeAtomic(path: string, data: Buffer): void {
  mkdirSync(dirname(path), { recursive: true });
  const tmp = `${path}.tmp-${process.pid}`;
  const fd = openSync(tmp, 'w', 0o600);
  try { for (let o = 0; o < data.length;) o += writeSync(fd, data, o); fsyncSync(fd); } finally { closeSync(fd); }
  renameSync(tmp, path);
}
/** Var olan en yakın üst klasörün gerçek yolu üzerinden (bağlantılar çözülür) iç içelik kontrolü. */
function real(p: string): string {
  const abs = resolve(p);
  if (existsSync(abs)) return realpathSync(abs);
  const up = dirname(abs);
  return up === abs ? abs : join(real(up), abs.slice(up.length));
}
export function assertBackupLocation(dataDir: string, backupDir: string): void {
  const d = real(dataDir), b = real(backupDir);
  if (d === b || b.startsWith(d + sep) || d.startsWith(b + sep)) throw new AppError(400, 'BACKUP_LOCATION', 'Yedek klasörü veri klasöründen ayrı olmalı');
}

export function listBackups(backupDir: string): string[] {
  if (!existsSync(backupDir)) return [];
  return readdirSync(backupDir).filter((f) => NAME.test(f)).sort();
}
const stampToMs = (name: string): number => {
  const s = (NAME.exec(name) as RegExpExecArray)[1] as string;
  return Date.parse(`${s.slice(0, 13)}:${s.slice(14, 16)}:${s.slice(17, 19)}.${s.slice(20)}`);
};
/** Gelecek tarihli yedek (saat geri alınmış) "son yedek" sayılmaz; yoksa otomatik yedek durur. */
export function backupDue(names: string[], now: number): boolean {
  return !names.map(stampToMs).some((t) => t <= now && now - t < DAY);
}

function readManifest(backupDir: string, name: string, key: Buffer): Manifest {
  if (!NAME.test(name)) throw new Error('yedek adı geçersiz');
  let plain: Buffer;
  try { plain = open(key, readFileSync(join(backupDir, name)), name); } catch { throw new Error('Yedek açılamadı: kurtarma kodu bu yedeğe ait değil veya dosya bozuk'); }
  const m = JSON.parse(plain.toString('utf8')) as Manifest;
  if (m.version !== 1) throw new Error('Yedek sürümü tanınmıyor');
  return m;
}
function readDoc(backupDir: string, key: Buffer, sha256: string): Buffer {
  if (!/^[0-9a-f]{64}$/.test(sha256)) throw new Error('belge özeti geçersiz');
  const b = open(key, readFileSync(join(backupDir, 'docs', `${sha256}.enc`)), `doc:${sha256}`);
  if (sha(b) !== sha256) throw new Error(`Belge özeti tutmuyor: ${sha256.slice(0, 12)}`);
  return b;
}

// ---- Geri yükleme (doğrulama da aynı yoldan geçer) ----
/** Yedeği `target` (var olmayan veya boş) klasöre açar. Hata olursa hedef oluşmaz. */
export function restoreBackup(backupDir: string, name: string, key: Buffer, target: string): Manifest {
  const dst = resolve(target);
  if (existsSync(dst) && readdirSync(dst).length > 0) throw new Error('Hedef klasör boş değil; üzerine yazılmaz');
  const m = readManifest(backupDir, name, key);
  mkdirSync(dirname(dst), { recursive: true });
  const tmp = mkdtempSync(`${dst}.geri-`);
  try {
    const dbBuf = open(key, readFileSync(join(backupDir, 'db', `${m.db}.enc`)), `db:${m.db}`);
    if (sha(dbBuf) !== m.dbSha) throw new Error('Veritabanı özeti tutmuyor');
    writeFileSync(join(tmp, 'muhasebe.db'), dbBuf, { mode: 0o600 });
    const root = join(tmp, 'docs');
    for (const d of m.docs) {
      const abs = resolve(root, d.path);
      if (!abs.startsWith(root + sep)) throw new Error('Belge yolu geçersiz');
      mkdirSync(dirname(abs), { recursive: true });
      writeFileSync(abs, readDoc(backupDir, key, d.sha256), { mode: 0o600 });
    }
    writeFileSync(join(tmp, 'secret.key'), m.secret, { mode: 0o600 });
    writeFileSync(join(tmp, 'backup.key'), key.toString('hex'), { mode: 0o600 });
    const chk = new DatabaseSync(join(tmp, 'muhasebe.db'), { readOnly: true });
    try {
      const r = chk.prepare('PRAGMA integrity_check').get() as { integrity_check: string };
      if (r.integrity_check !== 'ok') throw new Error('Veritabanı bütünlük kontrolünden geçmedi');
      const n = (chk.prepare('SELECT COUNT(*) n FROM documents').get() as { n: number }).n;
      if (n !== m.docs.length) throw new Error('Belge sayısı veritabanıyla uyuşmuyor');
    } finally { chk.close(); }
    if (existsSync(dst)) rmdirSync(dst); // yalnız BOŞ klasörü kaldırır; doluysa hata verir
    renameSync(tmp, dst);
    return m;
  } catch (e) {
    rmSync(tmp, { recursive: true, force: true });
    throw e;
  }
}

/** Yedeği diske açmadan doğrular: her dosya çözülür ve özeti karşılaştırılır. */
export function verifyBackup(backupDir: string, name: string, key: Buffer): { docs: number } {
  const m = readManifest(backupDir, name, key);
  if (sha(open(key, readFileSync(join(backupDir, 'db', `${m.db}.enc`)), `db:${m.db}`)) !== m.dbSha) throw new Error('Veritabanı özeti tutmuyor');
  for (const d of m.docs) readDoc(backupDir, key, d.sha256);
  return { docs: m.docs.length };
}

export interface BackupStatus { enabled: boolean; dir: string | null; last: string | null; count: number; error: string | null; running: boolean; due: boolean }

export class BackupService {
  private readonly db: DB;
  private readonly dataDir: string;
  readonly dir: string | null;
  private error: string | null = null;
  private running = false;
  constructor(db: DB, dataDir: string, backupDir: string | null) {
    if (backupDir) assertBackupLocation(dataDir, backupDir);
    this.db = db; this.dataDir = dataDir; this.dir = backupDir ? resolve(backupDir) : null;
  }

  status(now = Date.now()): BackupStatus {
    let names: string[] = [];
    let error = this.error;
    try { if (this.dir) names = listBackups(this.dir); } catch { error = 'Yedek klasörü okunamıyor'; }
    const past = names.filter((n) => stampToMs(n) <= now);
    const last = past.length ? new Date(stampToMs(past.at(-1) as string)).toISOString() : null;
    return { enabled: this.dir !== null, dir: this.dir, last, count: names.length, error, running: this.running, due: this.dir !== null && backupDue(names, now) };
  }

  run(now = new Date()): { name: string; docs: number } {
    if (!this.dir) throw new AppError(409, 'BACKUP_OFF', 'Yedek klasörü tanımlı değil');
    if (this.running) throw new AppError(409, 'BACKUP_RUNNING', 'Yedek zaten alınıyor');
    this.running = true;
    let tmp: string | null = null;
    try {
      const key = loadBackupKey(this.dataDir);
      const stamp = now.toISOString().replace(/[:.]/g, '-');
      const name = `yedek-${stamp}.manifest`;
      if (existsSync(join(this.dir, name))) throw new Error('Bu ana ait yedek zaten var');
      mkdirSync(this.dir, { recursive: true });
      tmp = mkdtempSync(join(this.dataDir, '.yedek-'));
      const snap = join(tmp, 'anlik.db');
      this.db.prepare('VACUUM INTO ?').run(snap);
      const dbBuf = readFileSync(snap);
      const s = new DatabaseSync(snap, { readOnly: true });
      let docs: Array<{ path: string; sha256: string; size: number }>;
      try {
        if ((s.prepare('PRAGMA integrity_check').get() as { integrity_check: string }).integrity_check !== 'ok') throw new Error('Veritabanı bütünlük kontrolünden geçmedi');
        docs = (s.prepare('SELECT storage_path AS path, sha256, size FROM documents ORDER BY id').all() as Array<{ path: string; sha256: string; size: number }>).map((d) => ({ path: d.path.replace(/\\/g, '/'), sha256: d.sha256, size: d.size }));
      } finally { s.close(); }
      for (const d of docs) {
        const out = join(this.dir, 'docs', `${d.sha256}.enc`);
        if (existsSync(out) && statSync(out).size === d.size + SEAL_OVERHEAD) continue; // eksik/kısalmış dosya yeniden yazılır
        const src = readFileSync(resolve(this.dataDir, 'docs', d.path));
        if (sha(src) !== d.sha256) throw new Error(`Belge bozulmuş: ${d.sha256.slice(0, 12)}`);
        writeAtomic(out, seal(key, src, `doc:${d.sha256}`));
        readDoc(this.dir, key, d.sha256); // yazılanı geri okuyup doğrula
      }
      writeAtomic(join(this.dir, 'db', `${stamp}.enc`), seal(key, dbBuf, `db:${stamp}`));
      const m: Manifest = { version: 1, createdAt: now.toISOString(), db: stamp, dbSha: sha(dbBuf), secret: readFileSync(join(this.dataDir, 'secret.key'), 'utf8'), docs: docs.map(({ path, sha256 }) => ({ path, sha256 })) };
      const box = seal(key, Buffer.from(JSON.stringify(m)), name);
      // Önce doğrula, sonra "geçerli yedek" işareti olan bildirimi yerine koy
      if (sha(open(key, readFileSync(join(this.dir, 'db', `${stamp}.enc`)), `db:${stamp}`)) !== m.dbSha) throw new Error('Yazılan veritabanı doğrulanamadı');
      writeAtomic(join(this.dir, name), box);
      this.error = null;
      return { name, docs: docs.length };
    } catch (e) {
      this.error = e instanceof Error ? e.message : String(e);
      throw e instanceof AppError ? e : new AppError(500, 'BACKUP_FAILED', `Yedek alınamadı: ${this.error}`);
    } finally {
      if (tmp) rmSync(tmp, { recursive: true, force: true });
      this.running = false;
    }
  }

  /** Açılışta ve saatte bir. Hata sunucuyu düşürmez; durumda görünür ve bir sonraki saatte yeniden denenir. */
  tick(now = new Date()): boolean {
    if (!this.dir || this.running || !this.status(now.getTime()).due) return false;
    try { this.run(now); return true; } catch { console.error('[yedek] başarısız:', this.error); return false; }
  }
}
