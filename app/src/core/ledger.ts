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
  { code: '1010', name: 'Kasa / Banka', type: 'asset' },
  { code: '1810', name: 'KDV indirilebilir (girdi)', type: 'asset' },
  { code: '1820', name: 'KDV şüpheli havuz (indirilmedi)', type: 'asset' },
  { code: '2010', name: 'Satıcılar (borçlar)', type: 'liability' },
  { code: '3010', name: 'Açılış / özkaynak', type: 'equity' },
  { code: '5010', name: 'Mal alımı (gıda/içecek)', type: 'expense' },
  { code: '5020', name: 'Genel giderler', type: 'expense' },
  { code: '5030', name: 'Kira ve işletme giderleri', type: 'expense' },
];
export const ACCOUNT_CODES = { vatInput: '1810', vatSuspect: '1820', payables: '2010', defaultExpense: '5020' } as const;
