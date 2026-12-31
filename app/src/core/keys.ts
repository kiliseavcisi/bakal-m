/** Fatura numarası normalizasyonu: büyük harf, alfasayısal dışını sil, tamamen rakamsa baştaki sıfırları sil. */
export function normalizeInvoiceNo(s: string): string {
  const t = s.normalize('NFKC').toUpperCase().replace(/[^\p{L}\p{N}]/gu, '');
  return /^\d+$/.test(t) ? t.replace(/^0+(?=\d)/, '') : t;
}

export function normalizeId(s: string): string {
  return s.normalize('NFKC').toUpperCase().replace(/[^\p{L}\p{N}]/gu, '');
}

/** Ünvan: aksan/ayraç duyarsız karşılaştırma anahtarı. */
export function normalizeName(s: string): string {
  return s
    .normalize('NFD')
    .replace(/\p{M}/gu, '')
    .toLocaleLowerCase('en')
    .replace(/ı/g, 'i')
    .replace(/[.'’`]/g, '')
    .replace(/[^\p{L}\p{N}]+/gu, ' ')
    .trim();
}

/** Satıcı anahtarı: kimlik no varsa o, yoksa normalize ünvan. */
export function supplierKey(taxId: string, name: string): string {
  const id = normalizeId(taxId);
  return id !== '' ? `ID:${id}` : `NM:${normalizeName(name)}`;
}

export function csvCell(v: string | number): string {
  let s = String(v);
  // CSV/formül enjeksiyonu: =,+,-,@, sekme, CR ile başlayanı etkisizleştir (eksi tutar -1.234,56 sayı olarak kalır)
  if (typeof v === 'string' && /^[=+\-@\t\r]/.test(s) && !/^-[\d.]+,\d{2}$/.test(s)) s = `'${s}`;
  return /[",;\n\r]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
}
