import { createHash } from 'node:crypto';
import type { DB } from '../db/db.ts';
import { AppError, nowIso, tx } from '../db/db.ts';
import { centsFromNumber, parseMoney } from '../core/money.ts';
import type { MoneyFormat } from '../core/money.ts';
import { isValidDate } from '../core/dates.ts';
import { TB_FIELDS, validateMapping } from '../import/mapping.ts';
import type { Mapping } from '../import/mapping.ts';
import type { Cell, Table } from '../import/table.ts';
import { appendAudit } from './audit.ts';
import { postEntry } from './ledger.ts';

export interface TbRow {
  rowNo: number;
  code: string;
  name: string;
  debit: number;
  credit: number;
  errors: string[];
}
export interface TbPreview {
  rows: TbRow[];
  totalDebit: number;
  totalCredit: number;
  difference: number;
  controlOk: boolean | null;
  errorCount: number;
  newAccounts: string[];
  warnings: string[];
  canApply: boolean;
}
export interface TbOptions {
  format: MoneyFormat;
  cutoffDate: string;
  controlTotalCents?: number | null;
}

const CODE_RE = /^[0-9A-Za-z][0-9A-Za-z.\-]{0,19}$/;

function money(c: Cell | undefined, fmt: MoneyFormat): { cents: number | null; err?: string } {
  if (!c || c.s === '') return { cents: null };
  const r = c.n !== undefined ? centsFromNumber(c.n) : parseMoney(c.s, fmt);
  return r.ok ? { cents: r.cents } : { cents: null, err: `"${c.s}": ${r.error}` };
}

export function previewOpening(db: DB, companyId: number, table: Table, mapping: Mapping<keyof typeof TB_FIELDS>, opt: TbOptions): TbPreview {
  const warnings = [...table.warnings];
  const hasDC = mapping.debit !== undefined && mapping.credit !== undefined;
  const hasNet = mapping.net !== undefined;
  if (!hasDC && !hasNet) throw new AppError(400, 'BAD_MAPPING', 'Borç+Alacak veya Net bakiye sütunları eşlenmeli');
  if (hasDC && hasNet) throw new AppError(400, 'BAD_MAPPING', 'Hem Borç/Alacak hem Net eşlenemez; birini seçin');
  if (!isValidDate(opt.cutoffDate)) throw new AppError(400, 'BAD_DATE', 'Açılış (kesim) tarihi geçersiz');
  const rows: TbRow[] = [];
  const seen = new Set<string>();
  let td = 0;
  let tc = 0;
  table.rows.forEach((row, idx) => {
    const errors: string[] = [];
    const code = (mapping.code === undefined ? '' : row[mapping.code]?.s ?? '').trim();
    const name = (mapping.name === undefined ? '' : row[mapping.name]?.s ?? '').trim();
    if (!CODE_RE.test(code)) errors.push('Hesap kodu geçersiz');
    else if (seen.has(code)) errors.push('Hesap kodu dosyada tekrarlanıyor (birleştirme yapılmaz)');
    seen.add(code);
    let d = 0;
    let c = 0;
    if (hasDC) {
      const dm = money(mapping.debit === undefined ? undefined : row[mapping.debit], opt.format);
      const cm = money(mapping.credit === undefined ? undefined : row[mapping.credit], opt.format);
      if (dm.err) errors.push(`Borç ${dm.err}`);
      if (cm.err) errors.push(`Alacak ${cm.err}`);
      d = dm.cents ?? 0;
      c = cm.cents ?? 0;
      if (d < 0 || c < 0) errors.push('Negatif tutar (Net sütununu kullanın)');
      if (d > 0 && c > 0) errors.push('Aynı satırda hem borç hem alacak (net bakiyeye çevirin)');
    } else {
      const nm = money(mapping.net === undefined ? undefined : row[mapping.net], opt.format);
      if (nm.err) errors.push(`Net ${nm.err}`);
      const n = nm.cents ?? 0;
      if (n >= 0) d = n;
      else c = -n;
    }
    if (errors.length === 0 && d === 0 && c === 0) {
      warnings.push(`Satır ${idx + 2} (${code}): sıfır bakiye atlandı`);
    } else if (errors.length === 0) {
      td += d;
      tc += c;
    }
    rows.push({ rowNo: idx + 2, code, name, debit: d, credit: c, errors });
  });
  const errorCount = rows.filter((r) => r.errors.length).length;
  const existing = new Set((db.prepare('SELECT code FROM accounts WHERE company_id = ?').all(companyId) as Array<{ code: string }>).map((a) => a.code));
  const newAccounts = rows.filter((r) => r.errors.length === 0 && (r.debit > 0 || r.credit > 0) && !existing.has(r.code)).map((r) => r.code);
  const controlOk = opt.controlTotalCents === undefined || opt.controlTotalCents === null ? null : opt.controlTotalCents === td && opt.controlTotalCents === tc;
  const hasOpening = db.prepare("SELECT 1 FROM journal_entries WHERE company_id = ? AND source_type = 'opening'").get(companyId);
  if (hasOpening) warnings.push('Bu firmada zaten açılış fişi var; ikinci açılış uygulanamaz');
  // Fiş numaraları kronolojik kalsın: açılış, firmadaki İLK fiş olmalı (V2: yeniden numaralandırmasız geçiş akışı)
  const hasOther = db.prepare("SELECT 1 FROM journal_entries WHERE company_id = ? AND source_type <> 'opening'").get(companyId);
  if (hasOther) warnings.push('Firmada başka fişler var; açılış mizanı yalnız ilk fişten önce içe aktarılabilir');
  const canApply = errorCount === 0 && td === tc && td > 0 && controlOk !== false && !hasOpening && !hasOther;
  return { rows, totalDebit: td, totalCredit: tc, difference: td - tc, controlOk, errorCount, newAccounts, warnings, canApply };
}

export function applyOpening(
  db: DB, userId: number, companyId: number, table: Table, mappingRaw: unknown, opt: TbOptions, filename: string, fileBuf: Buffer,
): { entryNo: number; accountsCreated: number; total: number } {
  let mapping: Mapping<keyof typeof TB_FIELDS>;
  try {
    mapping = validateMapping(mappingRaw, TB_FIELDS, table.headers.length);
  } catch (e) {
    throw new AppError(400, 'BAD_MAPPING', (e as Error).message);
  }
  return tx(db, () => {
    const co = db.prepare('SELECT id FROM companies WHERE id = ? AND deleted_at IS NULL').get(companyId);
    if (!co) throw new AppError(404, 'NOT_FOUND', 'Firma bulunamadı');
    const p = previewOpening(db, companyId, table, mapping, opt);
    if (!p.canApply) {
      throw new AppError(422, 'CANNOT_APPLY', p.difference !== 0 ? `Mizan dengesiz: borç ${p.totalDebit} ≠ alacak ${p.totalCredit}` : 'Mizan uygulanamaz (hata, kontrol toplamı veya mevcut açılış)', {
        errorCount: p.errorCount, difference: p.difference, controlOk: p.controlOk,
      });
    }
    let created = 0;
    const lines = [] as Array<{ accountId: number; debitCents: number; creditCents: number; memo: string }>;
    for (const r of p.rows) {
      if (r.debit === 0 && r.credit === 0) continue;
      let acc = db.prepare('SELECT id FROM accounts WHERE company_id = ? AND code = ?').get(companyId, r.code) as { id: number } | undefined;
      if (!acc) {
        const ins = db.prepare('INSERT INTO accounts (company_id, code, name, type, source) VALUES (?,?,?,?,?)').run(companyId, r.code, r.name || `Hesap ${r.code}`, 'unclassified', 'import');
        acc = { id: Number(ins.lastInsertRowid) };
        created++;
      }
      lines.push({ accountId: acc.id, debitCents: r.debit, creditCents: r.credit, memo: 'Açılış bakiyesi' });
    }
    const e = postEntry(db, { companyId, date: opt.cutoffDate, description: 'Açılış bakiyeleri (mizan içe aktarma)', sourceType: 'opening', userId, lines });
    const hash = createHash('sha256').update(fileBuf).digest('hex');
    db.prepare('INSERT INTO import_batches (kind, filename, file_sha256, row_count, created_by, created_at) VALUES (?,?,?,?,?,?)').run(
      'opening', filename.slice(0, 200), hash, p.rows.length, userId, nowIso(),
    );
    appendAudit(db, companyId, 'OPENING_IMPORTED', { by: userId, fileSha256: hash, total: p.totalDebit, cutoff: opt.cutoffDate });
    return { entryNo: e.entryNo, accountsCreated: created, total: p.totalDebit };
  });
}
