export function normalizeHeader(h: string): string {
  return h
    .normalize('NFD')
    .replace(/\p{M}/gu, '')
    .toLowerCase()
    .replace(/ı/g, 'i')
    .replace(/[^a-z0-9]/g, '');
}

export type FieldSpec<F extends string> = Record<F, { label: string; required: boolean; synonyms: string[] }>;

export const COMPANY_FIELDS = {
  name: { label: 'Ünvan', required: true, synonyms: ['unvan', 'emri', 'emribiznesit', 'emrikompanise', 'biznesi', 'firma', 'firmaadi', 'musteri', 'musteriadi', 'name', 'company', 'customer', 'kompania', 'emertimi'] },
  taxId: { label: 'Vergi/NUI no', required: false, synonyms: ['vkn', 'nui', 'nuis', 'nipt', 'verginumarasi', 'vergino', 'numrifiskal', 'nrfiskal', 'numriunik', 'taxid', 'taxnumber', 'fiscalnumber', 'vatnumber'] },
  vat: { label: 'KDV mükellefi', required: false, synonyms: ['kdv', 'tvsh', 'vat', 'kdvmukellefi', 'tvshregjistruar', 'vatregistered'] },
  address: { label: 'Adres', required: false, synonyms: ['adres', 'adresa', 'address'] },
  email: { label: 'E-posta', required: false, synonyms: ['eposta', 'email', 'mail', 'emaili'] },
  phone: { label: 'Telefon', required: false, synonyms: ['telefon', 'tel', 'phone', 'telefoni', 'mobile', 'gsm'] },
} as const satisfies FieldSpec<string>;

export const TB_FIELDS = {
  code: { label: 'Hesap kodu', required: true, synonyms: ['hesapkodu', 'kodi', 'kodillogarise', 'shifra', 'llogaria', 'konto', 'account', 'accountcode', 'code', 'kod', 'hesapno'] },
  name: { label: 'Hesap adı', required: false, synonyms: ['hesapadi', 'emertimi', 'emri', 'pershkrimi', 'accountname', 'name', 'ad', 'aciklama', 'description'] },
  debit: { label: 'Borç', required: false, synonyms: ['borc', 'debi', 'debit', 'debiti', 'dugovna', 'borcbakiye'] },
  credit: { label: 'Alacak', required: false, synonyms: ['alacak', 'kredi', 'kreditit', 'credit', 'potrazna', 'alacakbakiye'] },
  net: { label: 'Net bakiye (+borç/−alacak)', required: false, synonyms: ['bakiye', 'balance', 'bilanci', 'net', 'saldo', 'netbakiye'] },
} as const satisfies FieldSpec<string>;

/** Banka dosyası başlıkları (Arnavutça, İngilizce, Sırpça, Türkçe). Gerçek banka dosyası görülmedi; tutmazsa sütun elle seçilir. */
export const BANK_FIELDS = {
  date: { label: 'Tarih', required: true, synonyms: ['data', 'date', 'datum', 'tarih', 'datatransaksionit', 'dataetransaksionit', 'dataeveprimit', 'dataepageses', 'datakontabel', 'transactiondate', 'bookingdate', 'postingdate', 'islemtarihi', 'datumtransakcije', 'datumknjizenja'] },
  description: { label: 'Açıklama', required: false, synonyms: ['pershkrimi', 'pershkrim', 'pershkrimiitransaksionit', 'description', 'transactiondescription', 'aciklama', 'detajet', 'details', 'opis', 'qellimi', 'qellimiipageses', 'purpose', 'narrative', 'remarks', 'komenti'] },
  party: { label: 'Karşı taraf', required: false, synonyms: ['perfituesi', 'beneficiary', 'partner', 'partneri', 'derguesi', 'paguesi', 'counterparty', 'perfituesiderguesi', 'karsitaraf', 'primalac'] },
  amount: { label: 'Tutar (+giren/−çıkan)', required: false, synonyms: ['shuma', 'amount', 'tutar', 'iznos', 'vlera', 'shumaeur', 'amounteur', 'shumaneeur'] },
  debit: { label: 'Çıkan (borç)', required: false, synonyms: ['debi', 'debit', 'debiti', 'debitim', 'dalje', 'daljet', 'terheqje', 'withdrawal', 'withdrawals', 'paidout', 'borc', 'cikan', 'zaduzenje', 'dugovna', 'debieur'] },
  credit: { label: 'Giren (alacak)', required: false, synonyms: ['kredi', 'kredit', 'credit', 'krediti', 'kreditim', 'hyrje', 'hyrjet', 'depozitim', 'deposit', 'deposits', 'paidin', 'alacak', 'giren', 'odobrenje', 'potrazna', 'kredieur'] },
  balance: { label: 'Bakiye', required: false, synonyms: ['bilanci', 'balanca', 'balance', 'gjendja', 'saldo', 'bakiye', 'runningbalance', 'stanje', 'bilancipas'] },
  reference: { label: 'Referans', required: false, synonyms: ['referenca', 'reference', 'ref', 'refno', 'referans', 'nrreferences', 'numriireferences', 'nrtransaksionit', 'transactionid', 'transactionreference', 'referencenumber'] },
  currency: { label: 'Para birimi', required: false, synonyms: ['valuta', 'monedha', 'currency', 'parabirimi', 'ccy'] },
} as const satisfies FieldSpec<string>;

export type Mapping<F extends string> = Partial<Record<F, number>>;

export function autoMap<F extends string>(headers: string[], spec: FieldSpec<F>): { mapping: Mapping<F>; ambiguous: F[]; missingRequired: F[] } {
  const norm = headers.map(normalizeHeader);
  const mapping: Mapping<F> = {};
  const ambiguous: F[] = [];
  const used = new Map<number, F>();
  for (const f of Object.keys(spec) as F[]) {
    const syn = spec[f].synonyms;
    const hits = norm.map((h, i) => (h !== '' && syn.includes(h) ? i : -1)).filter((i) => i >= 0);
    if (hits.length > 1) {
      ambiguous.push(f);
      continue;
    }
    if (hits.length === 1) {
      const idx = hits[0] as number;
      if (used.has(idx)) {
        ambiguous.push(f);
        continue;
      }
      used.set(idx, f);
      mapping[f] = idx;
    }
  }
  const missingRequired = (Object.keys(spec) as F[]).filter((f) => spec[f].required && mapping[f] === undefined);
  return { mapping, ambiguous, missingRequired };
}

/** İstemciden gelen eşlemeyi doğrula: sütun sınırı, tekrar yok, zorunlular tam. */
export function validateMapping<F extends string>(m: unknown, spec: FieldSpec<F>, colCount: number): Mapping<F> {
  if (typeof m !== 'object' || m === null) throw new Error('Eşleme gerekli');
  const out: Mapping<F> = {};
  const seen = new Set<number>();
  for (const f of Object.keys(spec) as F[]) {
    const v = (m as Record<string, unknown>)[f];
    if (v === undefined || v === null || v === '') continue;
    if (typeof v !== 'number' || !Number.isInteger(v) || v < 0 || v >= colCount) throw new Error(`${spec[f].label}: geçersiz sütun`);
    if (seen.has(v)) throw new Error('Aynı sütun iki alana eşlenemez');
    seen.add(v);
    out[f] = v;
  }
  for (const f of Object.keys(spec) as F[]) if (spec[f].required && out[f] === undefined) throw new Error(`${spec[f].label} eşlenmedi`);
  return out;
}
