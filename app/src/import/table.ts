import { parse } from 'csv-parse/sync';
import ExcelJS from 'exceljs';
import { AppError } from '../db/db.ts';

export const MAX_FILE_BYTES = 5 * 1024 * 1024;
export const MAX_ROWS = 20000;
export const MAX_COLS = 60;
const MAX_UNCOMPRESSED = 60 * 1024 * 1024;

export interface Cell {
  s: string; // metin gösterimi
  n?: number; // Excel'de gerçek sayı hücresi ise
}
export interface Table {
  headers: string[];
  rows: Cell[][];
  warnings: string[];
  format: 'csv' | 'xlsx';
}

/** ZIP merkezi dizininden toplam açılmış boyutu okur (zip bombası savunması). */
export function zipUncompressedSize(buf: Buffer): number {
  const minEocd = 22;
  let eocd = -1;
  for (let i = buf.length - minEocd; i >= Math.max(0, buf.length - minEocd - 65535); i--) {
    if (buf.readUInt32LE(i) === 0x06054b50) {
      eocd = i;
      break;
    }
  }
  if (eocd < 0) throw new AppError(400, 'BAD_FILE', 'Geçersiz xlsx (zip yapısı bulunamadı)');
  const count = buf.readUInt16LE(eocd + 10);
  let off = buf.readUInt32LE(eocd + 16);
  let total = 0;
  for (let i = 0; i < count; i++) {
    if (off + 46 > buf.length || buf.readUInt32LE(off) !== 0x02014b50) throw new AppError(400, 'BAD_FILE', 'Bozuk zip');
    total += buf.readUInt32LE(off + 24);
    const n = buf.readUInt16LE(off + 28);
    const m = buf.readUInt16LE(off + 30);
    const k = buf.readUInt16LE(off + 32);
    off += 46 + n + m + k;
  }
  return total;
}

function decodeText(buf: Buffer, warnings: string[]): string {
  if (buf[0] === 0xff && buf[1] === 0xfe) return new TextDecoder('utf-16le').decode(buf); // Excel "Unicode metin"
  try {
    return new TextDecoder('utf-8', { fatal: true }).decode(buf);
  } catch {
    warnings.push('Dosya UTF-8 değil; Windows-1250 (Orta Avrupa) varsayıldı. Harfleri (ë, ç, ş) kontrol edin.');
    return new TextDecoder('windows-1250').decode(buf);
  }
}

function detectDelimiter(text: string, loose: boolean): string {
  const ls = text.split(/\r?\n/).filter((l) => l.trim() !== '');
  const first = loose ? ls.slice(0, 60).join('\n') : (ls[0] ?? '');
  const counts: Array<[string, number]> = [',', ';', '\t'].map((d) => [d, first.split(d).length - 1]);
  counts.sort((a, b) => b[1] - a[1]);
  return (counts[0]?.[1] ?? 0) > 0 ? (counts[0] as [string, number])[0] : ',';
}

function readCsv(buf: Buffer, loose: boolean): Table {
  const warnings: string[] = [];
  let text = decodeText(buf, warnings);
  if (text.charCodeAt(0) === 0xfeff) text = text.slice(1);
  if (text.includes('\u0000')) throw new AppError(400, 'BAD_FILE', 'İkili dosya CSV olarak okunamaz');
  let records: string[][];
  try {
    records = parse(text, {
      delimiter: detectDelimiter(text, loose),
      relax_column_count: true,
      skip_empty_lines: true,
      trim: true,
      max_record_size: 100_000,
    }) as string[][];
  } catch (e) {
    throw new AppError(400, 'BAD_FILE', `CSV okunamadı: ${(e as Error).message}`);
  }
  if (records.length < 2) throw new AppError(400, 'EMPTY', 'Dosyada başlık ve en az bir veri satırı olmalı');
  if (records.length - 1 > MAX_ROWS) throw new AppError(400, 'TOO_MANY_ROWS', `En fazla ${MAX_ROWS} satır`);
  const width = loose ? records.reduce((m, r) => Math.max(m, r.length), 0) : (records[0] as string[]).length;
  const headers = Array.from({ length: Math.min(width, MAX_COLS + 1) }, (_, i) => String(records[0]?.[i] ?? '').trim());
  if (headers.length > MAX_COLS) throw new AppError(400, 'TOO_MANY_COLS', `En fazla ${MAX_COLS} sütun`);
  const rows = records.slice(1).map((r) => headers.map((_, i) => ({ s: String(r[i] ?? '').trim() })));
  return { headers, rows, warnings, format: 'csv' };
}

function cellOf(v: ExcelJS.CellValue): Cell {
  if (v === null || v === undefined) return { s: '' };
  if (typeof v === 'number') return { s: String(v), n: v };
  if (typeof v === 'string') return { s: v.trim() };
  if (typeof v === 'boolean') return { s: v ? 'TRUE' : 'FALSE' };
  if (v instanceof Date) return { s: v.toISOString().slice(0, 10) };
  if (typeof v === 'object') {
    const o = v as unknown as Record<string, unknown>;
    if ('result' in o) return cellOf(o.result as ExcelJS.CellValue);
    if ('richText' in o && Array.isArray(o.richText)) return { s: (o.richText as Array<{ text: string }>).map((t) => t.text).join('').trim() };
    if ('text' in o) return { s: String(o.text).trim() };
    if ('error' in o) return { s: `#ERR:${String(o.error)}` };
  }
  return { s: String(v) };
}

async function readXlsx(buf: Buffer): Promise<Table> {
  if (zipUncompressedSize(buf) > MAX_UNCOMPRESSED) throw new AppError(400, 'BAD_FILE', 'Dosya açıldığında çok büyük');
  const wb = new ExcelJS.Workbook();
  try {
    await wb.xlsx.load(buf as unknown as ArrayBuffer);
  } catch (e) {
    throw new AppError(400, 'BAD_FILE', `XLSX okunamadı: ${(e as Error).message}`);
  }
  const ws = wb.worksheets[0];
  if (!ws) throw new AppError(400, 'EMPTY', 'Çalışma sayfası yok');
  const warnings: string[] = [];
  if (wb.worksheets.length > 1) warnings.push(`Dosyada ${wb.worksheets.length} sayfa var; yalnız ilk sayfa ("${ws.name}") okundu.`);
  if (ws.rowCount - 1 > MAX_ROWS) throw new AppError(400, 'TOO_MANY_ROWS', `En fazla ${MAX_ROWS} satır`);
  const colCount = Math.min(ws.columnCount, MAX_COLS + 1);
  if (ws.columnCount > MAX_COLS) throw new AppError(400, 'TOO_MANY_COLS', `En fazla ${MAX_COLS} sütun`);
  const all: Cell[][] = [];
  ws.eachRow({ includeEmpty: false }, (row) => {
    const cells: Cell[] = [];
    for (let c = 1; c <= colCount; c++) cells.push(cellOf(row.getCell(c).value));
    if (cells.some((x) => x.s !== '')) all.push(cells);
  });
  if (all.length < 2) throw new AppError(400, 'EMPTY', 'Dosyada başlık ve en az bir veri satırı olmalı');
  const errCell = all.flat().find((c) => c.s.startsWith('#ERR:'));
  if (errCell) throw new AppError(400, 'BAD_FILE', `Dosyada hatalı hücre var (${errCell.s})`);
  const headers = (all[0] as Cell[]).map((c) => c.s);
  return { headers, rows: all.slice(1), warnings, format: 'xlsx' };
}

/** loose: üstünde serbest satırlar olan dosya (banka ekstresi); genişlik en geniş satırdan alınır. */
export async function readTable(buf: Buffer, filename: string, loose = false): Promise<Table> {
  if (buf.length === 0) throw new AppError(400, 'EMPTY', 'Dosya boş');
  if (buf.length > MAX_FILE_BYTES) throw new AppError(413, 'TOO_BIG', 'Dosya 5 MB sınırını aşıyor');
  const lower = filename.toLowerCase();
  const isZip = buf.length > 4 && buf[0] === 0x50 && buf[1] === 0x4b;
  if (lower.endsWith('.xlsx')) {
    if (!isZip) throw new AppError(400, 'BAD_FILE', 'Dosya uzantısı xlsx ama içeriği xlsx değil');
    return readXlsx(buf);
  }
  if (lower.endsWith('.csv') || lower.endsWith('.txt')) {
    if (isZip) throw new AppError(400, 'BAD_FILE', 'CSV beklenirken sıkıştırılmış dosya geldi');
    return readCsv(buf, loose);
  }
  if (lower.endsWith('.xls')) throw new AppError(400, 'UNSUPPORTED', 'Eski .xls biçimi desteklenmiyor; Excel\'de .xlsx veya .csv olarak kaydedin');
  throw new AppError(400, 'UNSUPPORTED', 'Yalnız .xlsx ve .csv desteklenir');
}
