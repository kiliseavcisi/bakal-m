// Üç aylık vergi (QS/IS/QL/IL, kira için IR) ve yıllık vergi (CD/PD) (docs/DIGER_BEYANLAR.md §2B-2C). Yalnız okur ve hesaplar.
import type { DB } from '../db/db.ts';
import { AppError, live } from '../db/db.ts';
import { todayLocalDate } from '../core/dates.ts';
import { LOSS_YEARS, SMALL_LIMIT, annualTax, isQuarter, isYear, lossExpired, quarterRange, realQuarter, smallQuarter } from '../core/vergi.ts';
import type { AnnualResult } from '../core/vergi.ts';
import { previewDepreciation } from './assets.ts';
import { profitLoss } from './statements.ts';
import { ANNUAL_FIELDS, bookChecks, euroText, incomeByClass, requireCompany, seal, taxInput, taxSettings, yearChecks } from './vergi-ayar.ts';
import type { AnnualAdj, Checks, QuarterInput, TaxLine, TaxPrepared, TaxSettings } from './vergi-ayar.ts';

/** 5310'daki tutar. Hesap başka programdan başka adla geldiyse yalnız bu programın vergi fişleri sayılır. */
function bookedTax(db: DB, companyId: number, from: string, to: string): number {
  return (db.prepare(`SELECT COALESCE(SUM(l.debit_cents - l.credit_cents),0) AS c FROM journal_lines l JOIN journal_entries e ON e.id = l.entry_id JOIN accounts a ON a.id = l.account_id
    WHERE e.company_id = ? AND a.code = '5310' AND a.type = 'expense' AND e.entry_date BETWEEN ? AND ? AND (a.source = 'plan' OR e.source_type = 'tax_payment' OR e.reverses_entry_id IN (SELECT id FROM journal_entries WHERE source_type = 'tax_payment'))`).get(companyId, from, to) as { c: number }).c;
}
const L = (key: string, label: string, sq: string, cents: number, field = true): TaxLine => ({ key, label, sq, cents, field });

/** kind 'rent' yalnız küçük gerçek kişinin ayrı kira beyanıdır (IR). */
export function prepareQuarter(db: DB, companyId: number, q: string, kind: 'quarter' | 'rent' = 'quarter', today = todayLocalDate()): TaxPrepared {
  if (!isQuarter(q)) throw new AppError(400, 'BAD_PERIOD', 'Dönem geçersiz');
  const co = requireCompany(db, companyId); const year = Number(q.slice(0, 4)); const { from, to, due } = quarterRange(q); const c: Checks = { errors: [], warnings: [] };
  yearChecks(year, c);
  const s = taxSettings(db, companyId, year); const lines: TaxLine[] = []; let payable = 0, pension = 0, needed = true; let form = '';
  if (!s) c.errors.push('Vergi ayarı yapılmadı');
  else {
    if (s.inherited) c.warnings.push(`${year} için ayrı vergi ayarı yok, ${s.year} yılının ayarı kullanıldı`);
    if (year < s.startYear) c.errors.push('Firma bu yıl henüz işe başlamamış görünüyor');
    bookChecks(db, companyId, from, to, today, c, 'warn');
    const { sums, missing } = incomeByClass(db, companyId, from, to, s.classes); const inp = taxInput<QuarterInput>(db, companyId, 'quarter', q);
    if (missing.length) c.errors.push(`Vergi sınıfı seçilmemiş gelir hesabı: ${missing.join(', ')}`);
    if (kind === 'rent') {
      form = 'IR'; needed = s.form === 'person' && s.regime === 'small' && (sums.rent !== 0 || Object.values(s.classes).includes('rent'));
      if (needed) payable = rentLines(sums.rent, inp, lines, c);
    } else if (s.regime === 'small') { form = s.form === 'company' ? 'QS' : 'IS'; ({ payable, pension } = small(db, companyId, year, to, s, sums, inp, lines, c)); }
    else { form = s.form === 'company' ? 'QL' : 'IL'; ({ payable, pension } = real(db, companyId, q, to, s, inp, lines, c)); }
  }
  return seal(companyId, co.taxId, { kind, period: q, form, due, needed, lines, rows: [], payable, pension, regime: s?.regime ?? null, errors: needed ? c.errors : [], warnings: needed ? c.warnings : [] });
}
function rentLines(rent: number, inp: QuarterInput | null, lines: TaxLine[], c: Checks): number {
  if (rent < 0) { c.errors.push('Bu çeyrekte kira geliri eksi; defteri kontrol edin'); return 0; }
  const r = smallQuarter({ trade: 0, service: 0, rent }); const held = inp?.rentWithheld ?? null;
  if (rent > 0 && held === null) c.errors.push('Kiracının kestiği vergiyi yazın (yoksa 0)');
  const net = Math.max(0, r.rent9 - (held ?? 0));
  if ((held ?? 0) > r.rent9) c.warnings.push('Kiracının kestiği vergi, kiranın vergisinden fazla; fazlası bu çeyrekte düşülmez');
  lines.push(L('rentGross', 'Brüt kira geliri', 'Të ardhurat bruto nga qiraja', rent), L('rentTax', 'Kiranın vergisi (%9)', 'Tatimi në qira (9%)', r.rent9), L('rentWithheld', 'Kiracının kestiği vergi', 'Tatimi i mbajtur nga qiramarrësi', held ?? 0), L('rentPay', 'Kira için ödenecek', 'Tatimi në qira për pagesë', net));
  return net;
}
function ownerPension(s: TaxSettings, inp: QuarterInput | null, lines: TaxLine[], c: Checks): number {
  if (s.form !== 'person') return 0;
  if (inp?.ownerPension == null) c.errors.push('İşletme sahibinin bu çeyrekteki emeklilik katkısını yazın (yoksa 0)');
  const p = inp?.ownerPension ?? 0; lines.push(L('ownerPension', 'İşletme sahibinin emeklilik katkısı', 'Kontributi pensional i të vetëpunësuarit', p));
  return p;
}
function small(db: DB, companyId: number, year: number, to: string, s: TaxSettings, sums: { trade: number; service: number; rent: number; exempt: number }, inp: QuarterInput | null, lines: TaxLine[], c: Checks): { payable: number; pension: number } {
  if (sums.trade < 0 || sums.service < 0) { c.errors.push('Bu çeyrekte gelir eksi; defteri kontrol edin'); return { payable: 0, pension: 0 }; }
  const y = incomeByClass(db, companyId, `${year}-01-01`, to, s.classes).sums; const turnover = y.trade + y.service + (s.form === 'company' ? y.rent : 0);
  if (turnover > SMALL_LIMIT[s.form]) c.errors.push(`Yılın geliri ${euroText(turnover)} oldu, küçük mükellef sınırı ${euroText(SMALL_LIMIT[s.form])}. Vergi ayarında gerçek usule geçin`);
  else if (turnover * 5 > SMALL_LIMIT[s.form] * 4) c.warnings.push(`Yılın geliri küçük mükellef sınırına yaklaştı (${euroText(turnover)})`);
  const r = smallQuarter({ trade: sums.trade, service: sums.service, rent: 0 });
  lines.push(L('trade', 'Ticaret, taşıma, tarım geliri', 'Të ardhurat nga tregtia, transporti, bujqësia', sums.trade), L('tradeTax', 'Ticaret vergisi (%3)', 'Tatimi 3%', r.trade3), L('service', 'Hizmet ve meslek geliri', 'Të ardhurat nga shërbimet dhe profesionet', sums.service), L('serviceTax', 'Hizmet vergisi (%9)', 'Tatimi 9%', r.service9), L('businessTax', 'İşletme vergisi', 'Tatimi në biznes', r.business));
  if (r.minimum) c.warnings.push('En az vergi 37,50 € uygulandı');
  if (r.minimum && sums.trade > 0 && sums.service > 0) c.warnings.push('İki faaliyet birlikte: en az vergi toplam için bir kez sayıldı, muhasebeci teyit etsin');
  const rent = s.form === 'company' && sums.rent !== 0 ? rentLines(sums.rent, inp, lines, c) : 0;
  const pension = ownerPension(s, inp, lines, c); const payable = r.business + rent + pension;
  if (payable === 0) c.warnings.push('Ödenecek vergi yok, beyan yine de verilir');
  lines.push(L('payable', 'Ödenecek toplam', 'Gjithsej për pagesë', payable));
  return { payable, pension };
}
function real(db: DB, companyId: number, q: string, to: string, s: TaxSettings, inp: QuarterInput | null, lines: TaxLine[], c: Checks): { payable: number; pension: number } {
  const year = q.slice(0, 4); const est = s.method === 'estimate';
  if (est && inp?.expectedProfit == null) c.errors.push('Yılın beklenen vergilendirilecek kârını yazın (zarar bekleniyorsa 0)');
  if (!est && inp?.priorTax == null) c.errors.push('Önceki yılın kurumlar/gelir vergisini yazın');
  if (inp?.withheld == null) c.errors.push('Bu çeyrekte başkasının sizden kestiği vergiyi yazın (yoksa 0)');
  if (!est && s.startYear >= Number(year)) c.errors.push('İşe başlanan yılda önceki yıl vergisine göre avans hesaplanamaz; tahmin yolunu seçin');
  if (!est && inp?.priorLoss) c.errors.push('Önceki yıl zararla kapandıysa önceki yıl vergisine göre avans hesaplanamaz; tahmin yolunu seçin');
  const r = realQuarter(s.form, s.method, inp?.expectedProfit ?? 0, inp?.priorTax ?? 0); const held = inp?.withheld ?? 0; const tax = Math.max(0, r.quarter - held);
  if (est) {
    const n = Number(q[6]); const run = Math.round(((profitLoss(db, companyId, `${year}-01-01`, to).result + bookedTax(db, companyId, `${year}-01-01`, to)) * 4) / n);
    if (run > 0 && (inp?.expectedProfit ?? 0) * 5 < run * 4) c.warnings.push(`Defterdeki gidişe göre yıllık kâr ${euroText(run)} olur; beklenen kâr bunun %80'inden az. Eksik avans için faiz çıkabilir`);
    lines.push(L('expectedProfit', 'Yılın beklenen kârı', 'Fitimi i pritur vjetor', inp?.expectedProfit ?? 0), L('yearTax', 'Yılın tahmini vergisi', 'Tatimi vjetor i vlerësuar', r.yearTax));
  } else lines.push(L('priorTax', 'Önceki yılın vergisi', 'Tatimi i vitit paraprak', inp?.priorTax ?? 0), L('prior110', 'Önceki yıl vergisinin %110\'u', '110% e tatimit të vitit paraprak', r.yearTax));
  lines.push(L('quarterTax', 'Çeyreğin payı (1/4)', 'Kësti tremujor (1/4)', r.quarter), L('withheld', 'Bu çeyrekte kesilen vergi', 'Tatimi i mbajtur në burim', held), L('advance', 'Ödenecek avans', 'Kësti për pagesë', tax));
  const pension = ownerPension(s, inp, lines, c); lines.push(L('payable', 'Ödenecek toplam', 'Gjithsej për pagesë', tax + pension));
  return { payable: tax + pension, pension };
}

export interface AnnualPrepared extends TaxPrepared { result: AnnualResult | null; advancesInBooks: number }
export function prepareAnnual(db: DB, companyId: number, y: string, today = todayLocalDate()): AnnualPrepared {
  if (!isYear(y)) throw new AppError(400, 'BAD_PERIOD', 'Dönem geçersiz');
  const co = requireCompany(db, companyId); const year = Number(y), from = `${y}-01-01`, to = `${y}-12-31`; const c: Checks = { errors: [], warnings: [] };
  yearChecks(year, c); const s = taxSettings(db, companyId, year); const lines: TaxLine[] = []; let result: AnnualResult | null = null, advancesInBooks = 0; const needed = s?.regime !== 'small';
  const form = s?.form === 'person' ? 'PD' : s ? 'CD' : '';
  if (!s) c.errors.push('Vergi ayarı yapılmadı');
  else if (needed) {
    if (s.inherited) c.warnings.push(`${year} için ayrı vergi ayarı yok, ${s.year} yılının ayarı kullanıldı`);
    if (year < s.startYear) c.errors.push('Firma bu yıl henüz işe başlamamış görünüyor');
    bookChecks(db, companyId, from, to, today, c);
    const pl = profitLoss(db, companyId, from, to); if (pl.unclassified) c.errors.push(`Türü belirsiz ${pl.unclassified} hesap var; Defter bölümünden türünü seçin`);
    const undecided = (db.prepare(`SELECT COUNT(*) AS n FROM invoices i WHERE company_id = ? AND invoice_date BETWEEN ? AND ? AND COALESCE(vat_rule, vat_treatment) = 'suspect' AND ${live('i')}`).get(companyId, from, to) as { n: number }).n;
    if (undecided) c.errors.push(`${undecided} faturanın KDV kararı verilmedi`);
    const dep = previewDepreciation(db, companyId, today); if (dep && dep.year <= year && dep.lines.length) c.errors.push(`${dep.year} yılının amortismanı yazılmadı`);
    const a = taxInput<AnnualAdj>(db, companyId, 'annual', y);
    if (!a) c.errors.push('Yıl sonu bilgilerini kaydedin (olmayanlar boş kalabilir)');
    if (a && s.form === 'person' && a.ownerPension === null) c.errors.push('İşletme sahibinin yıl içindeki emeklilik katkısını yazın (yoksa 0)');
    const v = Object.fromEntries(ANNUAL_FIELDS.map((k) => [k, a?.[k] ?? 0])) as Record<(typeof ANNUAL_FIELDS)[number], number>; const losses = a?.losses ?? [];
    for (const l of losses) if (lossExpired(s.form, l.year, year)) c.errors.push(`${l.year} zararının süresi doldu (${LOSS_YEARS[s.form]} yıl); listeden çıkarın`);
    if (v.foreignProfit > 0 !== v.foreignTax > 0) c.warnings.push('Yurt dışı kâr ve yurt dışında ödenen vergi birlikte yazılır; biri eksikse mahsup yapılmaz');
    if (s.form === 'company' && v.ownerPension) c.errors.push('Sahibin emeklilik katkısı yalnız gerçek kişide yazılır');
    advancesInBooks = (db.prepare(`SELECT COALESCE(SUM(tax_cents),0) AS n FROM tax_payments i WHERE company_id = ? AND kind = 'quarter' AND period LIKE ? AND ${live('i')}`).get(companyId, `${y}-Q%`) as { n: number }).n;
    const booked = bookedTax(db, companyId, from, to);
    result = annualTax({ form: s.form, year, profit: pl.result, bookedTax: booked, grossIncome: pl.totalIncome, foreignProfit: v.foreignProfit, otherIncome: v.otherIncome, exempt: v.exempt, nonDeductible: v.nonDeductible, representation: v.representation, donations: v.donations, allowance: v.allowance, ownerPension: v.ownerPension, losses, foreignTax: v.foreignTax, withheld: v.withheld, advances: advancesInBooks + v.advancesOutside, priorExcess: v.priorExcess });
    const r = result;
    lines.push(L('income', 'Toplam gelir', 'Të ardhurat gjithsej', pl.totalIncome), L('expense', 'Defterdeki gider', 'Shpenzimet sipas librave', pl.totalExpense), L('profit', 'Defterdeki sonuç', 'Rezultati sipas librave', pl.result),
      L('bookedTax', 'Giderdeki gelir vergisi (geri eklenir)', 'Tatimi në fitim në shpenzime (shtohet)', booked), L('otherIncome', 'Eklenecek diğer gelir', 'Të ardhura të tjera për t\'u shtuar', v.otherIncome), L('nonDeductible', 'İndirilemeyen giderler', 'Shpenzimet e palejuara', v.nonDeductible),
      L('repExcess', 'Temsil giderinin sınırı aşan kısmı', 'Përfaqësimi mbi kufirin', r.repExcess), L('donationExcess', 'Bağışın sınırı aşan kısmı', 'Donacionet mbi kufirin', r.donationExcess), L('exempt', 'Vergi dışı gelir', 'Të ardhurat e liruara', v.exempt), L('allowance', 'Yeni varlık için ek indirim (%10)', 'Zbritja e veçantë 10%', v.allowance));
    if (s.form === 'person') lines.push(L('ownerPension', 'İşletme sahibinin emeklilik katkısı', 'Kontributi pensional i të vetëpunësuarit', v.ownerPension));
    lines.push(L('adjusted', 'Düzeltilmiş kâr', 'Fitimi i rregulluar', r.adjusted), L('lossUsed', 'Düşülen geçmiş yıl zararı', 'Humbjet e bartura', r.lossUsed), L('taxable', 'Vergiye esas kâr', 'Fitimi i tatueshëm', r.taxable), L('tax', 'Yılın vergisi', 'Tatimi vjetor', r.tax),
      L('foreignCredit', 'Yurt dışında ödenen verginin mahsubu', 'Kreditimi i tatimit të huaj', r.foreignCredit), L('withheld', 'Başkalarının kestiği vergi', 'Tatimi i mbajtur nga të tjerët', v.withheld), L('advances', 'Yıl içinde ödenen avans', 'Këstet e paguara', advancesInBooks + v.advancesOutside), L('priorExcess', 'Önceki yıldan fazla ödeme', 'Mbipagesa e bartur', v.priorExcess),
      L('payable', 'Ödenecek vergi', 'Tatimi për pagesë', r.payable), L('excess', 'Fazla ödeme', 'Mbipagesa', r.excess));
    if (r.newLoss) c.warnings.push(`Yıl ${euroText(r.newLoss)} zararla kapandı; en çok ${LOSS_YEARS[s.form]} yıl sonraya taşınır`);
    if (r.excess) c.warnings.push('Fazla ödeme çıktı: iade istenebilir ya da sonraki yıla taşınır');
    if (pl.result > 0 && v.representation === 0 && v.donations === 0 && v.nonDeductible === 0) c.warnings.push('Temsil, bağış ve indirilemeyen gider yazılmadı; gerçekten yoksa sorun değil');
  }
  return { ...seal(companyId, co.taxId, { kind: 'annual', period: y, form, due: `${year + 1}-03-31`, needed, lines, rows: [], payable: result?.payable ?? 0, pension: 0, regime: s?.regime ?? null, errors: needed ? c.errors : [], warnings: needed ? c.warnings : [] }), result, advancesInBooks };
}
