import { assertCents } from './money.ts';
import type { Issue } from './vat.ts';

export interface LineInput {
  accountId: number;
  debitCents: number;
  creditCents: number;
  memo?: string;
}

/** Saf doğrulama; DB tetikleyicileri ikinci savunma hattıdır. */
export function validateEntryLines(lines: LineInput[]): { issues: Issue[]; totalDebit: number; totalCredit: number } {
  const issues: Issue[] = [];
  let d = 0;
  let c = 0;
  if (lines.length < 2) issues.push({ level: 'error', code: 'FEW_LINES', message: 'Fiş en az 2 satır içermeli' });
  for (const [i, l] of lines.entries()) {
    assertCents(l.debitCents, `satır ${i + 1} borç`);
    assertCents(l.creditCents, `satır ${i + 1} alacak`);
    if (l.debitCents < 0 || l.creditCents < 0) issues.push({ level: 'error', code: 'NEGATIVE', message: `Satır ${i + 1}: negatif tutar` });
    if (l.debitCents > 0 && l.creditCents > 0) issues.push({ level: 'error', code: 'BOTH_SIDES', message: `Satır ${i + 1}: aynı satırda borç ve alacak` });
    if (l.debitCents === 0 && l.creditCents === 0) issues.push({ level: 'error', code: 'ZERO_LINE', message: `Satır ${i + 1}: tutar sıfır` });
    d += l.debitCents;
    c += l.creditCents;
  }
  if (d !== c) issues.push({ level: 'error', code: 'UNBALANCED', message: `Borç (${d}) ≠ alacak (${c})` });
  if (d === 0) issues.push({ level: 'error', code: 'ZERO_ENTRY', message: 'Fiş toplamı sıfır' });
  return { issues, totalDebit: d, totalCredit: c };
}

export function reverseLines(lines: LineInput[]): LineInput[] {
  return lines.map((l) => ({ accountId: l.accountId, debitCents: l.creditCents, creditCents: l.debitCents, memo: l.memo ?? '' }));
}

/** Başlangıç hesap planı. Kosova'da özel sektör için zorunlu tek plan yok (Law 06/L-032 m. 11/4); büro kendi hesaplarını ekler (services/accounts.ts). */
export const DEMO_PLAN: ReadonlyArray<{ code: string; name: string; type: string }> = [
  { code: '1010', name: 'Kasa', type: 'asset' },
  { code: '1020', name: 'Banka', type: 'asset' },
  { code: '1200', name: 'Müşteriler (alacaklar)', type: 'asset' },
  { code: '1310', name: 'Personel avansları', type: 'asset' },
  { code: '1320', name: 'Peşin ödenen gelir vergisi', type: 'asset' },
  { code: '1400', name: 'Mal stoku', type: 'asset' },
  { code: '1500', name: 'Arsa ve arazi', type: 'asset' },
  { code: '1510', name: 'Binalar', type: 'asset' },
  { code: '1520', name: 'Taşıt, bilgisayar, mobilya, alet', type: 'asset' },
  { code: '1530', name: 'Makine, tesis ve diğer demirbaş', type: 'asset' },
  { code: '1540', name: 'Yazılım, lisans ve haklar', type: 'asset' },
  { code: '1590', name: 'Birikmiş amortisman (eksi)', type: 'asset' },
  { code: '1810', name: 'KDV indirilebilir (girdi)', type: 'asset' },
  { code: '1820', name: 'KDV şüpheli havuz (indirilmedi)', type: 'asset' },
  { code: '2010', name: 'Satıcılar (borçlar)', type: 'liability' },
  { code: '2210', name: 'Hesaplanan KDV (satış)', type: 'liability' },
  { code: '2310', name: 'Personele borçlar (net ücret)', type: 'liability' },
  { code: '2320', name: 'Ödenecek ücret vergisi', type: 'liability' },
  { code: '2330', name: 'Ödenecek emeklilik katkısı', type: 'liability' },
  { code: '2340', name: 'Ödenecek stopaj', type: 'liability' },
  { code: '3010', name: 'Açılış / özkaynak', type: 'equity' },
  { code: '4010', name: 'Satışlar', type: 'income' },
  { code: '4080', name: 'Kur farkı geliri', type: 'income' },
  { code: '4090', name: 'Demirbaş satış geliri', type: 'income' },
  { code: '5010', name: 'Mal alımı (gıda/içecek)', type: 'expense' },
  { code: '5020', name: 'Genel giderler', type: 'expense' },
  { code: '5030', name: 'Kira ve işletme giderleri', type: 'expense' },
  { code: '5040', name: 'Banka giderleri', type: 'expense' },
  { code: '5110', name: 'Ücret giderleri', type: 'expense' },
  { code: '5120', name: 'İşveren emeklilik payı', type: 'expense' },
  { code: '5210', name: 'Amortisman gideri', type: 'expense' },
  { code: '5220', name: 'Elden çıkarılan demirbaşın kalan değeri', type: 'expense' },
  { code: '5230', name: 'Kur farkı gideri', type: 'expense' },
  { code: '5310', name: 'Gelir/kurumlar vergisi gideri', type: 'expense' },
];
export const ACCOUNT_CODES = { vatInput: '1810', vatSuspect: '1820', payables: '2010', defaultExpense: '5020', vatOutput: '2210', receivables: '1200', sales: '4010', cash: '1010', bank: '1020', staffAdvance: '1310', stock: '1400', goods: '5010', equity: '3010', wagesPayable: '2310', wageTax: '2320', pension: '2330', wages: '5110', employerPension: '5120', accumulated: '1590', fxGain: '4080', assetSale: '4090', bankFees: '5040', depreciation: '5210', assetBook: '5220', fxLoss: '5230', taxAdvance: '1320', whtPayable: '2340', incomeTax: '5310' } as const;
/** Demirbaş hesapları ve yıllık oran (yüzde birin yüzde biri). 06/L-105 m. 16; 1540'ta süre karta yazılır (m. 20). */
export const ASSET_ACCOUNTS: Readonly<Record<string, number>> = { '1500': 0, '1510': 500, '1520': 2000, '1530': 1000, '1540': 500 };
