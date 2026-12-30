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

/** Kasa/POS dosyası başlıkları. Gerçek kasa dosyası görülmedi; tutmazsa sütun elle seçilir. */
export const SALES_FIELDS = {
  date: { label: 'Tarih', required: true, synonyms: ['data', 'date', 'datum', 'tarih', 'dataora', 'datadheora', 'datetime', 'datafatures', 'dataefatures', 'invoicedate', 'dataeshitjes', 'saledate', 'dita', 'gun', 'faturatarihi', 'fistarihi'] },
  gross: { label: 'KDV dahil tutar', required: false, synonyms: ['total', 'totali', 'totalimetvsh', 'totalmetvsh', 'shumametvsh', 'vlerametvsh', 'metvsh', 'bruto', 'gross', 'grossamount', 'totalamount', 'qarkullimi', 'qarkullimimetvsh', 'toplam', 'geneltoplam', 'kdvdahil', 'kdvdahiltoplam', 'ukupno', 'totaleur', 'shumatotale'] },
  net: { label: 'KDV\'siz tutar', required: false, synonyms: ['neto', 'net', 'patvsh', 'shumapatvsh', 'vlerapatvsh', 'totalipatvsh', 'totalpatvsh', 'nentotali', 'subtotal', 'netamount', 'kdvsiz', 'kdvsiztutar', 'matrah', 'baza', 'qarkullimipatvsh'] },
  vat: { label: 'KDV tutarı', required: false, synonyms: ['tvsh', 'vleratvsh', 'vleraetvsh', 'shumatvsh', 'shumaetvsh', 'vat', 'vatamount', 'kdv', 'kdvtutari', 'pdv', 'taxamount'] },
  rate: { label: 'KDV oranı', required: false, synonyms: ['normatvsh', 'normaetvsh', 'norma', 'tvshnorma', 'perqindjatvsh', 'vatrate', 'taxrate', 'kdvorani', 'oran', 'stopapdv', 'grupitvsh', 'grupi', 'vatgroup'] },
  g18: { label: '%18 satış (KDV dahil)', required: false, synonyms: ['total18', 'totali18', 'shitje18', 'shitjet18', 'gross18', 'satis18', 'qarkullimi18', 'metvsh18', 'qarkullimie'] },
  g8: { label: '%8 satış (KDV dahil)', required: false, synonyms: ['total8', 'totali8', 'shitje8', 'shitjet8', 'gross8', 'satis8', 'qarkullimi8', 'metvsh8', 'qarkullimid'] },
  g0: { label: '%0 satış', required: false, synonyms: ['total0', 'totali0', 'shitje0', 'shitjet0', 'gross0', 'satis0', 'qarkullimi0', 'metvsh0', 'liruar', 'muaf', 'exempt', 'eliruar'] },
  zNo: { label: 'Z raporu no', required: false, synonyms: ['z', 'znr', 'nrz', 'zno', 'zraport', 'raportiz', 'nriraportitz', 'numriz', 'zraporu', 'zraporno', 'zreport', 'znumber'] },
  register: { label: 'Kasa no', required: false, synonyms: ['arka', 'kasa', 'kasano', 'nrarkes', 'nriarkes', 'numriiarkes', 'register', 'pos', 'terminal', 'terminali', 'pajisja', 'pef'] },
  docNo: { label: 'Fatura no', required: false, synonyms: ['nrfatures', 'nrifatures', 'numriifatures', 'faturanr', 'nrfature', 'fatura', 'invoiceno', 'invoicenumber', 'invoice', 'faturano', 'belgeno', 'nrdokumentit', 'documentno'] },
  party: { label: 'Müşteri', required: false, synonyms: ['bleresi', 'emribleresit', 'emriibleresit', 'klienti', 'klient', 'customer', 'customername', 'buyer', 'musteri', 'musteriadi', 'alici', 'konsumatori', 'kupac'] },
  taxId: { label: 'Müşteri vergi/NUI no', required: false, synonyms: ['nui', 'nrfiskal', 'numrifiskal', 'nuibleresit', 'nuiibleresit', 'taxid', 'customertaxid', 'vergino', 'vatnumber', 'nipt'] },
  pay: { label: 'Ödeme türü', required: false, synonyms: ['pagesa', 'menyrapageses', 'menyraepageses', 'llojipageses', 'llojiipageses', 'payment', 'paymentmethod', 'paymenttype', 'odeme', 'odemeturu', 'odemesekli'] },
  cash: { label: 'Nakit', required: false, synonyms: ['kesh', 'keshi', 'cash', 'nakit', 'gotovina', 'parategatshme'] },
  card: { label: 'Kart', required: false, synonyms: ['kartele', 'kartela', 'kartel', 'mekartele', 'card', 'kart', 'kredikarti', 'creditcard', 'kartica', 'bankkarte'] },
  status: { label: 'Durum (iptal, iade)', required: false, synonyms: ['statusi', 'status', 'gjendja', 'durum', 'lloji', 'type', 'tipi', 'tur'] },
  currency: { label: 'Para birimi', required: false, synonyms: ['valuta', 'monedha', 'currency', 'parabirimi', 'ccy'] },
} as const satisfies FieldSpec<string>;

/** Eski programdan geçiş dökümleri (docs/VERI_AKTARIMI_V7.md). Gerçek döküm görülmedi; tutmazsa sütun elle seçilir. */
const CODE = ['hesapkodu', 'hesapno', 'kodi', 'kodillogarise', 'nrllogarise', 'numriillogarise', 'llogaria', 'shifra', 'konto', 'account', 'accountcode', 'accountno', 'accountnumber', 'code', 'kod', 'hesap'];
const ANAME = ['hesapadi', 'emertimi', 'emriillogarise', 'emrillogarise', 'pershkrimiillogarise', 'accountname', 'nazivkonta', 'nazivracuna'];
const NUI = ['nui', 'nuis', 'nipt', 'nrfiskal', 'numrifiskal', 'nribiznesit', 'taxid', 'taxnumber', 'fiscalnumber', 'vatnumber', 'vergino', 'verginumarasi', 'vkn'];
const CUR = ['valuta', 'monedha', 'currency', 'parabirimi', 'ccy', 'doviz', 'dovizcinsi'];
const DAY = ['data', 'date', 'datum', 'tarih'];
export const MIZAN_FIELDS = {
  code: { label: 'Hesap kodu', required: true, synonyms: CODE },
  name: { label: 'Hesap adı', required: false, synonyms: [...ANAME, 'emri', 'pershkrimi', 'name', 'ad', 'adi', 'aciklama', 'description', 'naziv'] },
  debitBal: { label: 'Borç bakiye', required: false, synonyms: ['borcbakiye', 'borcbakiyesi', 'bakiyeborc', 'saldodebi', 'saldodebitore', 'debisaldo', 'gjendjadebi', 'balancadebi', 'debitbalance', 'closingdebit', 'saldoduguje'] },
  creditBal: { label: 'Alacak bakiye', required: false, synonyms: ['alacakbakiye', 'alacakbakiyesi', 'bakiyealacak', 'saldokredi', 'saldokreditore', 'kredisaldo', 'gjendjakredi', 'balancakredi', 'creditbalance', 'closingcredit', 'saldopotrazuje'] },
  net: { label: 'Net bakiye (+borç/−alacak)', required: false, synonyms: ['bakiye', 'netbakiye', 'saldo', 'saldoja', 'balance', 'bilanci', 'balanca', 'gjendja', 'net'] },
  debit: { label: 'Borç toplamı', required: false, synonyms: ['borc', 'borctoplami', 'debi', 'debit', 'debiti', 'debia', 'dugovna', 'duguje'] },
  credit: { label: 'Alacak toplamı', required: false, synonyms: ['alacak', 'alacaktoplami', 'kredi', 'kredit', 'krediti', 'kredia', 'credit', 'potrazna', 'potrazuje'] },
} as const satisfies FieldSpec<string>;
export const JOURNAL_FIELDS = {
  date: { label: 'Tarih', required: true, synonyms: [...DAY, 'fistarihi', 'dataeregjistrimit', 'datakontabel', 'entrydate', 'postingdate', 'journaldate', 'datumknjizenja'] },
  no: { label: 'Fiş no', required: false, synonyms: ['fisno', 'fisnumarasi', 'yevmiyeno', 'maddeno', 'nr', 'nrregjistrimit', 'numriiregjistrimit', 'nrditarit', 'nrrendor', 'nrdokumentit', 'entryno', 'entrynumber', 'journalno', 'voucherno', 'transactionno', 'brojnaloga', 'nalog'] },
  code: { label: 'Hesap kodu', required: true, synonyms: CODE },
  name: { label: 'Hesap adı', required: false, synonyms: ANAME },
  debit: { label: 'Borç', required: true, synonyms: ['borc', 'debi', 'debit', 'debiti', 'debia', 'dugovna', 'duguje', 'borctutari'] },
  credit: { label: 'Alacak', required: true, synonyms: ['alacak', 'kredi', 'kredit', 'krediti', 'kredia', 'credit', 'potrazna', 'potrazuje', 'alacaktutari'] },
  desc: { label: 'Açıklama', required: false, synonyms: ['aciklama', 'pershkrimi', 'pershkrim', 'description', 'memo', 'opis', 'shenime', 'komenti', 'narration'] },
  currency: { label: 'Para birimi', required: false, synonyms: CUR },
} as const satisfies FieldSpec<string>;
export const PARTY_FIELDS = {
  name: { label: 'Ünvan', required: true, synonyms: ['unvan', 'emri', 'emertimi', 'cari', 'cariadi', 'cariunvan', 'musteri', 'musteriadi', 'satici', 'saticiadi', 'firma', 'bleresi', 'klienti', 'furnitori', 'subjekti', 'partneri', 'name', 'customer', 'customername', 'supplier', 'vendor', 'company', 'kupac', 'dobavljac'] },
  taxId: { label: 'Vergi/NUI no', required: false, synonyms: NUI },
  amount: { label: 'Kalan tutar', required: false, synonyms: ['bakiye', 'kalan', 'kalantutar', 'tutar', 'saldo', 'saldoja', 'borxhi', 'mbetja', 'shumaembetur', 'shuma', 'detyrimi', 'balance', 'amount', 'openbalance', 'amountdue', 'iznos'] },
  debit: { label: 'Borç bakiye', required: false, synonyms: ['borc', 'borcbakiye', 'debi', 'debit', 'saldodebi', 'saldodebitore', 'dugovna', 'duguje'] },
  credit: { label: 'Alacak bakiye', required: false, synonyms: ['alacak', 'alacakbakiye', 'kredi', 'kredit', 'credit', 'saldokredi', 'saldokreditore', 'potrazna', 'potrazuje'] },
  docNo: { label: 'Fatura no', required: false, synonyms: ['faturano', 'belgeno', 'nrfatures', 'nrifatures', 'numriifatures', 'fatura', 'invoiceno', 'invoicenumber', 'invoice', 'documentno', 'brojfakture'] },
  date: { label: 'Fatura tarihi', required: false, synonyms: [...DAY, 'faturatarihi', 'dataefatures', 'datafatures', 'invoicedate', 'datumfakture'] },
  currency: { label: 'Para birimi', required: false, synonyms: CUR },
} as const satisfies FieldSpec<string>;
export const ASSET_FIELDS = {
  name: { label: 'Demirbaşın adı', required: true, synonyms: ['demirbas', 'demirbasadi', 'varlik', 'varlikadi', 'emri', 'emertimi', 'asseti', 'pasuria', 'pershkrimi', 'ad', 'adi', 'aciklama', 'name', 'asset', 'assetname', 'description', 'naziv'] },
  code: { label: 'Hesap kodu', required: false, synonyms: CODE },
  inUse: { label: 'Kullanıma alma tarihi', required: true, synonyms: [...DAY, 'alistarihi', 'kullanimatarihi', 'aktiflestirmetarihi', 'databerjes', 'dataeblerjes', 'datablerjes', 'dataeperdorimit', 'purchasedate', 'acquisitiondate', 'inservicedate', 'datumnabavke'] },
  cost: { label: 'Maliyet', required: true, synonyms: ['maliyet', 'alisbedeli', 'tutar', 'kosto', 'kostoja', 'vlerafillestare', 'vleraeblerjes', 'vlerablerese', 'cost', 'acquisitioncost', 'purchaseprice', 'nabavnavrednost'] },
  accum: { label: 'Birikmiş amortisman', required: false, synonyms: ['birikmisamortisman', 'amortizimiakumuluar', 'amortizimiiakumuluar', 'zhvleresimiakumuluar', 'zhvleresimiiakumuluar', 'accumulateddepreciation', 'accumdepreciation', 'ispravkavrednosti'] },
  years: { label: 'Süre (yıl, yalnız yazılım ve haklar)', required: false, synonyms: ['sure', 'omur', 'faydaliomur', 'jetegjatesia', 'vitet', 'usefullife', 'years'] },
} as const satisfies FieldSpec<string>;
export const EMPLOYEE_FIELDS = {
  firstName: { label: 'Ad', required: false, synonyms: ['ad', 'adi', 'emri', 'firstname', 'name', 'ime'] },
  lastName: { label: 'Soyad', required: false, synonyms: ['soyad', 'soyadi', 'mbiemri', 'lastname', 'surname', 'prezime'] },
  fullName: { label: 'Ad ve soyad birlikte', required: false, synonyms: ['adsoyad', 'adisoyadi', 'emrimbiemri', 'emridhembiemri', 'emriembiemri', 'fullname', 'employee', 'employeename', 'punetori', 'punonjesi', 'calisan', 'personel'] },
  personalNo: { label: 'Kişisel numara', required: true, synonyms: ['kisiselno', 'kisiselnumara', 'kimlikno', 'numripersonal', 'nrpersonal', 'nripersonal', 'personalno', 'personalnumber', 'idnumber', 'licnibroj'] },
  birthDate: { label: 'Doğum tarihi', required: true, synonyms: ['dogumtarihi', 'datelindja', 'dataelindjes', 'datalindjes', 'birthdate', 'dateofbirth', 'datumrodjenja'] },
  startDate: { label: 'İşe giriş tarihi', required: true, synonyms: ['isegiris', 'isegiristarihi', 'dataefillimit', 'datafillimit', 'dataepunesimit', 'datapunesimit', 'startdate', 'hiredate', 'datumzaposlenja'] },
  endDate: { label: 'İşten çıkış tarihi', required: false, synonyms: ['istencikis', 'istencikistarihi', 'dataelargimit', 'datambarimit', 'enddate', 'terminationdate'] },
  gross: { label: 'Brüt ücret', required: true, synonyms: ['brutucret', 'brut', 'brutmaas', 'maas', 'ucret', 'pagabruto', 'bruto', 'paga', 'gross', 'grosssalary', 'salary', 'brutoplata'] },
  hours: { label: 'Haftalık saat', required: false, synonyms: ['haftaliksaat', 'saat', 'oretjavore', 'orejavore', 'oret', 'weeklyhours', 'hours'] },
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
