// Sunum tohum verisi (DEMO_SEED=1, yalnız İLK KURULUMDA). Tamamı SAHTE veri; gerçek kişi/firma yok.
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import type { DB } from './db/db.ts';
import { readTable } from './import/table.ts';
import { autoMap, COMPANY_FIELDS, TB_FIELDS } from './import/mapping.ts';
import { applyCompanyImport, listCompanies } from './services/companies.ts';
import { applyOpening } from './services/opening.ts';
import { createInvite, redeemInvite, revokeDevice } from './services/auth.ts';
import { uploadDocument } from './services/documents.ts';
import { approveInvoice } from './services/invoices.ts';
import { createSale } from './services/sales.ts';
import { createRequest } from './services/requests.ts';
import { todayLocalDate, addMonths } from './core/dates.ts';
import { findBankHeader } from './core/bank.ts';
import { BANK_FIELDS } from './import/mapping.ts';
import { importBank, previewBank } from './services/bank.ts';
import { previewPayroll, postPayroll, saveEmployee } from './services/payroll.ts';

export interface SeedResult { companies: number; opening: boolean; approvedInvoice: boolean; pendingDocument: boolean; request: boolean; warnings: string[] }

/** Idempotent: firma varsa hiçbir şey yapmaz. Adım hatası sunucuyu düşürmez, uyarıya yazılır (güvenli taraf). */
export async function seedDemo(db: DB, dataDir: string, secret: Buffer, userId: number, samplesDir: string): Promise<SeedResult> {
  const res: SeedResult = { companies: 0, opening: false, approvedInvoice: false, pendingDocument: false, request: false, warnings: [] };
  if (listCompanies(db).length > 0) { res.warnings.push('Firma zaten var; tohum atlandı'); return res; }
  const step = async (name: string, fn: () => Promise<void> | void): Promise<boolean> => {
    try { await fn(); return true; } catch (e) { res.warnings.push(`${name}: ${(e as Error).message}`); return false; }
  };

  const csv = readFileSync(join(samplesDir, 'musteriler.csv'));
  const ok1 = await step('Firmalar', async () => {
    const t = await readTable(csv, 'musteriler.csv');
    const r = applyCompanyImport(db, userId, t, autoMap(t.headers, COMPANY_FIELDS).mapping, 'musteriler.csv', csv, 3);
    res.companies = r.created;
  });
  if (!ok1 || res.companies === 0) return res;
  const co = (listCompanies(db).find((c) => String(c.name).includes('Pëllumbi')) ?? listCompanies(db)[0]) as { id: number };

  res.opening = await step('Açılış mizanı', async () => {
    const buf = readFileSync(join(samplesDir, 'mizan.csv'));
    const t = await readTable(buf, 'mizan.csv');
    applyOpening(db, userId, co.id, t, autoMap(t.headers, TB_FIELDS).mapping, { format: 'eu', cutoffDate: '2026-01-01' }, 'mizan.csv', buf);
  });

  // Telefon tarafı gibi yükle: davet → cihaz oturumu → yükleme → oturumu iptal (gizli açık kimlik bırakma)
  let sessionId = 0;
  await step('Cihaz oturumu', () => {
    const inv = createInvite(db, secret, userId, co.id, 'tohum');
    redeemInvite(db, secret, inv.code, 'Tohum telefonu', 'seed');
    sessionId = (db.prepare("SELECT id FROM sessions WHERE kind = 'device' AND company_id = ? ORDER BY id DESC LIMIT 1").get(co.id) as { id: number }).id;
  });
  if (sessionId > 0) {
    const png = readFileSync(join(samplesDir, 'fatura-ornek.png'));
    const jpg = readFileSync(join(samplesDir, 'fatura-ornek-bulanik.jpg'));
    res.approvedInvoice = await step('Onaylı fatura', () => {
      const d = uploadDocument(db, dataDir, co.id, sessionId, png, null);
      const date = ['2026-12-12', todayLocalDate()].sort()[0] as string; // gelecek tarih engeli: saat geride ise bugüne çek
      approveInvoice(db, userId, co.id, {
        documentId: d.documentId, supplierName: 'Pëllumbi Food Sh.p.k.', supplierTaxId: '811234567', invoiceNo: 'PF-2026-0457', date,
        lines: [{ description: 'Mish viçi, vaj ulliri, perime', netCents: 44000, vatPercent: 18 }], statedVatCents: 7920, statedTotalCents: 51920,
        expenseAccountCode: '5010', vatTreatment: 'deductible',
      });
    });
    // Bu iki belge ONAYLANMAZ (sunumda canlı): (1) yeni fatura → OCR → onay; (2) ilk faturanın bulanık fotoğrafı → OCR → "mükerrer" engeli
    res.pendingDocument = await step('Bekleyen belgeler', () => {
      uploadDocument(db, dataDir, co.id, sessionId, readFileSync(join(samplesDir, 'fatura-ornek-2.jpg')), null);
      uploadDocument(db, dataDir, co.id, sessionId, jpg, null);
    });
    await step('Oturumu iptal', () => { revokeDevice(db, userId, sessionId); });
  }
  await step('Satış', () => {
    const t = todayLocalDate(); const d = (x: string): string => (x < t ? x : t);
    const z = (no: string, date: string, a18: number, a8: number): void => { createSale(db, userId, co.id, { kind: 'daily', customerName: '', customerTaxId: '', docNo: no, date: d(date), priceMode: 'gross', paidAccountCode: '1010', lines: [{ description: 'Restoran', amountCents: a18, vatPercent: 18 }, { description: 'Su, süt, ekmek', amountCents: a8, vatPercent: 8 }] }, t); };
    z('Z-0341', '2026-12-11', 118_000, 10_800); z('Z-0342', '2026-12-12', 141_600, 16_200);
  });
  res.request = await step('Talep', () => {
    createRequest(db, userId, co.id, 'Aralık enerji faturaları', 'Lütfen Aralık ayına ait elektrik ve su faturalarının fotoğrafını yükleyin.', '2027-01-10');
  });
  await step('Çalışanlar ve bordro', () => {
    const p = addMonths(todayLocalDate().slice(0, 7), -1);
    for (const [firstName, lastName, personalNo, birthDate, grossCents] of [['Arta', 'Demo', '1000000001', '1990-05-05', 100000], ['Blerim', 'Demo', '1000000002', '1985-02-11', 65000], ['Drita', 'Demo', '1000000003', '1998-09-23', 50000]] as const)
      saveEmployee(db, userId, co.id, null, { firstName, lastName, personalNo, birthDate, startDate: '2026-01-05', endDate: null, grossCents, weeklyHours: 40, primary: true, pension: true, taxable: true });
    const v = previewPayroll(db, co.id, p, []);
    postPayroll(db, userId, co.id, p, v.lines.map((l) => ({ employeeId: l.employeeId })), v.totals.net, false);
  });
  const today = todayLocalDate(); const upTo = (x: string): string => (x < today ? x : today);
  await step('Demirbaş', () => {
    approveInvoice(db, userId, co.id, { documentId: null, supplierName: 'Teknika Demo Sh.p.k.', supplierTaxId: '811111119', invoiceNo: 'TD-118', date: upTo('2026-12-08'), lines: [{ description: 'Endüstriyel fırın', netCents: 240_000, vatPercent: 18 }], statedVatCents: 43_200, statedTotalCents: 283_200, expenseAccountCode: '1520', vatTreatment: 'deductible' });
  });
  await step('Banka ekstresi', async () => {
    const buf = readFileSync(join(samplesDir, 'banka-ekstresi.csv')); const f = findBankHeader(await readTable(buf, 'banka-ekstresi.csv', true)); const map = autoMap(f.table.headers, BANK_FIELDS).mapping;
    const p = previewBank(db, co.id, '1020', f.table, f.offset, map, 'eu', today); if (p.errors.length) throw new Error(p.errors[0]);
    importBank(db, userId, co.id, '1020', f.table, f.offset, map, 'eu', 'banka-ekstresi.csv', buf, { expectedNew: p.fresh, acknowledgeGap: false }, today);
  });
  return res;
}
