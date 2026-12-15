import { mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { openDb } from '../src/db/db.ts';
import type { DB } from '../src/db/db.ts';
import { createUser } from '../src/services/auth.ts';
import { createCompany } from '../src/services/companies.ts';

export interface Ctx {
  db: DB;
  dir: string;
  userId: number;
  secret: Buffer;
}
export function setup(): Ctx {
  const db = openDb(':memory:');
  const dir = mkdtempSync(join(tmpdir(), 'muh-'));
  const userId = createUser(db, 'a@test.example', 'Test', 'parola-123456');
  return { db, dir, userId, secret: Buffer.from('test-secret-test-secret-test-secret') };
}
export function mkCompany(c: Ctx, name: string, taxId = ''): number {
  return createCompany(c.db, c.userId, { name, taxId, vat: true, address: '', email: '', phone: '' });
}
export const JPEG = Buffer.concat([Buffer.from([0xff, 0xd8, 0xff, 0xe0]), Buffer.from('fake-jpeg-body-1')]);
export function jpeg(n: number): Buffer {
  return Buffer.concat([Buffer.from([0xff, 0xd8, 0xff, 0xe0]), Buffer.from(`fake-jpeg-body-${n}`)]);
}

let n = 0;
export function mkSession(c: Ctx, companyId: number): number {
  n++;
  const r = c.db.prepare("INSERT INTO sessions (token_hash, kind, company_id, label, created_at, expires_at) VALUES (?,?,?,?,?,?)").run(`h${n}-${companyId}-${Math.random()}`, 'device', companyId, 't', new Date().toISOString(), '2999-01-01T00:00:00.000Z');
  return Number(r.lastInsertRowid);
}
