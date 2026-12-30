// Eski programdan geçiş: önizleme, kayıt, denetim, geri alma (docs/VERI_AKTARIMI_V7.md). Her dosya tek işlemde ya tam alınır ya hiç.
import { createHash } from 'node:crypto';
import { gunzipSync, gzipSync } from 'node:zlib';
import type { DB } from '../db/db.ts';
import { AppError, live, nowIso, tx } from '../db/db.ts';
import { SPEC, decideFormat, eur, groupOf, looksOpening, parseAssets, parseEmployees, parseJournal, parseMizan, parseParties, suggest } from '../core/aktarim.ts';
import type { FileKind, Target } from '../core/aktarim.ts';
import { addMonths, isValidDate, periodOf, todayLocalDate, yearOf } from '../core/dates.ts';
import { normalizeName } from '../core/keys.ts';
import { ACCOUNT_CODES as A, ASSET_ACCOUNTS, DEMO_PLAN } from '../core/ledger.ts';
import type { MoneyFormat } from '../core/money.ts';
import { lastDayOf } from '../core/payroll.ts';
import type { Mapping } from '../import/mapping.ts';
import type { Table } from '../import/table.ts';
import { ACCOUNT_TYPES } from './accounts.ts';
import { addOpeningAsset, cancelOpeningAsset } from './assets.ts';
import { appendAudit } from './audit.ts';
import { accountByCode, isPeriodLocked, postEntry, reconcileLedger, reverseEntry, setPeriodLock, systemAccount } from './ledger.ts';
import { saveEmployee } from './payroll.ts';

const conflict = (code: string, m: string, d?: unknown): never => { throw new AppError(409, code, m, d); };
const tr = (d: string): string => d.split('-').reverse().join('.');

// ---- Ayar ----
export interface Setup { cutoff: string; sourceName: string; completedAt: string | null; lockedPeriods: string[] }
export function getSetup(db: DB, companyId: number): Setup | null {
  const r = db.prepare('SELECT cutoff, source_name AS sourceName, completed_at AS completedAt, locked_periods AS l FROM transfer_setup WHERE company_id = ?').get(companyId) as { cutoff: string; sourceName: string; completedAt: string | null; l: string } | undefined;
  return r ? { cutoff: r.cutoff, sourceName: r.sourceName, completedAt: r.completedAt, lockedPeriods: JSON.parse(r.l) as string[] } : null;
}
function mustCompany(db: DB, companyId: number): void { if (!db.prepare('SELECT 1 FROM companies WHERE id = ? AND deleted_at IS NULL').get(companyId)) throw new AppError(404, 'NOT_FOUND', 'Firma bulunamadı'); }
function mustSetup(db: DB, companyId: number): Setup { mustCompany(db, companyId); return getSetup(db, companyId) ?? conflict('NO_SETUP', 'Önce geçiş tarihini kaydedin'); }
export function saveSetup(db: DB, userId: number, companyId: number, cutoff: string, sourceName: string, today = todayLocalDate()): void {
  if (!isValidDate(cutoff) || cutoff > today) throw new AppError(422, 'BAD_DATE', 'Geçiş tarihi geçersiz ya da gelecekte');
  if (cutoff !== lastDayOf(periodOf(cutoff))) throw new AppError(422, 'NOT_MONTH_END', 'Geçiş tarihi ayın son günü olmalı; KDV beyanı aylık olduğu için ay ortasında geçilmez');
  tx(db, () => {
    mustCompany(db, companyId); const old = getSetup(db, companyId); if (old?.completedAt) conflict('COMPLETED', 'Geçiş tamamlanmış; değiştirmek için önce yeniden açın');
    if (old && old.cutoff !== cutoff && liveBatches(db, companyId).length) conflict('HAS_FILES', 'Dosya aktarılmış; geçiş tarihini değiştirmek için önce dosyaları geri alın');
    db.prepare('INSERT INTO transfer_setup (company_id, cutoff, source_name, updated_by, updated_at) VALUES (?,?,?,?,?) ON CONFLICT(company_id) DO UPDATE SET cutoff = excluded.cutoff, source_name = excluded.source_name, updated_by = excluded.updated_by, updated_at = excluded.updated_at').run(companyId, cutoff, sourceName.trim().slice(0, 80), userId, nowIso());
    appendAudit(db, companyId, 'TRANSFER_SETUP', { by: userId, cutoff });
  });
}

// ---- Dosyalar ----
export interface Batch { id: number; kind: FileKind; filename: string; from: string; to: string; count: number; total: number; createdAt: string }
const liveBatches = (db: DB, companyId: number, ...kinds: FileKind[]): Batch[] => (db.prepare('SELECT id, kind, filename, from_date AS "from", to_date AS "to", item_count AS count, total_cents AS total, created_at AS createdAt FROM transfer_batches WHERE company_id = ? AND undone_at IS NULL ORDER BY id').all(companyId) as unknown as Batch[]).filter((b) => !kinds.length || kinds.includes(b.kind));
const LIVE_ENTRY = 'NOT EXISTS (SELECT 1 FROM journal_entries r WHERE r.reverses_entry_id = e.id)';
/** Aktarılan canlı fişlerin hesap bakiyeleri (borç − alacak). Eski açılış ekranından girilen açılış da sayılır. */
function basis(db: DB, companyId: number): Map<string, { id: number; name: string; net: number }> {
  return new Map((db.prepare(`SELECT a.id, a.code, a.name, SUM(l.debit_cents - l.credit_cents) AS net FROM journal_entries e JOIN journal_lines l ON l.entry_id = e.id JOIN accounts a ON a.id = l.account_id WHERE e.company_id = ? AND e.source_type IN ('opening','transfer') AND ${LIVE_ENTRY} GROUP BY a.id`).all(companyId) as Array<{ id: number; code: string; name: string; net: number }>).map((r) => [r.code, { id: r.id, name: r.name, net: r.net }]));
}
const net = (b: ReturnType<typeof basis>, code: string): number => b.get(code)?.net ?? 0;
const hasBasis = (db: DB, companyId: number): boolean => !!db.prepare(`SELECT 1 FROM journal_entries e WHERE company_id = ? AND source_type IN ('opening','transfer') AND ${LIVE_ENTRY}`).get(companyId);
/** Geçişten gelmeyen canlı fiş (Defteri'de girilmiş kayıt ya da eski açılış ekranı). */
const ownEntries = (db: DB, companyId: number, upTo = '9999-12-31'): number => (db.prepare(`SELECT COUNT(*) AS n FROM journal_entries e WHERE company_id = ? AND entry_date <= ? AND source_type NOT IN ('opening','transfer','reversal') AND ${LIVE_ENTRY}`).get(companyId, upTo) as { n: number }).n;
const openingEntry = (db: DB, companyId: number): string | null => (db.prepare(`SELECT entry_date AS d FROM journal_entries e WHERE company_id = ? AND source_type = 'opening' AND ${LIVE_ENTRY}`).get(companyId) as { d: string } | undefined)?.d ?? null;

// ---- Hesap eşleme (§2B) ----
export interface Group { group: string; name: string; codes: string[]; count: number; net: number; target: Target; from: 'kayit' | 'hafiza' | 'ad' | 'secim' | ''; note: string }
export type Decisions = Record<string, Target>;
const known = (db: DB, companyId: number): Map<string, { id: number; code: string }> => new Map((db.prepare('SELECT t.old_code AS o, a.id, a.code FROM transfer_accounts t JOIN accounts a ON a.id = t.account_id WHERE t.company_id = ? AND t.active = 1').all(companyId) as Array<{ o: string; id: number; code: string }>).map((r) => [r.o, { id: r.id, code: r.code }]));
function validTarget(db: DB, companyId: number, t: string): boolean {
  if (t.startsWith('new:')) return (ACCOUNT_TYPES as readonly string[]).includes(t.slice(4));
  const a = accountByCode(db, companyId, t); return a ? a.type !== 'unclassified' : DEMO_PLAN.some((p) => p.code === t);
}
/** Kendi koduyla açılacak hesap: aynı ad ve türdeki hesap yeniden kullanılır; kod başka hesapsa "E-" eklenir. */
function ownCode(db: DB, companyId: number, code: string, name: string, type: string): { code: string; id: number | null; retype: boolean } {
  for (const c of [code, `E-${code}`]) {
    const a = db.prepare('SELECT id, name, type, source FROM accounts WHERE company_id = ? AND code = ?').get(companyId, c) as { id: number; name: string; type: string; source: string } | undefined;
    if (!a) return { code: c, id: null, retype: false };
    if (a.type === type && normalizeName(a.name) === normalizeName(name)) return { code: c, id: a.id, retype: false };
    // Geri alınmış aktarımdan kalan boş hesap
    if (a.source === 'import' && !db.prepare(`SELECT 1 FROM journal_lines l JOIN journal_entries e ON e.id = l.entry_id WHERE l.account_id = ? AND e.source_type <> 'reversal' AND ${LIVE_ENTRY}`).get(a.id)) return { code: c, id: a.id, retype: true };
  }
  return conflict('CODE_TAKEN', `${code} kodu Defteri'de başka hesaplarda kullanılıyor; bu grup için var olan bir hesap seçin`);
}
function plan(db: DB, companyId: number, codes: Array<{ code: string; name: string; net: number | null }>, parents: Record<string, string>, d: Decisions, sourceName: string): Group[] {
  const k = known(db, companyId), src = normalizeName(sourceName), mem = db.prepare('SELECT target AS t FROM transfer_memory WHERE source_key = ? AND old_group = ?'); const by = new Map<string, Group & { any: boolean }>();
  for (const c of codes) {
    const g0 = groupOf(c.code), kn = k.get(c.code), key = kn ? `${g0}\u0000${kn.code}` : g0; let g = by.get(key);
    if (!g) { g = { group: g0, name: parents[g0] ?? c.name, codes: [], count: 0, net: 0, target: kn?.code ?? '', from: kn ? 'kayit' : '', note: '', any: false }; by.set(key, g); }
    g.codes.push(c.code); g.count++; if (c.net !== null) { g.net += c.net; g.any = true; }
  }
  return [...by.values()].map(({ any, ...g }) => {
    if (g.from !== 'kayit') {
      const saved = src ? (mem.get(src, g.group) as { t: string } | undefined)?.t : undefined, byName = suggest(g.name, any ? g.net : null, g.count), want = Object.hasOwn(d, g.group) ? d[g.group] as string : null;
      if (want !== null) { g.target = want !== '' && validTarget(db, companyId, want) ? want : ''; g.from = 'secim'; } else if (saved && validTarget(db, companyId, saved)) { g.target = saved; g.from = 'hafiza'; } else if (byName && validTarget(db, companyId, byName)) { g.target = byName; g.from = 'ad'; }
    }
    if (g.target.startsWith('new:') && g.from !== 'kayit') { const n = g.codes.filter((c) => { const nm = codes.find((x) => x.code === c)?.name || `Hesap ${c}`; return ownCode(db, companyId, c, nm, g.target.slice(4)).code !== c; }); if (n.length) g.note = `${n.slice(0, 3).join(', ')} kodu Defteri'de başka hesap; E-${n[0]} olarak açılır`; }
    return g;
  }).sort((a, b) => Number(a.target !== '') - Number(b.target !== '') || (a.group < b.group ? -1 : 1));
}
/** Kararları yazar; eski kod → hesap kimliği döner. */
function settle(db: DB, companyId: number, groups: Group[], names: Map<string, string>, sourceName: string): Map<string, number> {
  const open = groups.filter((g) => g.target === ''); if (open.length) throw new AppError(422, 'UNDECIDED', `${open.length} hesap grubu için karar verilmedi: ${open.slice(0, 5).map((g) => g.group).join(', ')}`);
  const out = new Map([...known(db, companyId)].map(([o, a]) => [o, a.id])), src = normalizeName(sourceName);
  const link = db.prepare('INSERT INTO transfer_accounts (company_id, old_code, account_id) VALUES (?,?,?) ON CONFLICT(company_id, old_code) DO UPDATE SET account_id = excluded.account_id, active = 1'), mem = db.prepare('INSERT INTO transfer_memory (source_key, old_group, target, updated_at) VALUES (?,?,?,?) ON CONFLICT(source_key, old_group) DO UPDATE SET target = excluded.target, updated_at = excluded.updated_at');
  for (const g of groups) {
    if (g.from === 'kayit') continue;
    for (const c of g.codes) {
      let id: number;
      if (g.target.startsWith('new:')) {
        const type = g.target.slice(4), name = (names.get(c) || `Hesap ${c}`).slice(0, 120), o = ownCode(db, companyId, c, name, type);
        if (o.id === null) id = Number(db.prepare("INSERT INTO accounts (company_id, code, name, type, source) VALUES (?,?,?,?,'import')").run(companyId, o.code, name, type).lastInsertRowid);
        else { id = o.id; if (o.retype) db.prepare('UPDATE accounts SET name = ?, type = ? WHERE id = ?').run(name, type, id); }
      } else id = DEMO_PLAN.some((p) => p.code === g.target) ? systemAccount(db, companyId, g.target) : (accountByCode(db, companyId, g.target) as { id: number }).id;
      link.run(companyId, c, id); out.set(c, id);
    }
    // Yalnız bütün firmalarda olan hesap ya da tür hatırlanır; firmaya özel hesap kodu başka firmaya önerilmez
    if (src && (g.target.startsWith('new:') || DEMO_PLAN.some((p) => p.code === g.target))) mem.run(src, g.group, g.target, nowIso());
  }
  return out;
}

// ---- Önizleme ----
export interface FileIn { table: Table; offset: number; mapping: Mapping<string>; fmt: MoneyFormat }
export interface Options { openingDate?: string; decisions?: Decisions; assetCode?: string; firstYear?: number | null }
export interface Difference { code: string; name: string; old: number; ours: number }
export interface Preview { kind: FileKind; needFormat: boolean; errors: string[]; warnings: string[]; count: number; total: number; from: string; to: string; groups: Group[]; undecided: number; differences: Difference[]; needAssetCode: boolean; needFirstYear: boolean; sample: Array<Record<string, string | number | null>> }
type Run = (userId: number, batchId: number) => void;

function build(db: DB, companyId: number, kind: FileKind, f: FileIn, o: Options, today: string): { p: Preview; run: Run } {
  const s = mustSetup(db, companyId), m = f.mapping; if (s.completedAt) conflict('COMPLETED', 'Geçiş tamamlanmış; değiştirmek için önce yeniden açın');
  const p: Preview = { kind, needFormat: false, errors: [], warnings: [], count: 0, total: 0, from: s.cutoff, to: s.cutoff, groups: [], undecided: 0, differences: [], needAssetCode: false, needFirstYear: false, sample: [] }; let run: Run = () => {};
  const fmt = decideFormat(f.table, m, kind, f.fmt); if (fmt === null) { p.needFormat = true; p.errors.push('Tutarlardaki nokta binlik mi ondalık mı belli değil; sayı biçimini seçin'); return { p, run }; }
  const batches = liveBatches(db, companyId), of = (...k: FileKind[]): Batch[] => batches.filter((b) => k.includes(b.kind)); const item = db.prepare('INSERT INTO transfer_items (batch_id, ref_id) VALUES (?,?)');
  const take = (r: { errors: string[]; warnings: string[] }): void => { p.errors.push(...r.errors); p.warnings.push(...r.warnings); };
  const before = (m2: string): void => { p.errors.unshift(m2); };
  const accounts = (codes: Array<{ code: string; name: string; net: number | null }>, parents: Record<string, string>): void => { p.groups = plan(db, companyId, codes, parents, o.decisions ?? {}, s.sourceName); p.undecided = p.groups.filter((g) => g.target === '').length; };

  if (kind === 'opening') {
    const z = parseMizan(f.table, f.offset, m, fmt); take(z); const date = o.openingDate || s.cutoff; p.from = p.to = date;
    if (!isValidDate(date) || date > s.cutoff) before('Mizanın tarihi geçersiz ya da geçiş tarihinden sonra');
    if (openingEntry(db, companyId)) before('Bu firmada zaten açılış fişi var');
    if (of('journal').length) before('Eski fişler aktarılmış; açılış mizanı onlardan önce alınır. Önce fiş dosyalarını geri alın');
    if (ownEntries(db, companyId)) before('Firmada Defteri\'de girilmiş fişler var; açılış mizanı ilk fişten önce alınmalı');
    p.count = z.rows.length; p.total = z.debit; if (!p.errors.length) accounts(z.rows, z.parents);
    p.sample = z.rows.slice(0, 300).map((r) => ({ code: r.code, name: r.name, debit: Math.max(r.net, 0), credit: Math.max(-r.net, 0) }));
    run = (userId, batchId) => {
      const ids = settle(db, companyId, p.groups, new Map(z.rows.map((r) => [r.code, r.name])), s.sourceName);
      const e = postEntry(db, { companyId, userId, date, sourceType: 'opening', description: 'Açılış bakiyeleri (eski programdan)', lines: z.rows.map((r) => ({ accountId: ids.get(r.code) as number, debitCents: Math.max(r.net, 0), creditCents: Math.max(-r.net, 0), memo: `${r.code} ${r.name}`.trim() })) }); item.run(batchId, e.entryId);
    };
  } else if (kind === 'journal') {
    const j = parseJournal(f.table, f.offset, m, fmt); take(j); const open = openingEntry(db, companyId), prev = of('journal').at(-1);
    if (j.vouchers.length) {
      p.from = j.from; p.to = j.to;
      if (j.to > s.cutoff) before(`Dosyada geçiş tarihinden (${tr(s.cutoff)}) sonraki fişler var; son fiş ${tr(j.to)}`);
      if (open && j.from <= open) before(`Dosyada açılış mizanının tarihinden (${tr(open)}) önceki ya da aynı günkü fişler var; onlar mizanın içindedir`);
      if (prev && j.from <= prev.to) before(`Önceki fiş dosyası ${tr(prev.to)} gününe kadar alınmış; bu dosya daha sonra başlamalı`);
      const oz = j.vouchers.find(looksOpening); if (oz && (open || prev)) before(`${oz.no || tr(oz.date)} fişi açılış fişine benziyor; açılış zaten kayıtlı. Bu fişi dosyadan çıkarın`);
      if (!open && !prev && !oz) p.warnings.push('Açılış mizanı alınmadı. Firma bu tarihten önce de çalışıyorsa önce açılış mizanını alın.');
      const names = new Map((db.prepare('SELECT t.old_code AS o, a.name AS n FROM transfer_accounts t JOIN accounts a ON a.id = t.account_id WHERE t.company_id = ? AND t.active = 1').all(companyId) as Array<{ o: string; n: string }>).map((r) => [r.o, r.n])), sums = new Map<string, number>();
      for (const v of j.vouchers) for (const l of v.lines) sums.set(l.code, (sums.get(l.code) ?? 0) + l.debit - l.credit);
      if (ownEntries(db, companyId)) before('Firmada Defteri\'de girilmiş fişler var; eski fişler ilk fişten önce alınmalı');
      if (!p.errors.length) accounts([...sums].map(([code]) => ({ code, name: j.names[code] ?? names.get(code) ?? '', net: null })), {});
      for (const g of p.groups) g.net = g.codes.reduce((x, c) => x + (sums.get(c) ?? 0), 0);
    }
    p.count = j.vouchers.length; p.total = j.total; p.sample = j.vouchers.slice(0, 200).map((v) => ({ date: v.date, no: v.no, desc: v.desc, lines: v.lines.length, total: v.total }));
    run = (userId, batchId) => {
      const ids = settle(db, companyId, p.groups, new Map(Object.entries(j.names)), s.sourceName);
      for (const v of j.vouchers) { const e = postEntry(db, { companyId, userId, date: v.date, sourceType: 'transfer', description: `${v.desc || 'Eski programdan'}${v.no ? ` (eski no ${v.no})` : ''}`, lines: v.lines.map((l) => ({ accountId: ids.get(l.code) as number, debitCents: l.debit, creditCents: l.credit, memo: l.code })) }); item.run(batchId, e.entryId); }
    };
  } else if (kind === 'check') {
    const z = parseMizan(f.table, f.offset, m, fmt); take(z); if (!hasBasis(db, companyId)) before('Önce açılış mizanını ya da eski fişleri alın');
    if (!p.errors.length) {
      const k = known(db, companyId), ours = basis(db, companyId), old = new Map<string, { name: string; net: number }>();
      for (const r of z.rows) { const code = k.get(r.code)?.code ?? `? ${r.code}`, x = old.get(code) ?? { name: ours.get(code)?.name ?? r.name, net: 0 }; x.net += r.net; old.set(code, x); }
      for (const code of [...new Set([...old.keys(), ...ours.keys()])].sort()) { const a = old.get(code)?.net ?? 0, b = net(ours, code); if (a !== b) p.differences.push({ code: code.replace('? ', ''), name: old.get(code)?.name ?? ours.get(code)?.name ?? '', old: a, ours: b }); }
      if (p.differences.length) before(`${p.differences.length} hesabın bakiyesi eski programdakinden farklı`);
    }
    p.count = z.rows.length; p.total = z.debit;
  } else if (kind === 'customers' || kind === 'suppliers') {
    const dir = kind === 'customers' ? 'in' as const : 'out' as const, z = parseParties(f.table, f.offset, m, fmt, dir, s.cutoff); take(z); const code = dir === 'in' ? A.receivables : A.payables, led = net(basis(db, companyId), code) * (dir === 'in' ? 1 : -1);
    if (of(kind).length) before('Bu liste zaten alınmış; yenisini almak için önce eskisini geri alın');
    if (!hasBasis(db, companyId)) before('Önce açılış mizanını ya da eski fişleri alın'); else if (!z.errors.length && z.total !== led) before(`Liste toplamı ${eur(z.total)}, defterdeki ${code} hesabı ${eur(led)}; fark ${eur(z.total - led)}. Eksik ya da fazla kişi var, ya da mizandaki bir hesap ${code} hesabına bağlanmamış`);
    p.count = z.rows.length; p.total = z.total; p.sample = z.rows.slice(0, 300).map((r) => ({ name: r.name, taxId: r.taxId, docNo: r.docNo, date: r.date, amount: r.amount }));
    const ins = db.prepare('INSERT INTO opening_parties (batch_id, company_id, direction, party_key, party_name, tax_id, doc_no, doc_date, amount_cents) VALUES (?,?,?,?,?,?,?,?,?)');
    run = (_u, batchId) => { for (const r of z.rows) ins.run(batchId, companyId, dir, r.key, r.name, r.taxId, r.docNo, r.date, r.amount); };
  } else if (kind === 'assets') {
    const z = parseAssets(f.table, f.offset, m, fmt, s.cutoff); take(z); const k = known(db, companyId), y = yearOf(s.cutoff); let first = y + 1;
    if (of(kind).length) before('Bu liste zaten alınmış; yenisini almak için önce eskisini geri alın');
    if (!s.cutoff.endsWith('-12-31')) { if (o.firstYear === y || o.firstYear === y + 1) first = o.firstYear; else { p.needFirstYear = true; } }
    const rows = z.rows.map((r) => ({ ...r, acc: ASSET_ACCOUNTS[k.get(r.code)?.code ?? ''] !== undefined ? k.get(r.code)?.code as string : o.assetCode && ASSET_ACCOUNTS[o.assetCode] !== undefined ? o.assetCode : '' }));
    p.needAssetCode = rows.some((r) => r.acc === '') || Boolean(o.assetCode); // seçildikten sonra da değiştirilebilsin
    if (!z.errors.length && !hasBasis(db, companyId)) before('Önce açılış mizanını ya da eski fişleri alın');
    else if (!z.errors.length && rows.every((r) => r.acc !== '')) {
      const b = basis(db, companyId); for (const c of Object.keys(ASSET_ACCOUNTS)) { const list = rows.filter((r) => r.acc === c).reduce((x, r) => x + r.cost, 0), led = net(b, c); if (list !== led) p.errors.push(`${c} hesabı: listede ${eur(list)}, defterde ${eur(led)}`); }
      const led = -net(b, A.accumulated); if (z.accum !== led) p.errors.push(`Birikmiş amortisman: listede ${eur(z.accum)}, defterde ${eur(led)}`);
      for (const r of rows) if (r.accum > 0 && first === yearOf(r.inUse)) { p.errors.push(`Satır ${r.row}: bu yıl alınan demirbaşta birikmiş amortisman var; amortisman başlangıcını ${first + 1} seçin`); break; }
    }
    p.count = rows.length; p.total = z.cost; p.sample = rows.slice(0, 300).map((r) => ({ name: r.name, code: r.acc, date: r.inUse, cost: r.cost, accum: r.accum }));
    run = (userId, batchId) => { for (const r of rows) item.run(batchId, addOpeningAsset(db, userId, companyId, { code: r.acc, name: r.name, inUse: r.inUse, costCents: r.cost, accumCents: r.accum, firstYear: Math.max(first, yearOf(r.inUse)), ...(r.acc === '1540' && r.years ? { rateBp: Math.ceil(10_000 / Math.min(r.years, 20)) } : {}) }, today).id); };
  } else {
    const z = parseEmployees(f.table, f.offset, m, fmt); take(z); const have = db.prepare('SELECT 1 FROM employees WHERE company_id = ? AND personal_no = ? AND cancelled_at IS NULL'), fresh = z.rows.filter((r) => !have.get(companyId, r.personalNo));
    if (z.rows.length && !fresh.length) before('Bu dosyadaki çalışanların hepsi zaten kayıtlı'); else if (fresh.length < z.rows.length) p.warnings.push(`${z.rows.length - fresh.length} çalışan zaten kayıtlı, atlanacak.`);
    p.count = fresh.length; p.total = fresh.reduce((x, r) => x + r.gross, 0); p.sample = fresh.slice(0, 300).map((r) => ({ name: `${r.firstName} ${r.lastName}`, personalNo: r.personalNo, birth: r.birthDate, start: r.startDate, end: r.endDate, gross: r.gross, hours: r.hours }));
    run = (userId, batchId) => { for (const r of fresh) { try { item.run(batchId, saveEmployee(db, userId, companyId, null, { firstName: r.firstName, lastName: r.lastName, personalNo: r.personalNo, birthDate: r.birthDate, startDate: r.startDate, endDate: r.endDate, grossCents: r.gross, weeklyHours: r.hours, primary: true, pension: true, taxable: true }, today).id); } catch (e) { if (e instanceof AppError) throw new AppError(e.status, e.code, `Satır ${r.row}: ${e.message}`); throw e; } } };
  }
  return { p, run };
}
export const previewTransfer = (db: DB, companyId: number, kind: FileKind, f: FileIn, o: Options, today = todayLocalDate()): Preview => build(db, companyId, kind, f, o, today).p;
export function importTransfer(db: DB, userId: number, companyId: number, kind: FileKind, f: FileIn, o: Options, filename: string, buf: Buffer, want: { count: number; total: number }, today = todayLocalDate()): { batchId: number; count: number; total: number } {
  return tx(db, () => {
    const { p, run } = build(db, companyId, kind, f, o, today); if (p.errors.length) throw new AppError(422, 'TRANSFER_FILE', p.errors[0] as string, p.errors);
    if (p.needAssetCode && !o.assetCode) throw new AppError(422, 'NEED_CLASS', 'Demirbaşların sınıfını seçin'); if (p.needFirstYear) throw new AppError(422, 'NEED_YEAR', 'Amortismanın Defteri\'de başlayacağı yılı seçin');
    if (p.count !== want.count || p.total !== want.total) conflict('CHANGED', 'Kayıtlar önizlemeden sonra değişti; yeniden önizleyin');
    const sha = createHash('sha256').update(buf).digest('hex');
    const batchId = Number(db.prepare('INSERT INTO transfer_batches (company_id, kind, filename, sha256, file, from_date, to_date, item_count, total_cents, created_by, created_at) VALUES (?,?,?,?,?,?,?,?,?,?,?)').run(companyId, kind, filename.slice(0, 200), sha, gzipSync(buf), p.from, p.to, p.count, p.total, userId, nowIso()).lastInsertRowid);
    run(userId, batchId); appendAudit(db, companyId, 'TRANSFER_IMPORTED', { by: userId, batchId, kind, fileSha256: sha, count: p.count, total: p.total }); return { batchId, count: p.count, total: p.total };
  });
}
export function transferFile(db: DB, companyId: number, batchId: number): { filename: string; data: Buffer } {
  const r = db.prepare('SELECT filename, file FROM transfer_batches WHERE id = ? AND company_id = ?').get(batchId, companyId) as { filename: string; file: Uint8Array } | undefined; if (!r) throw new AppError(404, 'NOT_FOUND', 'Dosya bulunamadı');
  return { filename: r.filename, data: gunzipSync(r.file) };
}

// ---- Geri alma (§2I) ----
export function undoTransfer(db: DB, userId: number, companyId: number, batchId: number): { undone: number } {
  return tx(db, () => {
    const s = mustSetup(db, companyId); if (s.completedAt) conflict('COMPLETED', 'Geçiş tamamlanmış; değiştirmek için önce yeniden açın');
    const b = db.prepare('SELECT kind, undone_at AS u, item_count AS n FROM transfer_batches WHERE id = ? AND company_id = ?').get(batchId, companyId) as { kind: FileKind; u: string | null; n: number } | undefined;
    if (!b) throw new AppError(404, 'NOT_FOUND', 'Dosya bulunamadı'); if (b.u) conflict('ALREADY_UNDONE', 'Bu dosya zaten geri alınmış');
    const refs = (db.prepare('SELECT ref_id AS r FROM transfer_items WHERE batch_id = ? ORDER BY ref_id').all(batchId) as Array<{ r: number }>).map((x) => x.r);
    if (b.kind === 'opening' || b.kind === 'journal') {
      const later = liveBatches(db, companyId).filter((x) => x.id !== batchId && (['customers', 'suppliers', 'assets'].includes(x.kind) || (x.kind === 'journal' && (b.kind === 'opening' || x.id > batchId))));
      if (later.length) conflict('LATER_FILES', `Önce sonradan alınan dosyaları geri alın: ${later.map((x) => x.filename).join(', ')}`);
      for (const id of refs) { const d = (db.prepare('SELECT entry_date AS d FROM journal_entries WHERE id = ?').get(id) as { d: string }).d; reverseEntry(db, userId, companyId, id, d, 'Geçiş dosyası geri alındı'); }
      db.prepare("UPDATE transfer_batches SET undone_at = ? WHERE company_id = ? AND kind = 'check' AND undone_at IS NULL").run(nowIso(), companyId); // karşılaştırma artık geçersiz
      if (!liveBatches(db, companyId, 'opening', 'journal').some((x) => x.id !== batchId)) db.prepare('UPDATE transfer_accounts SET active = 0 WHERE company_id = ?').run(companyId); // kararlar yeniden verilebilsin
    } else if (b.kind === 'customers' || b.kind === 'suppliers') {
      const paid = db.prepare(`SELECT party_name AS n FROM payments i WHERE company_id = ? AND direction = ? AND ${live('i')} AND party_key IN (SELECT party_key FROM opening_parties WHERE batch_id = ?) LIMIT 1`).get(companyId, b.kind === 'customers' ? 'in' : 'out', batchId) as { n: string } | undefined;
      if (paid) conflict('HAS_PAYMENTS', `${paid.n} için tahsilat ya da ödeme girilmiş; önce onu iptal edin`);
    } else if (b.kind === 'assets') { for (const id of refs) if (db.prepare('SELECT 1 FROM assets WHERE id = ? AND cancelled_at IS NULL').get(id)) cancelOpeningAsset(db, userId, companyId, id); }
    else if (b.kind === 'employees') for (const id of refs) { if (db.prepare('SELECT 1 FROM payroll_lines WHERE employee_id = ?').get(id)) conflict('HAS_PAYROLL', 'Bu listedeki bir çalışanın bordrosu yapılmış; geri alınamaz'); db.prepare('UPDATE employees SET cancelled_at = ? WHERE id = ? AND company_id = ?').run(nowIso(), id, companyId); }
    db.prepare('UPDATE transfer_batches SET undone_at = ? WHERE id = ?').run(nowIso(), batchId); appendAudit(db, companyId, 'TRANSFER_UNDONE', { by: userId, batchId, kind: b.kind }); return { undone: b.n };
  });
}

// ---- Durum ve tamamlama (§2H) ----
export interface TransferStatus { setup: Setup | null; suggestedCutoff: string; batches: Batch[]; problems: string[]; ready: boolean; needCheck: boolean; receivables: number; payables: number; assetCost: number; vat: number; targets: Array<{ code: string; name: string }> }
export function transferStatus(db: DB, companyId: number, today = todayLocalDate()): TransferStatus {
  mustCompany(db, companyId); const setup = getSetup(db, companyId), batches = liveBatches(db, companyId), b = basis(db, companyId), problems: string[] = [], last = (k: FileKind): Batch | undefined => batches.filter((x) => x.kind === k).at(-1);
  const rec = net(b, A.receivables), pay = -net(b, A.payables), cost = Object.keys(ASSET_ACCOUNTS).reduce((s, c) => s + net(b, c), 0), accum = -net(b, A.accumulated);
  const lastEntry = Math.max(last('opening')?.id ?? 0, last('journal')?.id ?? 0), needCheck = last('journal') !== undefined && (last('check')?.id ?? 0) < lastEntry;
  if (!hasBasis(db, companyId)) problems.push('Açılış mizanı ya da eski fişler alınmadı');
  else {
    const listed = (k: FileKind): number => last(k)?.total ?? 0;
    if (listed('customers') !== rec) problems.push(`Müşteri listesi eksik: defterde ${eur(rec)}, listede ${eur(listed('customers'))}`);
    if (listed('suppliers') !== pay) problems.push(`Satıcı listesi eksik: defterde ${eur(pay)}, listede ${eur(listed('suppliers'))}`);
    const cards = db.prepare("SELECT COALESCE(SUM(cost_cents),0) AS c, COALESCE(SUM(opening_accum_cents),0) AS a FROM assets WHERE company_id = ? AND entry_id IS NULL AND cancelled_at IS NULL").get(companyId) as { c: number; a: number };
    if (cards.c !== cost || cards.a !== accum) problems.push(`Demirbaş listesi eksik: defterde maliyet ${eur(cost)} ve birikmiş ${eur(accum)}, kartlarda ${eur(cards.c)} ve ${eur(cards.a)}`);
    if (needCheck) problems.push('Eski programın geçiş günündeki mizanıyla karşılaştırma yapılmadı');
    const own = setup ? ownEntries(db, companyId, setup.cutoff) : 0; if (own) problems.push(`Geçiş tarihinden önceki günlere Defteri'de girilmiş ${own} fiş var; eski programdakiyle iki kez sayılır`);
    const led = reconcileLedger(db, companyId); if (!led.ok) problems.push(`Defterde sorun var: ${led.problems[0]}`);
  }
  const lm = lastDayOf(addMonths(today.slice(0, 7), -1)), end = lastDayOf(today.slice(0, 7));
  return { setup, suggestedCutoff: end === today ? today : lm, batches, problems, ready: Boolean(setup) && !setup?.completedAt && problems.length === 0, needCheck, receivables: rec, payables: pay, assetCost: cost, vat: net(b, A.vatInput) + net(b, A.vatOutput),
    targets: db.prepare("SELECT code, name FROM accounts WHERE company_id = ? AND type <> 'unclassified' AND (source <> 'import' OR id IN (SELECT account_id FROM transfer_accounts WHERE company_id = ? AND active = 1)) ORDER BY code").all(companyId, companyId) as Array<{ code: string; name: string }> };
}
export function completeTransfer(db: DB, userId: number, companyId: number, today = todayLocalDate()): { locked: number } {
  return tx(db, () => {
    const s = mustSetup(db, companyId); if (s.completedAt) conflict('COMPLETED', 'Geçiş zaten tamamlanmış'); const st = transferStatus(db, companyId, today); if (!st.ready) throw new AppError(422, 'NOT_READY', st.problems[0] ?? 'Geçiş hazır değil', st.problems);
    const locked: string[] = [], end = periodOf(s.cutoff); for (let p = `${yearOf(s.cutoff) - 1}-01`; p <= end; p = addMonths(p, 1)) if (!isPeriodLocked(db, companyId, p)) { setPeriodLock(db, userId, companyId, p, true); locked.push(p); }
    db.prepare('UPDATE transfer_setup SET completed_at = ?, locked_periods = ? WHERE company_id = ?').run(nowIso(), JSON.stringify(locked), companyId); appendAudit(db, companyId, 'TRANSFER_COMPLETED', { by: userId, cutoff: s.cutoff, locked: locked.length }); return { locked: locked.length };
  });
}
export function reopenTransfer(db: DB, userId: number, companyId: number): void {
  tx(db, () => {
    const s = mustSetup(db, companyId); if (!s.completedAt) conflict('NOT_COMPLETED', 'Geçiş zaten açık');
    for (const p of s.lockedPeriods) if (isPeriodLocked(db, companyId, p)) setPeriodLock(db, userId, companyId, p, false);
    db.prepare("UPDATE transfer_setup SET completed_at = NULL, locked_periods = '[]' WHERE company_id = ?").run(companyId); appendAudit(db, companyId, 'TRANSFER_REOPENED', { by: userId });
  });
}
/** Boş örnek dosya: başlıklar tanınan adlardır. */
export function templateCsv(kind: FileKind, lang: 'tr' | 'sq' | 'en'): string {
  const skip = new Set(['net', 'debit', 'credit', 'fullName', ...(kind === 'journal' ? ['currency'] : [])]); const H: Record<string, string> = { code: 'Kodi', name: 'Emri', debitBal: 'Saldo debi', creditBal: 'Saldo kredi', date: 'Data', no: 'Nr.', debit: 'Debi', credit: 'Kredi', desc: 'Përshkrimi', taxId: 'NUI', amount: 'Saldo', docNo: 'Nr. faturës', currency: 'Valuta', inUse: 'Data e blerjes', cost: 'Kosto', accum: 'Amortizimi i akumuluar', years: 'Vitet', firstName: 'Emri', lastName: 'Mbiemri', personalNo: 'Numri personal', birthDate: 'Data e lindjes', startDate: 'Data e fillimit', endDate: 'Data e largimit', gross: 'Paga bruto', hours: 'Orët javore' };
  const T: Record<string, string> = { code: 'Hesap kodu', name: 'Ad', debitBal: 'Borç bakiye', creditBal: 'Alacak bakiye', date: 'Tarih', no: 'Fiş no', debit: 'Borç', credit: 'Alacak', desc: 'Açıklama', taxId: 'Vergi no', amount: 'Kalan tutar', docNo: 'Fatura no', currency: 'Para birimi', inUse: 'Alış tarihi', cost: 'Maliyet', accum: 'Birikmiş amortisman', years: 'Süre', firstName: 'Ad', lastName: 'Soyad', personalNo: 'Kişisel no', birthDate: 'Doğum tarihi', startDate: 'İşe giriş tarihi', endDate: 'İşten çıkış tarihi', gross: 'Brüt ücret', hours: 'Haftalık saat' };
  const E: Record<string, string> = { code: 'Account code', name: 'Name', debitBal: 'Debit balance', creditBal: 'Credit balance', date: 'Date', no: 'Voucher no', debit: 'Debit', credit: 'Credit', desc: 'Description', taxId: 'Tax ID', amount: 'Balance', docNo: 'Invoice no', currency: 'Currency', inUse: 'Purchase date', cost: 'Cost', accum: 'Accumulated depreciation', years: 'Years', firstName: 'First name', lastName: 'Last name', personalNo: 'Personal number', birthDate: 'Date of birth', startDate: 'Start date', endDate: 'End date', gross: 'Gross salary', hours: 'Weekly hours' };
  const L = { tr: T, sq: H, en: E }[lang], over: Record<string, string> = lang === 'tr' && (kind === 'customers' || kind === 'suppliers') ? { name: 'Ünvan' } : kind === 'journal' ? { name: { tr: 'Hesap adı', sq: 'Emri i llogarisë', en: 'Account name' }[lang] } : {};
  return `\uFEFF${Object.keys(SPEC[kind]).filter((k) => !skip.has(k) || (kind === 'journal' && (k === 'debit' || k === 'credit'))).map((k) => over[k] ?? L[k]).join(';')}\r\n`;
}
