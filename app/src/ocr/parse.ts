// Saf (yan etkisiz) alan ayrıştırıcı: OCR satırları → ALAN ÖNERİLERİ. Tahmin uydurmaz; bulunamayan alan yoktur.
import { parseMoney } from '../core/money.ts';
import { isValidDate } from '../core/dates.ts';
import { formatCents } from '../core/money.ts';
import type { ExtractedField } from './index.ts';

export interface OcrLine {
  text: string;
  conf: number; // 0..1 (satırdaki kelime ortalaması)
}

const digitFix = (s: string): string => s.replace(/[Oo]/g, '0').replace(/[lI|]/g, '1').replace(/S/g, '5').replace(/B/g, '8');

// Para adayı: 1.234,56 | 1,234.56 | 118,00 | 118.00 (yalnız 2 ondalıklı; tamsayı güvenilmez)
const MONEY_RE = /(?<![\d.,])(\d{1,3}(?:[.,\s]\d{3})*[.,]\d{2}|\d+[.,]\d{2})(?![\d])/g;

export function moneyCandidates(text: string): Array<{ cents: number; raw: string }> {
  const out: Array<{ cents: number; raw: string }> = [];
  for (const m of text.matchAll(MONEY_RE)) {
    const raw = (m[1] ?? '').replace(/\s/g, '');
    const r = parseMoney(raw, 'auto');
    if (r.ok) out.push({ cents: r.cents, raw });
  }
  return out;
}

function lastMoney(text: string): { cents: number; raw: string } | null {
  const c = moneyCandidates(text);
  return c.length ? (c[c.length - 1] ?? null) : null;
}

function parseDate(text: string): string | null {
  const iso = text.match(/\b(20\d{2})[-./](\d{1,2})[-./](\d{1,2})\b/);
  if (iso) {
    const d = `${iso[1]}-${String(iso[2]).padStart(2, '0')}-${String(iso[3]).padStart(2, '0')}`;
    if (isValidDate(d)) return d;
  }
  const eu = text.match(/\b(\d{1,2})[-./](\d{1,2})[-./](20\d{2})\b/);
  if (eu) {
    const d = `${eu[3]}-${String(eu[2]).padStart(2, '0')}-${String(eu[1]).padStart(2, '0')}`;
    if (isValidDate(d)) return d;
  }
  return null;
}

const NO_KEYS = /(?:fatur[aeë]?\s*(?:nr|no|numri|numar)|nr\.?\s*i?\s*fatur|invoice\s*(?:no|nr|#)|\bnr\b|\bno\b|numri)\s*[:.#-]?\s*([A-Z0-9][A-Z0-9\-/]{0,24})/i;
const TAX_KEYS = /(?:nui|nipt|nr\.?\s*fiskal|fiscal|vat\s*(?:id|no)|vergi)\s*[:.#-]?\s*(\d[\d\s]{6,14}\d)/i;
const TOTAL_KEYS = /(total|totali|shuma\s+totale|genel\s+toplam|për\s+t[eë]\s+paguar|per\s+te\s+paguar|toplam)/i;
const VAT_KEYS = /(tvsh|tvs|vat|kdv|dph)/i;
const NET_KEYS = /(neto|vlera\s+pa|pa\s+tvsh|ara\s+toplam|subtotal|base)/i;
const SKIP_NAME = /(fatur|invoice|nui|nipt|data|date|tel|adres|www|@|nr\b)/i;

export function parseInvoiceFields(lines: OcrLine[]): Record<string, ExtractedField> {
  const f: Record<string, ExtractedField> = {};
  const put = (k: string, value: string, conf: number, line: string): void => {
    if (!(k in f)) f[k] = { value, confidence: Math.max(0, Math.min(1, conf)), source: line };
  };

  // Satıcı: ilk anlamlı satır (harf içeren, anahtar sözcük içermeyen, ≥3 karakter)
  for (const l of lines.slice(0, 6)) {
    const t = l.text.trim();
    if (t.length >= 3 && /[A-Za-zËëÇç]{3}/.test(t) && !SKIP_NAME.test(t) && moneyCandidates(t).length === 0) {
      put('supplierName', t.replace(/\s*[—–-]\s*(FATUR\w*|INVOICE|FATURA)\s*$/i, '').trim(), l.conf * 0.8, t);
      break;
    }
  }
  let totalLine = '';
  for (const l of lines) {
    const t = l.text;
    const date = /(data|date|tarih)/i.test(t) || !f.date ? parseDate(t) : null;
    if (date) put('date', date, l.conf, t);
    const tax = t.match(TAX_KEYS);
    if (tax?.[1]) {
      const d = digitFix(tax[1].replace(/\s/g, ''));
      if (/^\d{8,12}$/.test(d)) put('supplierTaxId', d, l.conf, t);
    }
    const no = t.match(NO_KEYS);
    if (no?.[1] && /\d/.test(no[1]) && !parseDate(no[1])) put('invoiceNo', no[1].toUpperCase(), l.conf, t);
    if (NET_KEYS.test(t) && moneyCandidates(t).length > 0) {
      const m = lastMoney(t);
      if (m) put('net', formatCents(m.cents), l.conf, t);
    } else if (VAT_KEYS.test(t) && !TOTAL_KEYS.test(t.replace(VAT_KEYS, ''))) {
      // "TVSH 18%: 18,00" → yüzdeyi at, son para
      const m = lastMoney(t.replace(/\d{1,2}\s*%/g, ''));
      if (m) put('vat', formatCents(m.cents), l.conf, t);
    } else if (TOTAL_KEYS.test(t)) {
      const m = lastMoney(t);
      if (m) {
        put('total', formatCents(m.cents), l.conf, t);
        totalLine = t;
      }
    }
  }

  // Çapraz kontrol: net + KDV = toplam ise güven artar; değilse "şüpheli" işareti (güven düşer)
  const cents = (k: string): number | null => {
    const v = f[k]?.value;
    if (!v) return null;
    const r = parseMoney(v, 'eu');
    return r.ok ? r.cents : null;
  };
  const net = cents('net'), vat = cents('vat'), tot = cents('total');
  if (net !== null && vat !== null && tot !== null) {
    const ok = Math.abs(net + vat - tot) <= 1;
    for (const k of ['net', 'vat', 'total']) {
      const x = f[k];
      if (x) x.confidence = ok ? Math.min(1, x.confidence + 0.1) : Math.min(x.confidence, 0.4);
    }
    if (!ok) for (const k of ['net', 'vat', 'total']) { const x = f[k]; if (x) x.suspicious = true; }
  } else if (vat !== null && tot !== null && net === null && tot > vat) {
    f.net = { value: formatCents(tot - vat), confidence: 0.5, source: `hesaplandı: ${totalLine}`, derived: true };
  }
  return f;
}
