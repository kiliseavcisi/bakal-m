import { createHash } from 'node:crypto';
import type { DB } from '../db/db.ts';
import { nowIso } from '../db/db.ts';

export function canonicalJson(v: unknown): string {
  if (v === null || typeof v !== 'object') return JSON.stringify(v) ?? 'null';
  if (Array.isArray(v)) return `[${v.map(canonicalJson).join(',')}]`;
  const o = v as Record<string, unknown>;
  return `{${Object.keys(o)
    .sort()
    .filter((k) => o[k] !== undefined)
    .map((k) => `${JSON.stringify(k)}:${canonicalJson(o[k])}`)
    .join(',')}}`;
}

function hashOf(prev: string, companyId: number, seq: number, type: string, payload: string, at: string): string {
  return createHash('sha256').update(`${prev}|${companyId}|${seq}|${type}|${payload}|${at}`).digest('hex');
}

/** Çağıran transaction içinde olmalı (iş değişikliğiyle aynı atomik birim). */
export function appendAudit(db: DB, companyId: number, type: string, payload: unknown): void {
  const last = db.prepare('SELECT seq, hash FROM audit_events WHERE company_id = ? ORDER BY seq DESC LIMIT 1').get(companyId) as
    | { seq: number; hash: string }
    | undefined;
  const seq = (last?.seq ?? 0) + 1;
  const prev = last?.hash ?? 'GENESIS';
  const at = nowIso();
  const body = canonicalJson(payload);
  db.prepare('INSERT INTO audit_events (company_id, seq, type, payload, prev_hash, hash, created_at) VALUES (?,?,?,?,?,?,?)').run(
    companyId, seq, type, body, prev, hashOf(prev, companyId, seq, type, body, at), at,
  );
}

export function verifyAuditChain(db: DB, companyId: number): { ok: boolean; events: number; brokenAt?: number } {
  const rows = db.prepare('SELECT seq, type, payload, prev_hash, hash, created_at FROM audit_events WHERE company_id = ? ORDER BY seq').all(companyId) as Array<{
    seq: number; type: string; payload: string; prev_hash: string; hash: string; created_at: string;
  }>;
  let prev = 'GENESIS';
  let expectSeq = 1;
  for (const r of rows) {
    if (r.seq !== expectSeq || r.prev_hash !== prev || hashOf(prev, companyId, r.seq, r.type, r.payload, r.created_at) !== r.hash) {
      return { ok: false, events: rows.length, brokenAt: r.seq };
    }
    prev = r.hash;
    expectSeq++;
  }
  return { ok: true, events: rows.length };
}
