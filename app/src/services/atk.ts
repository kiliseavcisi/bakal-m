// ATK (EDI) dosyaları: hazırla, denetle, muhasebeci onaylasın (docs/BORDRO_MUKELLEF_ATK_V3.md §2D-2E).
// ATK'ya bağlanmaz: beyan için yazılımlara açık resmî bağlantı yok. Gönderim, masaüstünde yardımlı pencereyle ya da elle (docs/SATIS_VE_ATK_V5.md §2D).
import { createHash } from 'node:crypto';
import ExcelJS from 'exceljs';
import type { DB } from '../db/db.ts';
import { AppError, nowIso, tx } from '../db/db.ts';
import { addMonths, filingDue, isValidDate, todayLocalDate } from '../core/dates.ts';
import { formatCents } from '../core/money.ts';
import { lastDayOf } from '../core/payroll.ts';
import { zipUncompressedSize } from '../import/table.ts';
import { appendAudit, canonicalJson } from './audit.ts';
import { checkUserPassword } from './auth.ts';
import { vatReturn } from './closing.ts';
import { getPayroll } from './payroll.ts';
import { vatPurchaseBook } from './reports.ts';
import { salesBook } from './sales.ts';

export type FilingKind = 'payroll' | 'purchases' | 'sales' | 'vat';
export const FILING_KINDS: readonly FilingKind[] = ['payroll', 'purchases', 'sales', 'vat'];
type Row = { text: string[]; amounts: Record<string, number>; flags?: string[] }; // tutarlar cent
export interface Prepared { kind: FilingKind; period: string; due: string; rows: Row[]; totals: Record<string, number>; errors: string[]; warnings: string[]; hash: string }

// Sütun sırası ATK kılavuzlarındaki gibi; Mostra yüklüyse sıra oradan okunur.
const BUY = ['31', '32', '33', '34', '35', '37', '39', '41', '43', '45', '47', '49', '51', '53', '55', '57', '59', '61', '63', '65', 'K1', 'K2', '67'];
const SELL = ['9', '10a', '10b', '10c', '10', '11', '12', '16', '20', '24', '28', 'K1', '14', '18', '22', '26', 'K2', '30'];
const TEXT_HEAD = { purchases: ['Data', 'Numri i faturës', 'Emri i shitësit', 'NUI/NF/NP', 'Numri i TVSH-së i shitësit'], sales: ['Data', 'Numri i faturës', 'Emri i blerësit', 'NUI/NF', 'Numri i TVSH-së i blerësit'] };
const PAY_HEAD = ['Emri', 'Mbiemri', 'Numri individual i punëtorit', 'Bruto Paga per muaj', 'Kontributi Pensional i te punësuarit', 'Kontributi Pensional i punëdhënësit', 'Kontributi suplementar i të punësuarit', 'Kontributi suplementar i punëdhënësit', 'Punë Primare', 'Përfshihen Kontributet'];

const idOk = (s: string, person: boolean): boolean => /^(81\d{7}|6\d{8})$/.test(s) || (person && /^[12]\d{9}$/.test(s));
const dmy = (d: string): string => d.split('-').reverse().join('.');

export function prepareFiling(db: DB, companyId: number, kind: FilingKind, period: string, today = todayLocalDate()): Prepared {
  if (!FILING_KINDS.includes(kind)) throw new AppError(400, 'BAD_INPUT', 'Dosya türü geçersiz');
  if (!/^\d{4}-(0[1-9]|1[0-2])$/.test(period)) throw new AppError(400, 'BAD_PERIOD', 'Dönem YYYY-AA olmalı');
  const co = db.prepare('SELECT vat_registered AS vat, tax_id AS taxId FROM companies WHERE id = ? AND deleted_at IS NULL').get(companyId) as { vat: number; taxId: string } | undefined;
  if (!co) throw new AppError(404, 'NOT_FOUND', 'Firma bulunamadı');
  const errors: string[] = [], warnings: string[] = [], rows: Row[] = [];
  if (!co.taxId) errors.push('Firmanın vergi/NUI numarası yazılı değil');
  if (kind !== 'payroll' && !co.vat) throw new AppError(422, 'NOT_VAT_REGISTERED', 'Firma KDV mükellefi değil; üç aylık defter bu sürümde hazırlanmıyor');
  if (period >= today.slice(0, 7)) warnings.push('Ay henüz bitmedi; sonradan girilecek kayıtlar dosyada olmaz');
  if (kind === 'payroll') {
    const p = getPayroll(db, companyId, period);
    if (!p) errors.push('Bu ayın bordrosu kayıtlı değil');
    for (const l of p?.lines ?? []) {
      if (!l.taxable) warnings.push(`${l.firstName} ${l.lastName} vergiden muaf işaretli; 10 sütunlu dosyada muafiyet sütunu yok, EDI ekranında kontrol edin`);
      if (l.pension && l.employerPension * 20 !== l.gross && Math.abs(l.employerPension - Math.round(l.gross / 20)) > 1) warnings.push(`${l.firstName} ${l.lastName}: işveren payı asgari ücretten hesaplandı`);
      rows.push({ text: [l.firstName, l.lastName, l.personalNo], amounts: { d: l.gross, e: l.employeePension, f: l.employerPension, g: 0, h: 0 }, flags: [l.primary ? 'PO' : 'JO', l.pension ? 'PO' : 'JO'] });
    }
  } else {
    const v = vatReturn(db, companyId, period);
    const waiting = (db.prepare(`SELECT COUNT(*) AS n FROM documents d WHERE d.company_id = ? AND (SELECT status FROM document_events e WHERE e.document_id = d.id ORDER BY e.id DESC LIMIT 1) = 'INCELEMEDE'`).get(companyId) as { n: number }).n;
    if (waiting) errors.push(`${waiting} belge onay bekliyor`);
    if (v.undecided) errors.push(`${v.undecided} faturanın KDV kararı verilmedi`);
    if (v.manualVatEntries) errors.push(`KDV hesaplarına dokunan ${v.manualVatEntries} elle fiş var; dosyaya girmez`);
    if (v.exemptReturns) errors.push('KDV\'siz satış iadesi var; kutusu programda belirli değil');
    if (kind !== 'purchases' && v.salesCount === 0 && !v.noSales) errors.push('Satış girilmedi ve "bu ay satış yok" işaretlenmedi');
    if (kind === 'vat') {
      if (v.carry && v.carry.in > 0 && !v.carry.firm) warnings.push(`Önceki aydan devreden ${formatCents(v.carry.in)} € kesin değil: önceki aylardan kilitlenmemiş ya da KDV kararı verilmemiş olan var`);
      for (const [side, box] of [['Shitjet', v.sales], ['Blerjet', v.purchases]] as const) for (const [k, a] of Object.entries(box)) rows.push({ text: [side, `[${k}]`], amounts: { a } });
      rows.push({ text: ['Rezultati', '30 - 67'], amounts: { a: v.payable } });
      const c = v.carry; if (c) for (const [k, a] of [['68', c.in], ['69', c.left], ['70', c.refund], ['71', c.out], ['72', c.pay]] as const) rows.push({ text: ['Barazimi', `[${k}]`], amounts: { a } });
    } else {
      const share = (r: { treatment: string }, b: number): number => (r.treatment === 'deductible' ? b : r.treatment === 'car50' ? Math.sign(b) * Math.floor(Math.abs(b) / 2) : 0);
      const add = (date: string, no: string, name: string, id: string, amounts: Record<string, number>, person: boolean, code = false): void => {
        const t = id.replace(/\s/g, '');
        if (!code && t === '' && kind === 'sales') warnings.push(`${name || no}: alıcının vergi numarası yok`);
        else if (!code && !idOk(t, person)) errors.push(`${name || 'Adsız'} (${no || 'no yok'}): vergi numarası ${t ? 'geçersiz' : 'yok'}`);
        if (no.trim() === '') errors.push(`${name || dmy(date)}: fatura numarası yok`);
        const a = Object.fromEntries(Object.entries(amounts).filter(([, x]) => x !== 0));
        if (Object.values(a).some((x) => x < 0)) errors.push(`${name} (${no}): eksi tutar`);
        rows.push({ text: [dmy(date), no.trim(), name.trim(), t, ''], amounts: a });
      };
      const buys = vatPurchaseBook(db, companyId, period).rows;
      const sales = salesBook(db, companyId, period);
      if (kind === 'purchases') {
        for (const r of buys) if (!r.credit) { const no = r.base18 - share(r, r.base18) + r.base8 - share(r, r.base8), a = share(r, r.base18), b = share(r, r.base8); add(r.date, r.invoiceNo, r.supplier, r.supplierTaxId, r.asset ? { 32: r.base0, 34: no, 47: a, 49: b } : { 31: r.base0, 33: no, 43: a, 45: b }, true); }
          else if (r.base0 || r.treatment !== 'deductible') errors.push(`${r.supplier} (${r.invoiceNo}): indirilmeyen veya KDV'siz alış iadesinin kutusu belirli değil`);
        const ret = db.prepare(`SELECT s.sale_date AS d, s.doc_no AS no, s.customer_name AS n, s.customer_tax_id AS t, -COALESCE(SUM(CASE l.vat_percent WHEN 18 THEN l.net_cents END),0) AS a, -COALESCE(SUM(CASE l.vat_percent WHEN 8 THEN l.net_cents END),0) AS b FROM sales s JOIN sale_lines l ON l.sale_id = s.id
          WHERE s.company_id = ? AND s.period = ? AND s.kind = 'credit_note' AND NOT EXISTS (SELECT 1 FROM journal_entries rv WHERE rv.reverses_entry_id = s.entry_id) GROUP BY s.id ORDER BY s.sale_date, s.id`).all(companyId, period) as Array<{ d: string; no: string; n: string; t: string; a: number; b: number }>;
        for (const r of ret) add(r.d, r.no, r.n, r.t, { 53: r.a, 55: r.b }, true);
      } else {
        for (const r of sales.rows) { const code = /^[1-7]$/.test(r.buyerId); add(r.date, r.no, r.customer || (r.buyerId === '1' ? 'Shitjet ditore (PEF)' : ''), r.buyerId, r.box, false, code); }
        for (const r of buys) if (r.credit) add(r.date, r.invoiceNo, r.supplier, r.supplierTaxId, { 16: -share(r, r.base18), 18: -share(r, r.base8) }, false);
      }
      for (const r of rows) {
        const g = (k: string): number => r.amounts[k] ?? 0;
        const [k1, k2] = kind === 'purchases' ? [g('43') + g('47') + g('53'), g('45') + g('49') + g('55')] : [g('12') + g('16'), g('14') + g('18')];
        r.amounts.K1 = Math.round((k1 * 18) / 100); r.amounts.K2 = Math.round((k2 * 8) / 100);
        r.amounts[kind === 'purchases' ? '67' : '30'] = r.amounts.K1 + r.amounts.K2;
        if (kind === 'sales') r.amounts['10'] = g('10a') + g('10b') + g('10c');
      }
      if (rows.length === 0) { rows.push({ text: [dmy(lastDayOf(period)), '0', '0', '0', ''], amounts: {} }); warnings.push('Hareketsiz ay: ATK kılavuzundaki "0" kodlu tek satır yazıldı'); }
    }
  }
  const totals: Record<string, number> = {};
  if (kind === 'vat') totals.payable = rows.find((r) => r.text[1] === '[72]')?.amounts.a ?? rows.at(-1)?.amounts.a ?? 0;
  else for (const r of rows) for (const [k, a] of Object.entries(r.amounts)) totals[k] = (totals[k] ?? 0) + a;
  const hash = createHash('sha256').update(canonicalJson({ companyId, taxId: co.taxId, kind, period, rows })).digest('hex');
  return { kind, period, due: kind === 'payroll' ? `${addMonths(period, 1)}-15` : filingDue(period, true), rows, totals, errors: [...new Set(errors)], warnings: [...new Set(warnings)], hash };
}

// ---- Excel ----
const plain = (v: unknown): string => {
  if (v === null || v === undefined) return '';
  if (typeof v === 'object') { const o = v as { richText?: Array<{ text: string }>; text?: unknown; result?: unknown }; return o.richText ? o.richText.map((x) => x.text).join('') : plain(o.text ?? o.result ?? ''); }
  return String(v);
};
const norm = (v: unknown): string => plain(v).toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/\s+/g, ' ').trim();
const boxOf = (v: unknown): string => norm(v).replace(/[[\]()\s]/g, '').toUpperCase().replace(/^(10)([ABC])$/, (_, a: string, b: string) => a + b.toLowerCase());

interface Layout { first: number; text: number[]; box: Map<string, number> }
/** Mostra'daki sütunları kutu numarası veya başlıktan bulur; bir tanesi bile eksik/iki kez ise null (tahmin yok). */
export function findLayout(ws: ExcelJS.Worksheet, kind: 'payroll' | 'purchases' | 'sales'): Layout | null {
  const cols = Math.min(ws.columnCount, 60);
  const cells = (r: number, f: (v: unknown) => string): string[] => Array.from({ length: cols }, (_, c) => f(ws.getCell(r, c + 1).value));
  for (let r = 1; r <= Math.min(ws.rowCount, 20); r++) {
    if (kind === 'payroll') {
      const h = cells(r, norm);
      const at = (re: RegExp, not?: RegExp): number => { const m = h.flatMap((x, i) => (re.test(x) && !not?.test(x) ? [i + 1] : [])); return m.length === 1 ? (m[0] as number) : 0; };
      const emp = /punedhenes/;
      const text = [at(/^emri/), at(/^mbiemri/), at(/numri (individual|personal)/)];
      const box = new Map([['d', at(/bruto/)], ['e', at(/kontributi pensional/, emp)], ['f', at(/kontributi pensional.*punedhenes/)], ['g', at(/suplementar/, emp)], ['h', at(/suplementar.*punedhenes/)], ['i', at(/primar/)], ['j', at(/perfshihen kontribut/)]]);
      const all = [...text, ...box.values()];
      if (all.every((x) => x > 0) && new Set(all).size === all.length) return { first: r + 1, text, box };
      continue;
    }
    const want = kind === 'purchases' ? BUY : SELL; const b = cells(r, boxOf);
    const box = new Map(want.map((k) => [k, b.filter((x) => x === k.toUpperCase() || x === k).length === 1 ? b.findIndex((x) => x === k.toUpperCase() || x === k) + 1 : 0]));
    if ([...box.values()].some((x) => x === 0)) continue;
    const firstBox = Math.min(...box.values());
    const text: number[] = [];
    for (const re of [/^data/, /numri i (fatures|fatur)|nr\.? ?i? fatur/, /emri/, /nui|unik|fiskal/, /tvsh/]) {
      const hit = new Set<number>();
      for (let k = 1; k < r; k++) for (let c = 1; c < firstBox; c++) if (!text.includes(c) && re.test(norm(ws.getCell(k, c).value))) hit.add(c);
      if (hit.size !== 1) return null;
      text.push([...hit][0] as number);
    }
    return { first: r + 1, text, box };
  }
  return null;
}
async function load(buf: Buffer): Promise<ExcelJS.Workbook> {
  if (buf.length > 5 * 1024 * 1024 || zipUncompressedSize(buf) > 60 * 1024 * 1024) throw new AppError(413, 'TOO_BIG', 'Excel dosyası çok büyük');
  const wb = new ExcelJS.Workbook();
  try { await wb.xlsx.load(buf as unknown as ArrayBuffer); } catch { throw new AppError(400, 'BAD_FILE', 'Excel dosyası açılamadı'); }
  return wb;
}
export async function saveTemplate(db: DB, userId: number, kind: string, buf: Buffer): Promise<void> {
  if (kind !== 'payroll' && kind !== 'purchases' && kind !== 'sales') throw new AppError(400, 'BAD_INPUT', 'Şablon türü geçersiz');
  const wb = await load(buf);
  if (!wb.worksheets.some((w) => findLayout(w, kind))) throw new AppError(422, 'UNKNOWN_TEMPLATE', 'Bu dosya ATK örnek dosyası (Mostra) olarak tanınmadı. Kaydedilmedi.');
  db.prepare('INSERT INTO atk_templates (kind, data, sha256, created_by, created_at) VALUES (?,?,?,?,?) ON CONFLICT(kind) DO UPDATE SET data = excluded.data, sha256 = excluded.sha256, created_by = excluded.created_by, created_at = excluded.created_at')
    .run(kind, buf, createHash('sha256').update(buf).digest('hex'), userId, nowIso());
}
export const listTemplates = (db: DB): unknown[] => db.prepare('SELECT kind, created_at AS createdAt FROM atk_templates').all();

export async function buildXlsx(db: DB, p: Prepared): Promise<{ buf: Buffer; fromTemplate: boolean }> {
  const tpl = db.prepare('SELECT data FROM atk_templates WHERE kind = ?').get(p.kind) as { data: Uint8Array } | undefined;
  let wb = new ExcelJS.Workbook(), ws: ExcelJS.Worksheet, lay: Layout;
  if (tpl) {
    wb = await load(Buffer.from(tpl.data));
    const hit = wb.worksheets.map((w) => ({ w, l: findLayout(w, p.kind as 'sales') })).find((x) => x.l);
    if (!hit?.l) throw new AppError(422, 'UNKNOWN_TEMPLATE', 'Kayıtlı ATK örnek dosyası okunamadı; yeniden yükleyin');
    ws = hit.w; lay = hit.l;
    const used = [...lay.text, ...lay.box.values()];
    for (let r = lay.first; r <= ws.rowCount; r++) for (const c of used) ws.getCell(r, c).value = null; // örnek satırlar dosyada kalmasın
  } else {
    ws = wb.addWorksheet(p.kind === 'payroll' ? 'Pagat' : p.kind === 'purchases' ? 'Libri i Blerjes' : p.kind === 'sales' ? 'Libri i Shitjes' : 'TVSH');
    if (p.kind === 'payroll') { ws.addRow(PAY_HEAD); lay = { first: 2, text: [1, 2, 3], box: new Map(['d', 'e', 'f', 'g', 'h', 'i', 'j'].map((k, i) => [k, i + 4])) }; }
    else if (p.kind === 'vat') { ws.addRow(['Pjesa', 'Kutia', 'Shuma (€)']); lay = { first: 2, text: [1, 2], box: new Map([['a', 3]]) }; }
    else { const b = p.kind === 'purchases' ? BUY : SELL; ws.addRow([...TEXT_HEAD[p.kind], ...b.map((k) => `[${k}]`)]); lay = { first: 2, text: [1, 2, 3, 4, 5], box: new Map(b.map((k, i) => [k, i + 6])) }; }
    ws.getRow(1).font = { bold: true }; ws.columns.forEach((c) => { c.width = 16; });
  }
  p.rows.forEach((r, i) => {
    const n = lay.first + i;
    r.text.forEach((t, k) => { const c = ws.getCell(n, lay.text[k] as number); c.numFmt = '@'; c.value = t === '' ? null : t; }); // metin hücresi: "=..." formül olmaz
    for (const [k, a] of Object.entries(r.amounts)) { const c = ws.getCell(n, lay.box.get(k) as number); c.numFmt = '0.00'; c.value = a / 100; }
    r.flags?.forEach((f, k) => { ws.getCell(n, lay.box.get(k === 0 ? 'i' : 'j') as number).value = f; });
  });
  return { buf: Buffer.from(await wb.xlsx.writeBuffer()), fromTemplate: tpl !== undefined };
}

/** Son onay. Parola yanlışsa, denetim hatası varsa veya ekrandaki veri değiştiyse kayıt yazılmaz. */
export async function approveFiling(db: DB, userId: number, companyId: number, kind: FilingKind, period: string, expectedHash: string, password: string, today = todayLocalDate()): Promise<{ id: number; correction: boolean }> {
  checkUserPassword(db, userId, password);
  const p = prepareFiling(db, companyId, kind, period, today);
  if (p.errors.length) throw new AppError(422, 'NOT_READY', `Önce şunları düzeltin: ${p.errors.slice(0, 5).join('; ')}`);
  if (p.hash !== expectedHash) throw new AppError(409, 'CHANGED', 'Kayıtlar siz bakarken değişti. Sayfayı yenileyip yeniden kontrol edin.');
  const x = await buildXlsx(db, p);
  return tx(db, () => {
    if (prepareFiling(db, companyId, kind, period, today).hash !== p.hash) throw new AppError(409, 'CHANGED', 'Kayıtlar siz bakarken değişti. Sayfayı yenileyip yeniden kontrol edin.');
    const last = db.prepare('SELECT data_hash AS h, file_sha256 AS f, from_template AS t FROM filings WHERE company_id = ? AND kind = ? AND period = ? ORDER BY id DESC LIMIT 1').get(companyId, kind, period) as { h: string; f: string; t: number } | undefined;
    if (last?.h === p.hash && last.t === Number(x.fromTemplate)) throw new AppError(409, 'ALREADY_APPROVED', 'Bu veri zaten onaylandı; dosyasını indirebilirsiniz');
    // Düzeltme = bu dönem için daha önce ATK'ya yüklenmiş dosya var
    const correction = db.prepare('SELECT 1 FROM filings f JOIN filing_receipts r ON r.filing_id = f.id WHERE f.company_id = ? AND f.kind = ? AND f.period = ?').get(companyId, kind, period) !== undefined;
    const sha = createHash('sha256').update(x.buf).digest('hex');
    const id = Number(db.prepare('INSERT INTO filings (company_id, kind, period, correction, data_hash, summary, file, file_sha256, from_template, approved_by, approved_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)')
      .run(companyId, kind, period, correction ? 1 : 0, p.hash, JSON.stringify({ rows: p.rows.length, totals: p.totals, warnings: p.warnings }), x.buf, sha, x.fromTemplate ? 1 : 0, userId, nowIso()).lastInsertRowid);
    appendAudit(db, companyId, 'FILING_APPROVED', { by: userId, filingId: id, kind, period, correction, hash: p.hash, file: sha });
    return { id, correction };
  });
}
export function listFilings(db: DB, companyId: number, period: string): Array<Record<string, unknown>> {
  const rows = db.prepare(`SELECT f.id, f.kind, f.correction, f.data_hash AS hash, f.from_template AS fromTemplate, f.approved_at AS approvedAt, u.name AS approvedBy, r.receipt_no AS receiptNo, r.filed_on AS filedOn
    FROM filings f JOIN users u ON u.id = f.approved_by LEFT JOIN filing_receipts r ON r.filing_id = f.id WHERE f.company_id = ? AND f.period = ? ORDER BY f.id DESC`).all(companyId, period) as Array<Record<string, unknown>>;
  return rows;
}
export function filingFile(db: DB, companyId: number, id: number): { data: Buffer; name: string } {
  const f = db.prepare('SELECT kind, period, file, file_sha256 AS sha FROM filings WHERE id = ? AND company_id = ?').get(id, companyId) as { kind: FilingKind; period: string; file: Uint8Array; sha: string } | undefined;
  if (!f) throw new AppError(404, 'NOT_FOUND', 'Onaylı dosya bulunamadı');
  const data = Buffer.from(f.file);
  if (createHash('sha256').update(data).digest('hex') !== f.sha) throw new AppError(500, 'INTEGRITY', 'Dosya bütünlük hatası');
  return { data, name: `${{ payroll: 'pagat', purchases: 'libri-blerjes', sales: 'libri-shitjes', vat: 'tvsh' }[f.kind]}-${f.period}.xlsx` };
}
export function recordReceipt(db: DB, userId: number, companyId: number, id: number, receiptNo: string, filedOn: string, today = todayLocalDate()): void {
  if (receiptNo.trim().length < 3 || receiptNo.length > 60) throw new AppError(422, 'RECEIPT', 'ATK onay numarasını yazın');
  if (!isValidDate(filedOn) || filedOn > today) throw new AppError(422, 'BAD_DATE', 'Yükleme tarihi geçersiz veya gelecekte');
  tx(db, () => {
    if (!db.prepare('SELECT 1 FROM filings WHERE id = ? AND company_id = ?').get(id, companyId)) throw new AppError(404, 'NOT_FOUND', 'Onaylı dosya bulunamadı');
    if (db.prepare('SELECT 1 FROM filing_receipts WHERE filing_id = ?').get(id)) throw new AppError(409, 'ALREADY_FILED', 'Bu dosyanın yüklemesi zaten kayıtlı');
    db.prepare('INSERT INTO filing_receipts (filing_id, receipt_no, filed_on, created_by, created_at) VALUES (?,?,?,?,?)').run(id, receiptNo.trim(), filedOn, userId, nowIso());
    appendAudit(db, companyId, 'FILING_RECEIPT', { by: userId, filingId: id, receiptNo: receiptNo.trim(), filedOn });
  });
}
