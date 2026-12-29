import { test } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, mkdirSync, mkdtempSync, readFileSync, readdirSync, rmSync, symlinkSync, truncateSync, writeFileSync } from 'node:fs';
import { spawnSync } from 'node:child_process';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { openDb } from '../src/db/db.ts';
import { createUser, login } from '../src/services/auth.ts';
import { readDocumentFile, uploadDocument } from '../src/services/documents.ts';
import { verifyAuditChain } from '../src/services/audit.ts';
import { BackupService, assertBackupLocation, backupDue, listBackups, loadBackupKey, parseRecoveryCode, recoveryCode, restoreBackup, verifyBackup } from '../src/services/backup.ts';
import { jpeg, mkCompany, mkSession } from './helpers.ts';
import type { Ctx } from './helpers.ts';

function env() {
  const root = mkdtempSync(join(tmpdir(), 'yedek-')); const data = join(root, 'data'); const dir = join(root, 'Yedek klasörü');
  mkdirSync(data); writeFileSync(join(data, 'secret.key'), 'ab'.repeat(32));
  const db = openDb(join(data, 'muhasebe.db')); const userId = createUser(db, 'a@test.example', 'T', 'parola-123456');
  const c: Ctx = { db, dir: data, userId, secret: Buffer.alloc(32) };
  const co = mkCompany(c, 'Pëllumbi'); const s = mkSession(c, co);
  const up = (n: number) => uploadDocument(db, data, co, s, jpeg(n), null).documentId;
  return { root, data, dir, c, co, up, svc: new BackupService(db, data, dir) };
}

test('gidiş-dönüş: yedekle, geri yükle, belge ve denetim zinciri aynı; artımlı; düz veri sızmaz', () => {
  const e = env(); const d1 = e.up(1); e.up(2);
  const a = e.svc.run(new Date('2026-12-01T10:00:00.000Z'));
  assert.equal(a.docs, 2); e.up(3);
  e.svc.run(new Date('2026-12-02T10:00:00.000Z'));
  assert.equal(readdirSync(join(e.dir, 'docs')).length, 3);
  const key = loadBackupKey(e.data);
  const out = join(e.root, 'geri');
  restoreBackup(e.dir, listBackups(e.dir)[1] as string, parseRecoveryCode(recoveryCode(key).toLowerCase()), out);
  const db = openDb(join(out, 'muhasebe.db'));
  assert.deepEqual(readDocumentFile(db, out, e.co, d1).data, jpeg(1));
  assert.ok(verifyAuditChain(db, e.co).ok);
  assert.ok(login(db, 'a@test.example', 'parola-123456', 'ip').token);
  assert.equal(readFileSync(join(out, 'secret.key'), 'utf8'), 'ab'.repeat(32));
  // ilk yedek, sonradan eklenen belgeyi içermez
  assert.equal(verifyBackup(e.dir, listBackups(e.dir)[0] as string, key).docs, 2);
  const all = Buffer.concat(readdirSync(e.dir, { recursive: true, withFileTypes: true }).filter((f) => f.isFile()).map((f) => readFileSync(join(f.parentPath, f.name))));
  for (const plain of ['SQLite format', 'fake-jpeg', 'llumbi', key.toString('hex')]) assert.ok(!all.includes(plain), plain);
  assert.ok(!readdirSync(e.data).some((f) => f.startsWith('.yedek-')));
});

test('hatalar: yanlış kod, değişmiş bayt, dolu hedef → hedef oluşmaz', () => {
  const e = env(); e.up(1); e.svc.run(); const name = listBackups(e.dir)[0] as string; const key = loadBackupKey(e.data); const out = join(e.root, 'geri');
  assert.throws(() => parseRecoveryCode('ABCD'), /Kurtarma kodu/);
  const code = recoveryCode(key); assert.throws(() => parseRecoveryCode((code[0] === 'A' ? 'B' : 'A') + code.slice(1)), /Kurtarma kodu/);
  assert.throws(() => restoreBackup(e.dir, name, Buffer.alloc(32), out), /açılamadı/);
  const f = join(e.dir, 'docs', readdirSync(join(e.dir, 'docs'))[0] as string); const b = readFileSync(f); b[b.length - 1]! ^= 1; writeFileSync(f, b);
  assert.throws(() => restoreBackup(e.dir, name, key, out));
  assert.throws(() => verifyBackup(e.dir, name, key));
  assert.ok(!existsSync(out)); assert.deepEqual(readdirSync(e.root).filter((x) => x.includes('.geri-')), []);
  b[b.length - 1]! ^= 1; writeFileSync(f, b);
  mkdirSync(out); writeFileSync(join(out, 'x'), '1');
  assert.throws(() => restoreBackup(e.dir, name, key, out), /boş değil/);
  assert.equal(readFileSync(join(out, 'x'), 'utf8'), '1');
});

test('eksik/bozuk kaynak belge → yedek başarısız, durumda görünür; kısalmış yedek dosyası yeniden yazılır', () => {
  const e = env(); const id = e.up(1); e.svc.run(new Date('2026-12-01T10:00:00.000Z'));
  truncateSync(join(e.dir, 'docs', readdirSync(join(e.dir, 'docs'))[0] as string), 10);
  e.svc.run(new Date('2026-12-02T10:00:00.000Z'));
  assert.equal(verifyBackup(e.dir, listBackups(e.dir)[1] as string, loadBackupKey(e.data)).docs, 1);
  const p = (e.c.db.prepare('SELECT storage_path p FROM documents WHERE id = ?').get(id) as { p: string }).p;
  e.up(2); const p2 = (e.c.db.prepare('SELECT storage_path p FROM documents ORDER BY id DESC').get() as { p: string }).p;
  assert.notEqual(p, p2); rmSync(join(e.data, 'docs', p2));
  assert.throws(() => e.svc.run(), /Yedek alınamadı/);
  assert.ok(e.svc.status().error); assert.equal(listBackups(e.dir).length, 2);
  assert.equal(e.svc.tick(new Date('2027-01-05T00:00:00.000Z')), false); // düşmez
});

test('zamanlama: 24 saat, gelecekteki yedek sayılmaz, manifestsiz yedek yok sayılır; kilit', () => {
  const n = (s: string) => `yedek-${s.replace(/[:.]/g, '-')}.manifest`; const now = Date.parse('2026-12-10T12:00:00.000Z');
  assert.equal(backupDue([], now), true);
  assert.equal(backupDue([n('2026-12-10T00:00:00.000Z')], now), false);
  assert.equal(backupDue([n('2026-12-09T11:00:00.000Z')], now), true);
  assert.equal(backupDue([n('2030-01-01T00:00:00.000Z')], now), true);
  const e = env(); mkdirSync(join(e.dir, 'db'), { recursive: true }); writeFileSync(join(e.dir, 'db', 'yarim.enc'), 'x');
  assert.equal(e.svc.status().last, null);
  assert.equal(e.svc.tick(), true); assert.equal(e.svc.tick(), false);
  (e.svc as unknown as { running: boolean }).running = true;
  assert.throws(() => e.svc.run(), (x: any) => x.status === 409);
});

test('konum: veri klasörüyle iç içe (bağlantı üzerinden de) reddedilir; bozuk anahtarın üzerine yazılmaz', () => {
  const e = env();
  for (const bad of [e.data, join(e.data, 'y'), e.root]) assert.throws(() => assertBackupLocation(e.data, bad), /ayrı/);
  symlinkSync(e.data, join(e.root, 'baglanti')); assert.throws(() => assertBackupLocation(e.data, join(e.root, 'baglanti', 'y')), /ayrı/);
  writeFileSync(join(e.data, 'backup.key'), 'bozuk'); assert.throws(() => loadBackupKey(e.data), /bozuk/);
  assert.equal(readFileSync(join(e.data, 'backup.key'), 'utf8'), 'bozuk');
});

test('betikler: geri yükleme ve parola sıfırlama; sır çıktıya yazılmaz', () => {
  const e = env(); e.up(1); e.svc.run(); const code = recoveryCode(loadBackupKey(e.data)); const out = join(e.root, 'geri');
  const run = (f: string, args: string[], env2: Record<string, string>) => spawnSync(process.execPath, [join(import.meta.dirname, '..', 'scripts', f), ...args], { env: { ...process.env, ...env2 }, encoding: 'utf8' });
  assert.equal(run('geri-yukle.mjs', [e.dir, out], { KURTARMA_KODU: 'yanlis' }).status, 1);
  assert.equal(run('geri-yukle.mjs', [e.dir, '--yalniz-dogrula'], { KURTARMA_KODU: code }).status, 0);
  const r = run('geri-yukle.mjs', [e.dir, out], { KURTARMA_KODU: code }); assert.equal(r.status, 0, r.stderr); assert.ok(!(r.stdout + r.stderr).includes(code));
  const p = run('parola-sifirla.mjs', [out], { YENI_PAROLA: 'cok-gizli-yeni-1' }); assert.equal(p.status, 0, p.stderr); assert.ok(!(p.stdout + p.stderr).includes('cok-gizli'));
  const db = openDb(join(out, 'muhasebe.db')); assert.ok(login(db, 'a@test.example', 'cok-gizli-yeni-1', 'ip').token);
  assert.equal(run('parola-sifirla.mjs', [out], { YENI_PAROLA: 'kisa' }).status, 1);
});
