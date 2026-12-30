import { createServer } from 'node:http';
import type { IncomingMessage, ServerResponse } from 'node:http';
import { randomBytes } from 'node:crypto';
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { openDb, AppError, once, tx } from './db/db.ts';
import type { DB } from './db/db.ts';
import { HTML_CSP, bearer, int, pathId, readBody, readJson, send, sendBuffer, sendError, str } from './http.ts';
import { authenticate, createCustomerLogin, deviceLogin, listCustomerLogins, resetCustomerPassword, setCustomerLoginDisabled, createInvite, createUser, login, logout, redeemInvite, requireDevice, requireUser, revokeDevice, revokeInvite } from './services/auth.ts';
import type { Actor } from './services/auth.ts';
import { updateCompany, applyCompanyImport, createCompany, listCompanies, previewCompanyImport, undoCompanyBatch } from './services/companies.ts';
import { BANK_FIELDS, COMPANY_FIELDS, SALES_FIELDS, TB_FIELDS, autoMap, validateMapping } from './import/mapping.ts';
import type { Mapping } from './import/mapping.ts';
import { readTable } from './import/table.ts';
import type { Table } from './import/table.ts';
import { applyOpening, previewOpening } from './services/opening.ts';
import { AutoExtractor } from './ocr/yerlesik.ts';
import type { Extractor } from './ocr/index.ts';
import { seedDemo } from './seed.ts';
import { buildPresentationPackage, openInvoiceDocument, searchInvoices } from './services/archive.ts';
import { extractDocument, listDocuments, readDocumentFile, rejectDocument, uploadDocument, MAX_UPLOAD_BYTES } from './services/documents.ts';
import { approveInvoice, checkInvoice, invoiceAsInput, listInvoices, supplierSuggestion } from './services/invoices.ts';
import type { InvoiceInput } from './services/invoices.ts';
import { listEntries, reconcileLedger, setPeriodLock, trialBalance } from './services/ledger.ts';
import { atkSummary, trialBalanceCsv, vatBookCsv, vatPurchaseBook } from './services/reports.ts';
import { verifyAuditChain } from './services/audit.ts';
import { createSale, listSales, salesBookCsv } from './services/sales.ts';
import type { SaleKind } from './services/sales.ts';
import { dailyAsInput, dailyGaps, importSales, listSaleBatches, previewSales, recordDaily, undoSalesImport } from './services/satis-kaynak.ts';
import { TillWatcher, LIMITS as TILL, dismissInbox, getFolder, importInbox, listInbox, previewInbox, removeFolder, setFolder } from './services/kasa-klasor.ts';
import { findSalesHeader } from './core/satis-dosya.ts';
import type { SalesField } from './core/satis-dosya.ts';
import { listPayments, partyBalances, recordPayment } from './services/payments.ts';
import { changeVatRule, postManual, voidEntry } from './services/corrections.ts';
import { companyStatus, overview, setNoSales, setVatCarry, vatReturn } from './services/closing.ts';
import { accountStatement, balanceSheet, plCsv, profitLoss } from './services/statements.ts';
import { ReadQueue } from './services/reader.ts';
import { closeRequest, createRequests, createRequest, listRequests } from './services/requests.ts';
import { parseMoney } from './core/money.ts';
import type { MoneyFormat } from './core/money.ts';
import { isValidDate } from './core/dates.ts';
import { RULES_VERSION } from './core/vat.ts';
import { addAccount, classifyAccount, listAccounts } from './services/accounts.ts';
import { search } from './services/search.ts';
import { changeEmail, userEmail, changePassword, confirmMfa, consumeCode, disableMfa, listUserSessions, mfaEnabled, revokeOtherSessions, startMfa } from './services/mfa.ts';
import { BackupService, loadBackupKey, recoveryCode } from './services/backup.ts';
import { RateLimiter, assertNetwork, clientIp, isLocalOffice, isLoopback, relayed, startupProblem } from './net.ts';
import type { NetPolicy } from './net.ts';
import { checkUserPassword } from './services/auth.ts';

import { getPayroll, listEmployees, payPayroll, payrollPeriods, postPayroll, previewPayroll, saveEmployee } from './services/payroll.ts';
import type { EmployeeInput, PayRow } from './services/payroll.ts';
import { answerAsk, clientFile, clientNews, clientSummary, createAsk, financeLogin, listAsks, requireFinance, setFinance } from './services/client.ts';
import { approveFiling, filingFile, listFilings, listTemplates, prepareFiling, recordReceipt, saveTemplate } from './services/atk.ts';
import type { FilingKind } from './services/atk.ts';
import { approveTax, listTaxFilings, listTaxPayments, payTax, prepareTax, recordTaxReceipt, taxFile, taxOpen } from './services/beyan-onay.ts';
import { approveStaff, saveStaffInfo, staffList } from './services/edi-calisan.ts';
import { addLease, certificates, endLease, listLeases, listWht, recordWht } from './services/stopaj.ts';
import { ANNUAL_FIELDS, QUARTER_FIELDS, incomeAccounts, saveTaxInput, saveTaxSettings, taxInput, taxSettings } from './services/vergi-ayar.ts';
import type { TaxKind } from './services/vergi-ayar.ts';
import type { WhtKind } from './core/vergi.ts';
import { bankView, importBank, matchLine, previewBank, undoBankImport, unmatchLine } from './services/bank.ts';
import type { MatchInput } from './services/bank.ts';
import { findBankHeader } from './core/bank.ts';
import type { BankField } from './core/bank.ts';
import { addOpeningAsset, cancelOpeningAsset, disposeAsset, listAssets, listRuns, postDepreciation, previewDepreciation } from './services/assets.ts';
import type { DisposalInput } from './services/assets.ts';
import { completeTransfer, importTransfer, previewTransfer, reopenTransfer, saveSetup, templateCsv, transferFile, transferStatus, undoTransfer } from './services/aktarim.ts';
import type { Options as TransferOptions } from './services/aktarim.ts';
import { KINDS, SPEC, findHeader } from './core/aktarim.ts';
import type { FileKind } from './core/aktarim.ts';
import { lanAddresses, phoneAddress, setPhoneAddress } from './services/phone.ts';
import { invoiceToEur, lastRate, useRate } from './services/fx.ts';
import { CURRENCIES } from './core/fx.ts';
import { getIssued, getQuote, issueCredit, issueInvoice, knownCustomers, listIssued, listQuotes, previewCredit, previewIssue, previewQuote, saveQuote, saveSettings, setQuoteStatus, settingsView } from './services/fatura.ts';
import type { CreditInput, DocInput, IssueInput, QuoteInput } from './services/fatura.ts';
import { archiveItem, cancelMove, itemMoves, listItems, manualMove, postValuation, previewValuation, saveItem, setStockAccount, stockCsv, stockFromInvoice, stockList, stockPurchases } from './services/stok.ts';
import type { ItemInput } from './services/stok.ts';
import { parseDecimal } from './core/fatura.ts';
import { Subscription } from './services/abonelik.ts';
import type { SubConfig } from './services/abonelik.ts';
import { addUser, assertCompany, authorize, canSee, lanPanel, listUsers, resetUserPassword, setLanPanel, setUserDisabled, updateUser } from './services/users.ts';
import type { Access, UserInput } from './services/users.ts';

const here = dirname(fileURLToPath(import.meta.url));
const PUBLIC_DIR = resolve(here, '..', 'public');
const PDFJS = '../node_modules/pdfjs-dist/build/';
const STATIC: Record<string, { file: string; type: string }> = {
  '/ui.js': { file: 'ui.js', type: 'text/javascript; charset=utf-8' },
  '/inceleme.js': { file: 'inceleme.js', type: 'text/javascript; charset=utf-8' },
  '/isler.js': { file: 'isler.js', type: 'text/javascript; charset=utf-8' },
  '/raporlar.js': { file: 'raporlar.js', type: 'text/javascript; charset=utf-8' },
  '/firmalar.js': { file: 'firmalar.js', type: 'text/javascript; charset=utf-8' },
  '/durum.js': { file: 'durum.js', type: 'text/javascript; charset=utf-8' },
  '/beyanlar.js': { file: 'beyanlar.js', type: 'text/javascript; charset=utf-8' },
  '/bordro.js': { file: 'bordro.js', type: 'text/javascript; charset=utf-8' },
  '/banka.js': { file: 'banka.js', type: 'text/javascript; charset=utf-8' },
  '/fatura.js': { file: 'fatura.js', type: 'text/javascript; charset=utf-8' },
  '/fatura-kagit.js': { file: 'fatura-kagit.js', type: 'text/javascript; charset=utf-8' },
  '/stok.js': { file: 'stok.js', type: 'text/javascript; charset=utf-8' },
  '/gecis.js': { file: 'gecis.js', type: 'text/javascript; charset=utf-8' },
  '/kasa.js': { file: 'kasa.js', type: 'text/javascript; charset=utf-8' },
  '/satis.js': { file: 'satis.js', type: 'text/javascript; charset=utf-8' },
  '/abonelik.js': { file: 'abonelik.js', type: 'text/javascript; charset=utf-8' },
  '/kullanicilar.js': { file: 'kullanicilar.js', type: 'text/javascript; charset=utf-8' },
  '/ayarlar.js': { file: 'ayarlar.js', type: 'text/javascript; charset=utf-8' },
  '/pdf.mjs': { file: `${PDFJS}pdf.min.mjs`, type: 'text/javascript; charset=utf-8' },
  '/pdf.worker.mjs': { file: `${PDFJS}pdf.worker.min.mjs`, type: 'text/javascript; charset=utf-8' },
  '/': { file: 'index.html', type: 'text/html; charset=utf-8' },
  '/m': { file: 'm.html', type: 'text/html; charset=utf-8' },
  '/style.css': { file: 'style.css', type: 'text/css; charset=utf-8' },
  '/dom.js': { file: 'dom.js', type: 'text/javascript; charset=utf-8' },
  '/app.js': { file: 'app.js', type: 'text/javascript; charset=utf-8' },
  '/logo.svg': { file: 'logo/logo.svg', type: 'image/svg+xml' },
  '/favicon.svg': { file: 'logo/favicon.svg', type: 'image/svg+xml' },
  '/favicon.ico': { file: 'logo/favicon.ico', type: 'image/x-icon' },
  '/apple-touch-icon.png': { file: 'logo/apple-touch-icon.png', type: 'image/png' },
  '/icon-192.png': { file: 'logo/icon-192.png', type: 'image/png' },
  '/icon-512.png': { file: 'logo/icon-512.png', type: 'image/png' },
  '/icon-maskable-512.png': { file: 'logo/icon-maskable-512.png', type: 'image/png' },
  '/m.webmanifest': { file: 'm.webmanifest', type: 'application/manifest+json; charset=utf-8' },
  '/dil.js': { file: 'dil.js', type: 'text/javascript; charset=utf-8' },
  '/dil-en.js': { file: 'dil-en.js', type: 'text/javascript; charset=utf-8' },
  '/dil-sq.js': { file: 'dil-sq.js', type: 'text/javascript; charset=utf-8' },
  '/ozet.js': { file: 'ozet.js', type: 'text/javascript; charset=utf-8' },
  '/giris.js': { file: 'giris.js', type: 'text/javascript; charset=utf-8' },
  '/i18n.js': { file: 'i18n.js', type: 'text/javascript; charset=utf-8' },
  '/fonts/instrument-sans-latin.woff2': { file: 'fonts/instrument-sans-latin.woff2', type: 'font/woff2' },
  '/fonts/instrument-sans-latin-ext.woff2': { file: 'fonts/instrument-sans-latin-ext.woff2', type: 'font/woff2' },
  '/m.js': { file: 'm.js', type: 'text/javascript; charset=utf-8' },
};

export interface AppConfig {
  dataDir: string;
  autoRead?: boolean; // yüklenen belgeyi arka planda oku
  extractor?: Extractor; // yoksa Tesseract
  secret: Buffer;
  net?: NetPolicy;
  backup?: BackupService;
  till?: TillWatcher; // kasa klasörü izleyicisi; yoksa yalnız "Şimdi bak" ile taranır
  backupDir?: string | null; // kasa klasörü olarak seçilemesin diye
  subscription?: SubConfig; // yalnız denemeler için; yoksa core/abonelik-ayar.ts
}

function loadSecret(dataDir: string): Buffer {
  const p = join(dataDir, 'secret.key');
  if (existsSync(p)) return Buffer.from(readFileSync(p, 'utf-8').trim(), 'hex');
  mkdirSync(dataDir, { recursive: true });
  const s = randomBytes(32);
  writeFileSync(p, s.toString('hex'), { mode: 0o600 });
  return s;
}

function moneyFmt(v: unknown): MoneyFormat {
  return v === 'eu' || v === 'us' || v === 'auto' ? v : 'eu';
}

function cents(v: unknown, fmt: MoneyFormat, label: string): number {
  if (typeof v !== 'string' && typeof v !== 'number') throw new AppError(400, 'BAD_INPUT', `${label} gerekli`);
  const r = parseMoney(String(v), fmt);
  if (!r.ok) throw new AppError(422, 'BAD_MONEY', `${label}: ${r.error}`);
  return r.cents;
}

/** Miktar, fiyat, indirim: tamsayıya çevrilir, belirsiz yazım reddedilir. */
function decimal(v: unknown, dec: number, label: string, empty?: number): number {
  const s = typeof v === 'number' || typeof v === 'string' ? String(v).trim() : ''; if (s === '' && empty !== undefined) return empty;
  const r = parseDecimal(s, dec); if (!r.ok) throw new AppError(422, 'BAD_NUMBER', `${label}: ${r.error}`); return r.n;
}
const rowsOf = (v: unknown): Array<Record<string, unknown>> => { if (!Array.isArray(v) || v.length > 100 || v.some((x) => typeof x !== 'object' || x === null)) throw new AppError(400, 'BAD_INPUT', 'kalemler 1–100 arası olmalı'); return v as Array<Record<string, unknown>>; };
const idOrNull = (v: unknown, label: string): number | null => (v === undefined || v === null || v === '' ? null : int(v, label));
function docBody(b: Record<string, unknown>): DocInput {
  const c = (typeof b.customer === 'object' && b.customer !== null ? b.customer : {}) as Record<string, unknown>;
  return { date: str(b, 'date', 10, true), priceMode: b.priceMode === 'gross' ? 'gross' : 'net', note: str(b, 'note', 500), customer: { kind: c.kind === 'person' ? 'person' : 'business', name: str(c, 'name', 200), taxId: str(c, 'taxId', 40), vatNo: str(c, 'vatNo', 20), address: str(c, 'address', 300) },
    lines: rowsOf(b.lines).map((l, i) => ({ itemId: idOrNull(l.itemId, 'ürün'), description: str(l, 'description', 200), unit: str(l, 'unit', 12), qtyMilli: decimal(l.qty, 3, `Kalem ${i + 1} miktar`), priceE4: decimal(l.price, 4, `Kalem ${i + 1} fiyat`), discountBp: decimal(l.discount, 2, `Kalem ${i + 1} indirim`, 0), vatPercent: int(l.vatPercent, 'KDV oranı'), zeroBox: str(l, 'zeroBox', 4), zeroNote: str(l, 'zeroNote', 200) })) };
}
const issueBody = (b: Record<string, unknown>): IssueInput => ({ ...docBody(b), supplyDate: str(b, 'supplyDate', 10, true), dueDate: str(b, 'dueDate', 10), paidAccountCode: str(b, 'paidAccountCode', 20), couponNo: str(b, 'couponNo', 40), quoteId: idOrNull(b.quoteId, 'teklif'), quoteRev: idOrNull(b.quoteRev, 'teklif sürümü') });
const quoteBody = (b: Record<string, unknown>): QuoteInput => ({ ...docBody(b), validUntil: str(b, 'validUntil', 10, true) });
const creditBody = (b: Record<string, unknown>): CreditInput => { const mode = b.mode === 'price' ? 'price' as const : 'return' as const; return { mode, date: str(b, 'date', 10, true), reason: str(b, 'reason', 200), restock: b.restock === true, paidAccountCode: str(b, 'paidAccountCode', 20), couponNo: str(b, 'couponNo', 40), lines: rowsOf(b.lines).map((l) => ({ lineId: int(l.lineId, 'fatura kalemi'), ...(mode === 'return' ? { qtyMilli: decimal(l.qty, 3, 'İade miktarı') } : { netCents: decimal(l.net, 2, 'İade tutarı') }) })) }; };
const itemBody = (b: Record<string, unknown>): ItemInput => ({ code: str(b, 'code', 40), name: str(b, 'name', 200), unit: str(b, 'unit', 12), vatPercent: int(b.vatPercent, 'KDV oranı'), priceE4: decimal(b.price, 4, 'Fiyat', 0), track: b.track === true });
const consent = (b: Record<string, unknown>): { expectedTotal: number; acks: string[] } => ({ expectedTotal: int(b.expectedTotal, 'toplam'), acks: Array.isArray(b.acks) ? b.acks.slice(0, 200).map(String) : [] });

/** Süre (yıl) → yıllık oran; yukarı yuvarlanır ki son yılda kuruş kalmasın. */
function yearsBp(v: unknown): number { const y = Number(v); if (!Number.isInteger(y) || y < 1 || y > 20) throw new AppError(422, 'BAD_RATE', 'Süre 1-20 yıl olmalı'); return Math.ceil(10_000 / y); }

function parseInvoiceBody(b: Record<string, unknown>): InvoiceInput {
  const fmt = moneyFmt(b.moneyFormat);
  const linesRaw = b.lines;
  if (!Array.isArray(linesRaw) || linesRaw.length === 0 || linesRaw.length > 100) throw new AppError(400, 'BAD_INPUT', 'kalemler 1–100 arası olmalı');
  const lines = linesRaw.map((l, i) => {
    if (typeof l !== 'object' || l === null) throw new AppError(400, 'BAD_INPUT', `kalem ${i + 1} geçersiz`);
    const o = l as Record<string, unknown>;
    const pct = typeof o.vatPercent === 'number' ? o.vatPercent : Number(o.vatPercent);
    if (!Number.isInteger(pct)) throw new AppError(400, 'BAD_INPUT', `kalem ${i + 1}: KDV oranı tamsayı olmalı`);
    return { description: str(o, 'description', 200), netCents: cents(o.net, fmt, `kalem ${i + 1} net`), vatPercent: pct };
  });
  const docId = b.documentId === undefined || b.documentId === null ? null : int(b.documentId, 'documentId');
  return {
    documentId: docId,
    supplierName: str(b, 'supplierName', 200, true),
    supplierTaxId: str(b, 'supplierTaxId', 40),
    invoiceNo: str(b, 'invoiceNo', 40),
    date: str(b, 'date', 10, true),
    lines,
    statedVatCents: cents(b.vat, fmt, 'KDV'),
    statedTotalCents: cents(b.total, fmt, 'toplam'),
    expenseAccountCode: str(b, 'expenseAccountCode', 20) || undefined,
    acknowledgePossibleDuplicate: b.acknowledgePossibleDuplicate === true,
    kind: b.kind === 'credit_note' ? 'credit_note' : 'invoice',
    paidAccountCode: str(b, 'paidAccountCode', 20) || undefined,
    vatTreatment: typeof b.vatTreatment === 'string' ? b.vatTreatment : 'suspect',
    asset: { name: str(b, 'assetName', 200) || undefined, inUse: str(b, 'assetInUse', 10) || undefined, ...(b.assetYears === undefined || b.assetYears === '' ? {} : { rateBp: yearsBp(b.assetYears) }) },
  };
}

async function tableFromBody(b: Record<string, unknown>, loose = false): Promise<{ table: Table; buf: Buffer; filename: string }> {
  const filename = str(b, 'filename', 200, true);
  const b64 = str(b, 'contentBase64', 8 * 1024 * 1024, true);
  if (!/^[A-Za-z0-9+/=\r\n]+$/.test(b64)) throw new AppError(400, 'BAD_INPUT', 'contentBase64 geçersiz');
  const buf = Buffer.from(b64, 'base64');
  const table = await readTable(buf, filename, loose);
  return { table, buf, filename };
}

/** access: büro kullanıcısının yetkisi; kapsamı 'filter' olan uç sonucunu bununla süzer (core/yetki.ts). Telefon ve kimliksiz uçlarda yetkisizdir. */
type Handler = (ctx: { req: IncomingMessage; res: ServerResponse; actor: Actor; access: Access; params: string[]; url: URL; ip: string }) => Promise<void> | void;
interface Route {
  method: string;
  path: string;
  re: RegExp;
  auth: 'none' | 'user' | 'device';
  h: Handler;
}

export function buildRoutes(db: DB, cfg: AppConfig, sub: Subscription = new Subscription(db, cfg.subscription)): Route[] {
  const R: Route[] = [];
  const add = (method: string, path: string, auth: Route['auth'], h: Handler): void => {
    R.push({ method, path, re: new RegExp(`^${path.replace(/\./g, '\\.').replace(/:(\w+)/g, '(\\d+)')}$`), auth, h });
  };
  const uid = (a: Actor): number => requireUser(a).userId;
  const till = cfg.till ?? new TillWatcher(db, { writable: () => sub.status().writable });

  // Kimliksiz sağlık yoklaması: masaüstü açılışı ve mobil "adres doğru mu" kontrolü. Hiçbir veri sızdırmaz.
  add('GET', '/api/health', 'none', ({ res }) => send(res, 200, { ok: true, app: 'muhasebe' }));
  add('POST', '/api/login', 'none', async ({ req, res, ip }) => {
    const b = await readJson(req, 4096);
    send(res, 200, login(db, str(b, 'email', 200, true), str(b, 'password', 200, true), ip, str(b, 'code', 20), (id, code) => consumeCode(db, cfg.secret, id, code)));
  });
  add('POST', '/api/logout', 'user', ({ res, actor }) => {
    logout(db, actor);
    send(res, 200, { ok: true });
  });
  add('POST', '/api/m/logout', 'device', ({ res, actor }) => {
    logout(db, actor);
    send(res, 200, { ok: true });
  });
  add('POST', '/api/device/redeem', 'none', async ({ req, res, ip }) => {
    const b = await readJson(req, 4096);
    const r = redeemInvite(db, cfg.secret, str(b, 'code', 40, true), str(b, 'label', 80) || 'Telefon', ip);
    send(res, 200, { token: r.token });
  });
  add('POST', '/api/device/login', 'none', async ({ req, res, ip }) => {
    const b = await readJson(req, 4096);
    const r = deviceLogin(db, str(b, 'username', 60, true), str(b, 'password', 80, true), str(b, 'label', 80) || 'Telefon', ip);
    send(res, 200, { token: r.token });
  });
  add('POST', '/api/companies/:id/customer-logins', 'user', async ({ req, res, actor, params }) => {
    const b = await readJson(req, 4096);
    send(res, 201, createCustomerLogin(db, uid(actor), pathId(params[0]), str(b, 'username', 60, true)));
  });
  add('GET', '/api/companies/:id/customer-logins', 'user', ({ res, params }) => send(res, 200, { logins: listCustomerLogins(db, pathId(params[0])) }));
  add('POST', '/api/customer-logins/:id/reset', 'user', ({ res, actor, params }) => send(res, 200, resetCustomerPassword(db, uid(actor), pathId(params[0]))));
  add('POST', '/api/customer-logins/:id/disable', 'user', async ({ req, res, actor, params }) => {
    const b = await readJson(req, 1024);
    setCustomerLoginDisabled(db, uid(actor), pathId(params[0]), b.disabled !== false);
    send(res, 200, { ok: true });
  });
  add('GET', '/api/me', 'user', ({ res, access: a }) => send(res, 200, { kind: 'user', rulesVersion: RULES_VERSION, id: a.userId, name: a.name, role: a.role, perms: a.mustChange ? ['self'] : [...a.perms], allCompanies: a.companies === null, mustChangePassword: a.mustChange }));
  // ---- Abonelik (docs/ABONELIK_V7.md) ----
  add('GET', '/api/subscription', 'user', ({ res }) => send(res, 200, sub.status()));
  add('POST', '/api/subscription', 'user', async ({ req, res, actor }) => { const b = await readJson(req, 8192); send(res, 200, sub.install(uid(actor), str(b, 'code', 4000, true))); });
  // ---- Büro hesabı güvenliği ve yedek ----
  const sid = (a: Actor): number => a.sessionId;
  // ---- Kullanıcılar (docs/KULLANICILAR_V8.md) ----
  const userIn = (b: Record<string, unknown>): UserInput => ({ name: str(b, 'name', 200, true), role: str(b, 'role', 20, true), all: b.all === true, companyIds: b.companyIds ?? [] });
  add('GET', '/api/users', 'user', ({ req, res, actor }) => { const id = uid(actor); send(res, 200, { users: listUsers(db).map((u) => ({ ...u, you: u.id === id })), lan: cfg.net?.lanPhoneOnly ? { on: lanPanel(db), addresses: lanAddresses(req.socket.localPort ?? 0) } : null }); });
  add('POST', '/api/users', 'user', async ({ req, res, actor }) => { const b = await readJson(req, 128 * 1024); send(res, 201, addUser(db, uid(actor), str(b, 'password', 200, true), str(b, 'email', 200, true), userIn(b))); });
  add('POST', '/api/users/:id', 'user', async ({ req, res, actor, params }) => { const b = await readJson(req, 256 * 1024); updateUser(db, uid(actor), str(b, 'password', 200, true), pathId(params[0]), userIn(b), str(b, 'rev', 100_000, true)); send(res, 200, { ok: true }); });
  add('POST', '/api/users/:id/disable', 'user', async ({ req, res, actor, params }) => { const b = await readJson(req, 4096); if (typeof b.disabled !== 'boolean') throw new AppError(400, 'BAD_INPUT', 'Durum gerekli'); setUserDisabled(db, uid(actor), pathId(params[0]), b.disabled, str(b, 'password', 200)); send(res, 200, { ok: true }); });
  add('POST', '/api/users/:id/reset', 'user', async ({ req, res, actor, params }) => { const b = await readJson(req, 4096); send(res, 200, resetUserPassword(db, uid(actor), str(b, 'password', 200, true), pathId(params[0]))); });
  add('POST', '/api/lan-panel', 'user', async ({ req, res, actor }) => { const b = await readJson(req, 4096); if (!cfg.net?.lanPhoneOnly) throw new AppError(409, 'NOT_DESKTOP', 'Bu ayar yalnız masaüstü programında vardır'); setLanPanel(db, uid(actor), b.on === true, str(b, 'password', 200)); send(res, 200, { ok: true }); });
  add('GET', '/api/security', 'user', ({ res, actor, access }) => {
    const id = uid(actor);
    send(res, 200, { email: userEmail(db, id), mfa: mfaEnabled(db, id), sessions: listUserSessions(db, id, sid(actor)), backup: access.perms.has('office') ? cfg.backup?.status() ?? null : null });
  });
  add('POST', '/api/security/mfa/start', 'user', async ({ req, res, actor }) => {
    const b = await readJson(req, 4096);
    send(res, 200, startMfa(db, cfg.secret, uid(actor), str(b, 'password', 200, true)));
  });
  add('POST', '/api/security/mfa/confirm', 'user', async ({ req, res, actor }) => {
    const b = await readJson(req, 4096);
    send(res, 200, confirmMfa(db, cfg.secret, uid(actor), str(b, 'code', 20, true)));
  });
  add('POST', '/api/security/mfa/disable', 'user', async ({ req, res, actor }) => {
    const b = await readJson(req, 4096);
    disableMfa(db, cfg.secret, uid(actor), str(b, 'password', 200, true), str(b, 'code', 20, true));
    send(res, 200, { ok: true });
  });
  add('POST', '/api/security/password', 'user', async ({ req, res, actor }) => {
    const b = await readJson(req, 4096);
    changePassword(db, uid(actor), sid(actor), str(b, 'current', 200, true), str(b, 'next', 200, true));
    send(res, 200, { ok: true });
  });
  add('POST', '/api/security/email', 'user', async ({ req, res, actor }) => { const b = await readJson(req, 4096); send(res, 200, { email: changeEmail(db, uid(actor), str(b, 'password', 200, true), str(b, 'email', 200, true)) }); });
  add('GET', '/api/phone-address', 'user', ({ req, res, actor }) => { uid(actor); send(res, 200, { address: phoneAddress(db), suggested: cfg.net?.lanPhoneOnly ? lanAddresses(req.socket.localPort ?? 0) : [] }); });
  add('POST', '/api/phone-address', 'user', async ({ req, res, actor }) => { const b = await readJson(req, 4096); send(res, 200, { address: setPhoneAddress(db, uid(actor), str(b, 'address', 200)) }); });
  add('POST', '/api/security/sessions/revoke-others', 'user', ({ res, actor }) => send(res, 200, { revoked: revokeOtherSessions(db, uid(actor), sid(actor)) }));
  add('POST', '/api/backup/run', 'user', ({ res, actor }) => {
    uid(actor);
    if (!cfg.backup) throw new AppError(409, 'BACKUP_OFF', 'Yedek kapalı');
    send(res, 200, cfg.backup.run());
  });
  add('POST', '/api/backup/recovery-code', 'user', async ({ req, res, actor }) => {
    const b = await readJson(req, 4096);
    checkUserPassword(db, uid(actor), str(b, 'password', 200, true));
    send(res, 200, { code: recoveryCode(loadBackupKey(cfg.dataDir)) });
  });

  // ---- Hesap planı ----
  add('GET', '/api/companies/:id/accounts', 'user', ({ res, params }) => send(res, 200, { accounts: listAccounts(db, pathId(params[0])) }));
  add('POST', '/api/companies/:id/accounts', 'user', async ({ req, res, actor, params }) => {
    const b = await readJson(req, 4096);
    send(res, 201, addAccount(db, uid(actor), pathId(params[0]), str(b, 'code', 20, true).trim(), str(b, 'name', 200, true), str(b, 'type', 20, true)));
  });
  add('POST', '/api/companies/:id/accounts/:id2/classify', 'user', async ({ req, res, actor, params }) => {
    const b = await readJson(req, 4096);
    classifyAccount(db, uid(actor), pathId(params[0]), pathId(params[1]), str(b, 'type', 20, true));
    send(res, 200, { ok: true });
  });

  add('GET', '/api/m/me', 'device', ({ res, actor }) => {
    const { companyId, sessionId } = requireDevice(actor);
    const c = db.prepare('SELECT name FROM companies WHERE id = ?').get(companyId) as { name: string };
    send(res, 200, { companyName: c.name, finance: financeLogin(db, sessionId) !== null, readOnly: !sub.status().writable });
  });

  // ---- Firmalar ----
  add('GET', '/api/companies', 'user', ({ res, access }) => send(res, 200, { companies: listCompanies(db).filter((c) => canSee(access, Number(c.id))) }));
  add('POST', '/api/companies', 'user', async ({ req, res, actor }) => {
    const b = await readJson(req, 16 * 1024);
    const id = createCompany(db, uid(actor), { name: str(b, 'name', 200, true), taxId: str(b, 'taxId', 40), vat: b.vat !== false, address: str(b, 'address', 300), email: str(b, 'email', 120), phone: str(b, 'phone', 40) });
    send(res, 201, { id });
  });
  add('POST', '/api/companies/:id/update', 'user', async ({ req, res, actor, params }) => {
    const b = await readJson(req, 8192);
    if (typeof b.vat !== 'boolean') throw new AppError(400, 'BAD_INPUT', 'KDV durumu gerekli');
    updateCompany(db, uid(actor), pathId(params[0]), { name: str(b, 'name', 200, true), taxId: str(b, 'taxId', 40), vat: b.vat, address: str(b, 'address', 300), email: str(b, 'email', 120), phone: str(b, 'phone', 40) });
    send(res, 200, { ok: true });
  });
  add('POST', '/api/companies/import/preview', 'user', async ({ req, res }) => {
    const b = await readJson(req);
    const { table } = await tableFromBody(b);
    const am = autoMap(table.headers, COMPANY_FIELDS);
    let mapping = am.mapping;
    if (b.mapping !== undefined) {
      try {
        mapping = validateMapping(b.mapping, COMPANY_FIELDS, table.headers.length);
      } catch (e) {
        throw new AppError(400, 'BAD_MAPPING', (e as Error).message);
      }
    } else if (am.missingRequired.length > 0 || am.ambiguous.length > 0) {
      send(res, 200, { headers: table.headers, mapping, ambiguous: am.ambiguous, missingRequired: am.missingRequired, preview: null, fields: COMPANY_FIELDS });
      return;
    }
    send(res, 200, { headers: table.headers, mapping, ambiguous: [], missingRequired: [], preview: previewCompanyImport(db, table, mapping), fields: COMPANY_FIELDS });
  });
  add('POST', '/api/companies/import/apply', 'user', async ({ req, res, actor }) => {
    const b = await readJson(req);
    const { table, buf, filename } = await tableFromBody(b);
    send(res, 200, applyCompanyImport(db, uid(actor), table, b.mapping, filename, buf, int(b.confirmNewCount, 'confirmNewCount')));
  });
  add('POST', '/api/companies/import/undo', 'user', async ({ req, res, actor }) => {
    const b = await readJson(req, 4096);
    send(res, 200, undoCompanyBatch(db, uid(actor), int(b.batchId, 'batchId')));
  });

  // ---- Davet / cihaz ----
  add('POST', '/api/companies/:id/invites', 'user', async ({ req, res, actor, params }) => {
    const b = await readJson(req, 4096);
    send(res, 201, createInvite(db, cfg.secret, uid(actor), pathId(params[0]), str(b, 'label', 80)));
  });
  add('GET', '/api/companies/:id/invites', 'user', ({ res, params }) => {
    const id = pathId(params[0]);
    send(res, 200, {
      invites: db.prepare('SELECT id, label, created_at AS createdAt, expires_at AS expiresAt, used_at AS usedAt, revoked_at AS revokedAt FROM invites WHERE company_id = ? ORDER BY id DESC LIMIT 50').all(id),
      devices: db.prepare("SELECT id, label, created_at AS createdAt, expires_at AS expiresAt, revoked_at AS revokedAt FROM sessions WHERE kind = 'device' AND company_id = ? ORDER BY id DESC LIMIT 50").all(id),
    });
  });
  add('POST', '/api/invites/:id/revoke', 'user', ({ res, actor, params }) => {
    revokeInvite(db, uid(actor), pathId(params[0]));
    send(res, 200, { ok: true });
  });
  add('POST', '/api/devices/:id/revoke', 'user', ({ res, actor, params }) => {
    revokeDevice(db, uid(actor), pathId(params[0]));
    send(res, 200, { ok: true });
  });

  // ---- Açılış mizanı ----
  const openingOpts = (b: Record<string, unknown>) => {
    const fmt = moneyFmt(b.moneyFormat);
    const cutoff = str(b, 'cutoffDate', 10, true);
    if (!isValidDate(cutoff)) throw new AppError(400, 'BAD_DATE', 'Kesim tarihi geçersiz');
    const control = b.controlTotal === undefined || b.controlTotal === null || b.controlTotal === '' ? null : cents(b.controlTotal, fmt, 'kontrol toplamı');
    return { format: fmt, cutoffDate: cutoff, controlTotalCents: control };
  };
  add('POST', '/api/companies/:id/opening/preview', 'user', async ({ req, res, params }) => {
    const companyId = pathId(params[0]);
    const b = await readJson(req);
    const { table } = await tableFromBody(b);
    const am = autoMap(table.headers, TB_FIELDS);
    let mapping = am.mapping;
    if (b.mapping !== undefined) {
      try {
        mapping = validateMapping(b.mapping, TB_FIELDS, table.headers.length);
      } catch (e) {
        throw new AppError(400, 'BAD_MAPPING', (e as Error).message);
      }
    } else if (am.missingRequired.length > 0 || am.ambiguous.length > 0) {
      send(res, 200, { headers: table.headers, mapping, ambiguous: am.ambiguous, missingRequired: am.missingRequired, preview: null, fields: TB_FIELDS });
      return;
    }
    send(res, 200, { headers: table.headers, mapping, ambiguous: [], missingRequired: [], preview: previewOpening(db, companyId, table, mapping, openingOpts(b)), fields: TB_FIELDS });
  });
  add('POST', '/api/companies/:id/opening/apply', 'user', async ({ req, res, actor, params }) => {
    const b = await readJson(req);
    const { table, buf, filename } = await tableFromBody(b);
    send(res, 200, applyOpening(db, uid(actor), pathId(params[0]), table, b.mapping, openingOpts(b), filename, buf));
  });

  const periodParam = (url: URL): string => {
    const p = url.searchParams.get('period') ?? '';
    if (!/^\d{4}-(0[1-9]|1[0-2])$/.test(p)) throw new AppError(400, 'BAD_PERIOD', 'period=YYYY-AA gerekli');
    return p;
  };
  const idem = (req: IncomingMessage): string | undefined => { const v = req.headers['idempotency-key']; return typeof v === 'string' ? v : undefined; };
  const reader = new ReadQueue();
  const readLater = (co: number, r: { documentId: number; duplicate: boolean }): void => {
    if (cfg.autoRead && !r.duplicate) reader.add(() => extractDocument(db, cfg.dataDir, co, r.documentId, extractor));
  };

  // ---- Döviz ----
  /** Belge avro değilse kuru doğrular (save: kur defterine de yazar) ve avroya çevirir. */
  const withFx = (user: number, b: Record<string, unknown>, i: InvoiceInput, save: boolean): InvoiceInput => {
    const cur = str(b, 'currency', 3) || 'EUR'; if (cur === 'EUR') return i;
    return invoiceToEur(i, cur, useRate(db, user, cur, i.date, str(b, 'rate', 20), b.acknowledgeRate === true, save));
  };
  add('GET', '/api/fx', 'user', ({ res, url }) => { const d = url.searchParams.get('date') ?? ''; if (!isValidDate(d)) throw new AppError(400, 'BAD_DATE', 'Tarih geçersiz'); send(res, 200, { currencies: CURRENCIES, rate: lastRate(db, url.searchParams.get('currency') ?? '', d) }); });

  // ---- Belgeler / faturalar ----
  add('GET', '/api/companies/:id/documents', 'user', ({ res, params, url }) => {
    send(res, 200, { documents: listDocuments(db, pathId(params[0]), url.searchParams.get('status') ?? undefined) });
  });
  add('GET', '/api/companies/:id/documents/:id2/file', 'user', ({ res, params }) => {
    const f = readDocumentFile(db, cfg.dataDir, pathId(params[0]), pathId(params[1]));
    sendBuffer(res, 200, f.data, { 'Content-Type': f.mime, 'Content-Disposition': 'inline; filename="belge"', 'Content-Security-Policy': "sandbox; default-src 'none'" });
  });
  const extractor: Extractor = cfg.extractor ?? new AutoExtractor();
  // Program kapanırken okunmadan kalan belgeler açılışta sıraya girer
  if (cfg.autoRead) for (const d of db.prepare(`SELECT d.id, d.company_id AS co FROM documents d WHERE NOT EXISTS (SELECT 1 FROM extractions x WHERE x.document_id = d.id)
    AND (SELECT status FROM document_events e WHERE e.document_id = d.id ORDER BY e.id DESC LIMIT 1) = 'INCELEMEDE' ORDER BY d.id LIMIT 50`).all() as Array<{ id: number; co: number }>) readLater(d.co, { documentId: d.id, duplicate: false });
  add('POST', '/api/companies/:id/documents/:id2/extract', 'user', async ({ res, params }) => {
    send(res, 200, await extractDocument(db, cfg.dataDir, pathId(params[0]), pathId(params[1]), extractor));
  });
  add('POST', '/api/companies/:id/documents/:id2/reject', 'user', async ({ req, res, actor, params }) => {
    const b = await readJson(req, 4096);
    rejectDocument(db, uid(actor), pathId(params[0]), pathId(params[1]), str(b, 'reason', 300, true), b.reupload === true);
    send(res, 200, { ok: true });
  });
  add('POST', '/api/companies/:id/invoices/check', 'user', async ({ req, res, actor, params }) => {
    const b = await readJson(req, 64 * 1024);
    send(res, 200, checkInvoice(db, pathId(params[0]), withFx(uid(actor), b, parseInvoiceBody(b), false)));
  });
  add('POST', '/api/companies/:id/invoices', 'user', async ({ req, res, actor, params }) => {
    const b = await readJson(req, 64 * 1024);
    const inp = parseInvoiceBody(b);
    send(res, 201, once(db, uid(actor), idem(req), () => tx(db, () => approveInvoice(db, uid(actor), pathId(params[0]), withFx(uid(actor), b, inp, true)))));
  });
  add('GET', '/api/companies/:id/invoices', 'user', ({ res, params, url }) => send(res, 200, { invoices: listInvoices(db, pathId(params[0]), periodParam(url)) }));
  add('POST', '/api/companies/:id/invoices/:id2/vat-rule', 'user', async ({ req, res, actor, params }) => {
    const b = await readJson(req, 4096);
    send(res, 200, changeVatRule(db, uid(actor), pathId(params[0]), pathId(params[1]), str(b, 'rule', 20, true)));
  });
  // Belge formunu doldurmak için: iptal edilmiş son faturanın değerleri (varsa)
  add('GET', '/api/companies/:id/documents/:id2/previous', 'user', ({ res, params }) => {
    const co = pathId(params[0]);
    const last = db.prepare('SELECT id FROM invoices WHERE document_id = ? AND company_id = ? ORDER BY id DESC LIMIT 1').get(pathId(params[1]), co) as { id: number } | undefined;
    send(res, 200, { previous: last ? invoiceAsInput(db, co, last.id) : null, previousDaily: dailyAsInput(db, co, pathId(params[1])) });
  });
  add('GET', '/api/companies/:id/supplier-suggestion', 'user', ({ res, params, url }) => send(res, 200, { suggestion: supplierSuggestion(db, pathId(params[0]), (url.searchParams.get('name') ?? '').slice(0, 200), (url.searchParams.get('taxId') ?? '').slice(0, 40)) }));
  add('POST', '/api/companies/:id/documents', 'user', async ({ req, res, actor, params, url }) => {
    const co = pathId(params[0]);
    if (!db.prepare('SELECT 1 FROM companies WHERE id = ? AND deleted_at IS NULL').get(co)) throw new AppError(404, 'NOT_FOUND', 'Firma bulunamadı');
    const body = await readBody(req, MAX_UPLOAD_BYTES + 1024);
    const r = uploadDocument(db, cfg.dataDir, co, sid(actor), body, null, `user:${uid(actor)}`, url.searchParams.get('kind') === 'z' ? 'z' : '');
    readLater(co, r);
    send(res, 201, r);
  });

  // ---- Satış, ödeme, elle fiş, düzeltme (docs/GELISTIRME_V2.md) ----
  add('GET', '/api/companies/:id/sales', 'user', ({ res, params, url }) => send(res, 200, { sales: listSales(db, pathId(params[0]), periodParam(url)), gaps: dailyGaps(db, pathId(params[0]), periodParam(url)), batches: listSaleBatches(db, pathId(params[0])) }));
  add('POST', '/api/companies/:id/sales', 'user', async ({ req, res, actor, params }) => {
    const b = await readJson(req, 64 * 1024);
    const fmt = moneyFmt(b.moneyFormat);
    if (!Array.isArray(b.lines)) throw new AppError(400, 'BAD_INPUT', 'kalemler gerekli');
    const lines = (b.lines as unknown[]).slice(0, 101).map((l, i) => {
      if (typeof l !== 'object' || l === null) throw new AppError(400, 'BAD_INPUT', `kalem ${i + 1} geçersiz`);
      const o = l as Record<string, unknown>;
      return { description: str(o, 'description', 200), amountCents: cents(o.amount, fmt, `kalem ${i + 1}`), vatPercent: Number(o.vatPercent), zeroBox: str(o, 'zeroBox', 4) || null };
    });
    const inp = { kind: str(b, 'kind', 20, true) as SaleKind, customerName: str(b, 'customerName', 200), customerTaxId: str(b, 'customerTaxId', 40), docNo: str(b, 'docNo', 40), date: str(b, 'date', 10, true), priceMode: b.priceMode === 'gross' ? 'gross' as const : 'net' as const, lines, incomeAccountCode: str(b, 'incomeAccountCode', 20) || undefined, paidAccountCode: str(b, 'paidAccountCode', 20) || undefined, acknowledgePossibleDuplicate: b.acknowledgePossibleDuplicate === true };
    const cur = str(b, 'currency', 3) || 'EUR';
    if (inp.kind === 'daily') {
      const opt = (k: string): number | null => (str(b, k, 30).trim() === '' ? null : cents(b[k], fmt, k === 'cash' ? 'nakit' : 'kart'));
      const daily = { register: str(b, 'register', 20), zNo: str(b, 'zNo', 12) || str(b, 'docNo', 12), cashCents: opt('cash'), cardCents: opt('card'), documentId: b.documentId === undefined || b.documentId === null ? null : int(b.documentId, 'belge') };
      return send(res, 201, once(db, uid(actor), idem(req), () => recordDaily(db, uid(actor), pathId(params[0]), { ...inp, daily }, { acknowledgeX: b.acknowledgeX === true })));
    }
    send(res, 201, once(db, uid(actor), idem(req), () => tx(db, () => createSale(db, uid(actor), pathId(params[0]), { ...inp, fx: cur === 'EUR' ? null : { currency: cur, rateMicro: useRate(db, uid(actor), cur, inp.date, str(b, 'rate', 20), b.acknowledgeRate === true) } }))));
  });
  const salesFile = async (b: Record<string, unknown>) => {
    const { table: raw, buf, filename } = await tableFromBody(b, true); const h = findSalesHeader(raw); const am = autoMap(h.table.headers, SALES_FIELDS); let mapping: Mapping<SalesField> = am.mapping;
    if (b.mapping !== undefined) try { mapping = validateMapping(b.mapping, SALES_FIELDS, h.table.headers.length); } catch (e) { throw new AppError(400, 'BAD_MAPPING', (e as Error).message); }
    return { ...h, buf, filename, mapping, am, fmt: moneyFmt(b.moneyFormat ?? 'auto'), mode: b.mode === 'invoice' ? 'invoice' as const : 'daily' as const };
  };
  add('POST', '/api/companies/:id/sales/file/preview', 'user', async ({ req, res, params }) => {
    const b = await readJson(req); const f = await salesFile(b); const out = { headers: f.table.headers, mapping: f.mapping, ambiguous: f.am.ambiguous, missingRequired: f.am.missingRequired, fields: SALES_FIELDS };
    if (b.mapping === undefined && (!f.found || f.am.missingRequired.length || f.am.ambiguous.length)) return send(res, 200, { ...out, preview: null });
    send(res, 200, { ...out, ambiguous: [], missingRequired: [], preview: previewSales(db, pathId(params[0]), f.table, f.offset, f.mapping, f.fmt, f.mode) });
  });
  add('POST', '/api/companies/:id/sales/file/import', 'user', async ({ req, res, actor, params }) => {
    const b = await readJson(req); const f = await salesFile(b);
    send(res, 201, once(db, uid(actor), idem(req), () => importSales(db, uid(actor), pathId(params[0]), f.table, f.offset, f.mapping, f.fmt, f.mode, f.filename, f.buf, { expectedNew: int(b.expectedNew, 'satış sayısı'), expectedTotal: Number(b.expectedTotal), zeroBox: str(b, 'zeroBox', 4), paidAccountCode: str(b, 'paidAccountCode', 20) })));
  });
  add('POST', '/api/companies/:id/sales/batches/:id2/undo', 'user', ({ res, actor, params }) => send(res, 200, undoSalesImport(db, uid(actor), pathId(params[0]), pathId(params[1]))));
  // ---- Kasa klasörü (docs/KASA_KLASORU_V8.md) ----
  const pick = (b: Record<string, unknown>) => ({ ...(b.mode === undefined ? {} : { mode: b.mode === 'invoice' ? 'invoice' as const : 'daily' as const }), ...(b.mapping === undefined ? {} : { mapping: b.mapping }), ...(b.moneyFormat === undefined ? {} : { fmt: moneyFmt(b.moneyFormat) }) });
  add('GET', '/api/companies/:id/kasa', 'user', async ({ res, params }) => { const co = pathId(params[0]), folder = getFolder(db, co); send(res, 200, { folder, status: folder ? till.status(co) : null, ...(await listInbox(db, co)) }); });
  add('POST', '/api/companies/:id/kasa/folder', 'user', async ({ req, res, actor, params }) => {
    // Yol bu bilgisayarındır: uzaktan gelen istek sunucudaki klasörleri yoklayamasın
    if (!isLoopback(req.socket.remoteAddress ?? '') || relayed(req)) throw new AppError(403, 'OFFICE_LOCAL_ONLY', 'Klasör yalnız programın kurulu olduğu bilgisayardan seçilir');
    const b = await readJson(req, 4096), co = pathId(params[0]), f = setFolder(db, uid(actor), co, str(b, 'path', 400, true), str(b, 'since', 10, true), [cfg.dataDir, ...(cfg.backupDir ? [cfg.backupDir] : [])]); till.forget(co); void till.scan(); send(res, 200, { folder: f });
  });
  add('POST', '/api/companies/:id/kasa/folder/remove', 'user', ({ res, actor, params }) => { const co = pathId(params[0]); removeFolder(db, uid(actor), co); till.forget(co); send(res, 200, { ok: true }); });
  add('POST', '/api/companies/:id/kasa/scan', 'user', async ({ res, params }) => { const co = pathId(params[0]); till.forget(co); await till.scan(); if (till.status(co).settling) setTimeout(() => void till.scan(), TILL.stableMs + 1000).unref(); send(res, 200, { status: till.status(co) }); });
  add('POST', '/api/companies/:id/kasa/files/:id2/preview', 'user', async ({ req, res, params }) => send(res, 200, await previewInbox(db, pathId(params[0]), pathId(params[1]), pick(await readJson(req, 64 * 1024)))));
  add('POST', '/api/companies/:id/kasa/files/:id2/import', 'user', async ({ req, res, actor, params }) => {
    const b = await readJson(req, 64 * 1024), c = pick(b); if (c.mapping === undefined || c.mode === undefined || c.fmt === undefined) throw new AppError(400, 'BAD_INPUT', 'Önce önizleyin');
    send(res, 201, await importInbox(db, uid(actor), pathId(params[0]), pathId(params[1]), { mode: c.mode, mapping: c.mapping, fmt: c.fmt, expectedNew: int(b.expectedNew, 'satış sayısı'), expectedTotal: Number(b.expectedTotal), zeroBox: str(b, 'zeroBox', 4), paidAccountCode: str(b, 'paidAccountCode', 20) }, idem(req)));
  });
  add('POST', '/api/companies/:id/kasa/files/:id2/dismiss', 'user', ({ res, actor, params }) => { dismissInbox(db, uid(actor), pathId(params[0]), pathId(params[1]), true); send(res, 200, { ok: true }); });
  add('POST', '/api/companies/:id/kasa/files/:id2/reopen', 'user', ({ res, actor, params }) => { dismissInbox(db, uid(actor), pathId(params[0]), pathId(params[1]), false); send(res, 200, { ok: true }); });
  add('GET', '/api/companies/:id/balances', 'user', ({ res, params }) => { const co = pathId(params[0]); send(res, 200, { suppliers: partyBalances(db, co, 'out'), customers: partyBalances(db, co, 'in'), payments: listPayments(db, co) }); });
  add('POST', '/api/companies/:id/payments', 'user', async ({ req, res, actor, params }) => {
    const b = await readJson(req, 8192);
    const inp = { direction: str(b, 'direction', 3, true) as 'in' | 'out', partyKey: str(b, 'partyKey', 250, true), date: str(b, 'date', 10, true), amountCents: cents(b.amount, moneyFmt(b.moneyFormat), 'tutar'), accountCode: str(b, 'accountCode', 20, true), note: str(b, 'note', 200), acknowledgeAdvance: b.acknowledgeAdvance === true, closeFx: b.closeFx === true };
    send(res, 201, once(db, uid(actor), idem(req), () => recordPayment(db, uid(actor), pathId(params[0]), inp)));
  });
  add('POST', '/api/companies/:id/entries', 'user', async ({ req, res, actor, params }) => {
    const b = await readJson(req, 64 * 1024);
    if (!Array.isArray(b.lines)) throw new AppError(400, 'BAD_INPUT', 'satırlar gerekli');
    const opt = (v: unknown, l: string): number => (v === undefined || v === null || String(v).trim() === '' ? 0 : cents(v, 'auto', l));
    const lines = (b.lines as Array<Record<string, unknown>>).slice(0, 101).map((l, i) => ({ code: str(l ?? {}, 'code', 20, true), debitCents: opt(l.debit, `satır ${i + 1} borç`), creditCents: opt(l.credit, `satır ${i + 1} alacak`) }));
    const date = str(b, 'date', 10, true), desc = str(b, 'description', 200, true);
    send(res, 201, once(db, uid(actor), idem(req), () => postManual(db, uid(actor), pathId(params[0]), date, desc, lines)));
  });
  add('POST', '/api/companies/:id/entries/:id2/void', 'user', async ({ req, res, actor, params }) => {
    const b = await readJson(req, 4096);
    send(res, 200, voidEntry(db, uid(actor), pathId(params[0]), pathId(params[1]), str(b, 'reason', 300, true)));
  });

  // ---- Kapanış, beyan, raporlar ----
  add('GET', '/api/overview', 'user', ({ res, access, url }) => { const o = overview(db, url.searchParams.has('period') ? periodParam(url) : undefined, undefined, access); send(res, 200, { ...o, companies: o.companies.map((c) => ({ ...c, kasaProblem: getFolder(db, c.id) ? till.status(c.id).problem : '' })) }); });
  add('GET', '/api/search', 'user', ({ res, access, url }) => send(res, 200, search(db, url.searchParams.get('q') ?? '', access)));
  add('GET', '/api/companies/:id/summary', 'user', ({ res, actor, params, url }) => { uid(actor); const co = pathId(params[0]); const p = periodParam(url); send(res, 200, { status: companyStatus(db, co, p), summary: clientSummary(db, co, p) }); });
  add('GET', '/api/companies/:id/status', 'user', ({ res, params, url }) => { const co = pathId(params[0]); const p = periodParam(url); send(res, 200, { status: companyStatus(db, co, p), vat: vatReturn(db, co, p) }); });
  // ---- Fatura kesme, teklif, stok (docs/FATURA_TEKLIF_STOK_V8.md) ----
  const C = '/api/companies/:id';
  add('GET', `${C}/invoice-settings`, 'user', ({ res, params }) => send(res, 200, settingsView(db, pathId(params[0]))));
  add('POST', `${C}/invoice-settings`, 'user', async ({ req, res, actor, params }) => { const b = await readJson(req, 8192); saveSettings(db, uid(actor), pathId(params[0]), { vatNo: str(b, 'vatNo', 20), bankName: str(b, 'bankName', 80), iban: str(b, 'iban', 40), prefix: str(b, 'prefix', 8), firstNo: int(b.firstNo, 'ilk numara'), dueDays: int(b.dueDays, 'ödeme süresi'), note: str(b, 'note', 300) }); send(res, 200, { ok: true }); });
  add('GET', `${C}/invoice-customers`, 'user', ({ res, params }) => send(res, 200, { customers: knownCustomers(db, pathId(params[0])) }));
  add('GET', `${C}/issued`, 'user', ({ res, params, url }) => send(res, 200, { docs: listIssued(db, pathId(params[0]), periodParam(url)), settings: settingsView(db, pathId(params[0])) }));
  add('POST', `${C}/issued/preview`, 'user', async ({ req, res, params }) => send(res, 200, previewIssue(db, pathId(params[0]), issueBody(await readJson(req, 256 * 1024)))));
  add('POST', `${C}/issued`, 'user', async ({ req, res, actor, params }) => { const b = await readJson(req, 256 * 1024), i = issueBody(b), o = consent(b); send(res, 201, once(db, uid(actor), idem(req), () => issueInvoice(db, uid(actor), pathId(params[0]), i, o))); });
  add('GET', `${C}/issued/:id2`, 'user', ({ res, params }) => send(res, 200, getIssued(db, pathId(params[0]), pathId(params[1]))));
  add('POST', `${C}/issued/:id2/credit/preview`, 'user', async ({ req, res, params }) => send(res, 200, previewCredit(db, pathId(params[0]), pathId(params[1]), creditBody(await readJson(req, 64 * 1024)))));
  add('POST', `${C}/issued/:id2/credit`, 'user', async ({ req, res, actor, params }) => { const b = await readJson(req, 64 * 1024), i = creditBody(b), o = consent(b); send(res, 201, once(db, uid(actor), idem(req), () => issueCredit(db, uid(actor), pathId(params[0]), pathId(params[1]), i, o))); });
  add('GET', `${C}/quotes`, 'user', ({ res, params }) => send(res, 200, { quotes: listQuotes(db, pathId(params[0])) }));
  add('POST', `${C}/quotes/preview`, 'user', async ({ req, res, params }) => send(res, 200, previewQuote(db, pathId(params[0]), quoteBody(await readJson(req, 256 * 1024)))));
  add('POST', `${C}/quotes`, 'user', async ({ req, res, actor, params }) => { const i = quoteBody(await readJson(req, 256 * 1024)); send(res, 201, once(db, uid(actor), idem(req), () => saveQuote(db, uid(actor), pathId(params[0]), null, null, i))); });
  add('GET', `${C}/quotes/:id2`, 'user', ({ res, params }) => send(res, 200, getQuote(db, pathId(params[0]), pathId(params[1]))));
  add('POST', `${C}/quotes/:id2`, 'user', async ({ req, res, actor, params }) => { const b = await readJson(req, 256 * 1024), i = quoteBody(b), rev = int(b.rev, 'teklif sürümü'); send(res, 200, once(db, uid(actor), idem(req), () => saveQuote(db, uid(actor), pathId(params[0]), pathId(params[1]), rev, i))); });
  add('POST', `${C}/quotes/:id2/status`, 'user', async ({ req, res, actor, params }) => { const b = await readJson(req, 1024); setQuoteStatus(db, uid(actor), pathId(params[0]), pathId(params[1]), str(b, 'status', 10, true)); send(res, 200, { ok: true }); });
  add('GET', `${C}/items`, 'user', ({ res, params, url }) => send(res, 200, { items: listItems(db, pathId(params[0]), url.searchParams.get('all') === '1') }));
  add('POST', `${C}/items`, 'user', async ({ req, res, actor, params }) => { const i = itemBody(await readJson(req, 8192)); send(res, 201, once(db, uid(actor), idem(req), () => ({ id: saveItem(db, uid(actor), pathId(params[0]), null, i) }))); });
  add('POST', `${C}/items/:id2`, 'user', async ({ req, res, actor, params }) => { const i = itemBody(await readJson(req, 8192)); send(res, 200, { id: saveItem(db, uid(actor), pathId(params[0]), pathId(params[1]), i) }); });
  add('POST', `${C}/items/:id2/archive`, 'user', async ({ req, res, actor, params }) => { const b = await readJson(req, 1024); archiveItem(db, uid(actor), pathId(params[0]), pathId(params[1]), b.archived === true); send(res, 200, { ok: true }); });
  add('GET', `${C}/stock`, 'user', ({ res, params, url }) => send(res, 200, stockList(db, pathId(params[0]), q(url, 'date'))));
  add('GET', `${C}/stock.csv`, 'user', ({ res, params, url }) => sendBuffer(res, 200, stockCsv(db, pathId(params[0]), q(url, 'date')), { 'Content-Type': 'text/csv; charset=utf-8', 'Content-Disposition': 'attachment; filename="stok.csv"' }));
  add('GET', `${C}/stock/:id2`, 'user', ({ res, params }) => send(res, 200, itemMoves(db, pathId(params[0]), pathId(params[1]))));
  add('POST', `${C}/stock/moves`, 'user', async ({ req, res, actor, params }) => { const b = await readJson(req, 8192); const m = { itemId: int(b.itemId, 'ürün'), date: str(b, 'date', 10, true), kind: str(b, 'kind', 20, true), qty: decimal(b.qty, 3, 'Miktar'), cost: b.kind === 'opening' ? decimal(b.cost, 2, 'Maliyet') : null, note: str(b, 'note', 200) }; send(res, 201, once(db, uid(actor), idem(req), () => manualMove(db, uid(actor), pathId(params[0]), m))); });
  add('POST', `${C}/stock/moves/:id2/cancel`, 'user', ({ res, actor, params }) => { cancelMove(db, uid(actor), pathId(params[0]), pathId(params[1])); send(res, 200, { ok: true }); });
  add('GET', `${C}/stock/purchases`, 'user', ({ res, params, url }) => send(res, 200, { purchases: stockPurchases(db, pathId(params[0]), periodParam(url)) }));
  add('POST', `${C}/stock/from-invoice/:id2`, 'user', async ({ req, res, actor, params }) => { const b = await readJson(req, 64 * 1024); const lines = rowsOf(b.lines).map((l, i) => ({ itemId: int(l.itemId, 'ürün'), qty: decimal(l.qty, 3, `Kalem ${i + 1} miktar`), cost: decimal(l.cost, 2, `Kalem ${i + 1} maliyet`) })); send(res, 201, once(db, uid(actor), idem(req), () => stockFromInvoice(db, uid(actor), pathId(params[0]), pathId(params[1]), lines))); });
  add('GET', `${C}/stock/valuation`, 'user', ({ res, params, url }) => send(res, 200, previewValuation(db, pathId(params[0]), q(url, 'date'))));
  add('POST', `${C}/stock/valuation`, 'user', async ({ req, res, actor, params }) => { const b = await readJson(req, 4096); const i = { asOf: str(b, 'date', 10, true), expectedDiff: Number(b.expectedDiff), openingTo: str(b, 'openingTo', 10) }; send(res, 201, once(db, uid(actor), idem(req), () => postValuation(db, uid(actor), pathId(params[0]), i))); });
  add('POST', `${C}/stock/setup`, 'user', async ({ req, res, actor, params }) => { const b = await readJson(req, 1024); setStockAccount(db, uid(actor), pathId(params[0]), str(b, 'accountCode', 20, true)); send(res, 200, { ok: true }); });

  add('POST', '/api/companies/:id/no-sales', 'user', async ({ req, res, actor, params }) => {
    const b = await readJson(req, 4096);
    setNoSales(db, uid(actor), pathId(params[0]), str(b, 'period', 7, true), b.noSales === true);
    send(res, 200, { ok: true });
  });
  const q = (url: URL, k: string): string => url.searchParams.get(k) ?? '';
  add('GET', '/api/companies/:id/reports/sales-book.csv', 'user', ({ res, params, url }) => sendBuffer(res, 200, salesBookCsv(db, pathId(params[0]), periodParam(url)), { 'Content-Type': 'text/csv; charset=utf-8', 'Content-Disposition': 'attachment; filename="satis-defteri.csv"' }));
  add('GET', '/api/companies/:id/reports/profit-loss', 'user', ({ res, params, url }) => send(res, 200, profitLoss(db, pathId(params[0]), q(url, 'from'), q(url, 'to'))));
  add('GET', '/api/companies/:id/reports/profit-loss.csv', 'user', ({ res, params, url }) => sendBuffer(res, 200, plCsv(db, pathId(params[0]), q(url, 'from'), q(url, 'to')), { 'Content-Type': 'text/csv; charset=utf-8', 'Content-Disposition': 'attachment; filename="kar-zarar.csv"' }));
  add('GET', '/api/companies/:id/reports/balance-sheet', 'user', ({ res, params, url }) => send(res, 200, balanceSheet(db, pathId(params[0]), q(url, 'asOf'))));
  add('GET', '/api/companies/:id/accounts/:id2/statement', 'user', ({ res, params, url }) => send(res, 200, accountStatement(db, pathId(params[0]), pathId(params[1]), q(url, 'from'), q(url, 'to'))));

  // ---- Defter / raporlar ----
  add('GET', '/api/companies/:id/entries', 'user', ({ res, params, url }) => send(res, 200, { entries: listEntries(db, pathId(params[0]), 50, Number(url.searchParams.get('offset') ?? 0) || 0) }));
  add('GET', '/api/companies/:id/reports/trial-balance', 'user', ({ res, params, url }) => send(res, 200, trialBalance(db, pathId(params[0]), url.searchParams.get('asOf') ?? undefined)));
  add('GET', '/api/companies/:id/reports/trial-balance.csv', 'user', ({ res, params }) =>
    sendBuffer(res, 200, trialBalanceCsv(db, pathId(params[0])), { 'Content-Type': 'text/csv; charset=utf-8', 'Content-Disposition': 'attachment; filename="mizan.csv"' }));
  add('GET', '/api/companies/:id/reports/vat-book', 'user', ({ res, params, url }) => send(res, 200, vatPurchaseBook(db, pathId(params[0]), periodParam(url))));
  add('GET', '/api/companies/:id/reports/atk-summary', 'user', ({ res, params, url }) => send(res, 200, atkSummary(db, pathId(params[0]), periodParam(url))));
  add('GET', '/api/companies/:id/reports/vat-book.csv', 'user', ({ res, params, url }) =>
    sendBuffer(res, 200, vatBookCsv(db, pathId(params[0]), periodParam(url)), { 'Content-Type': 'text/csv; charset=utf-8', 'Content-Disposition': 'attachment; filename="kdv-alis-defteri.csv"' }));
  // ---- Arşiv / ibraz ----
  const optCents = (v: string | null, label: string): number | undefined => {
    if (v === null || v.trim() === '') return undefined;
    const r = parseMoney(v, 'auto');
    if (!r.ok) throw new AppError(400, 'BAD_AMOUNT', `${label}: geçersiz tutar`);
    return r.cents;
  };
  add('GET', '/api/companies/:id/archive', 'user', ({ res, params, url }) => {
    const g = (k: string): string | undefined => url.searchParams.get(k) ?? undefined;
    send(res, 200, searchInvoices(db, pathId(params[0]), {
      from: g('from'), to: g('to'), q: g('q'), minCents: optCents(url.searchParams.get('min'), 'En az'), maxCents: optCents(url.searchParams.get('max'), 'En çok'),
      limit: url.searchParams.has('limit') ? Number(g('limit')) : undefined, offset: url.searchParams.has('offset') ? Number(g('offset')) : undefined,
    }));
  });
  add('GET', '/api/companies/:id/invoices/:id2/document', 'user', ({ res, actor, params }) => {
    const f = openInvoiceDocument(db, cfg.dataDir, uid(actor), pathId(params[0]), pathId(params[1]));
    sendBuffer(res, 200, f.data, { 'Content-Type': f.mime, 'Content-Disposition': 'inline; filename="fatura-belgesi"', 'Content-Security-Policy': "sandbox; default-src 'none'" });
  });
  add('GET', '/api/companies/:id/archive/package', 'user', ({ res, actor, params, url }) => {
    const r = buildPresentationPackage(db, cfg.dataDir, uid(actor), pathId(params[0]), { from: url.searchParams.get('from') ?? undefined, to: url.searchParams.get('to') ?? undefined });
    sendBuffer(res, 200, r.zip, { 'Content-Type': 'application/zip', 'Content-Disposition': 'attachment; filename="ibraz-paketi.zip"', 'X-Package-Complete': String(r.complete), 'X-Package-Problems': String(r.problems.length), 'Access-Control-Expose-Headers': 'X-Package-Complete, X-Package-Problems' });
  });
  add('GET', '/api/companies/:id/integrity', 'user', ({ res, params }) => {
    const id = pathId(params[0]);
    send(res, 200, { ledger: reconcileLedger(db, id), audit: verifyAuditChain(db, id) });
  });
  add('POST', '/api/companies/:id/periods', 'user', async ({ req, res, actor, params }) => {
    const b = await readJson(req, 4096);
    setPeriodLock(db, uid(actor), pathId(params[0]), str(b, 'period', 7, true), b.locked === true);
    send(res, 200, { ok: true });
  });

  // ---- Talepler ----
  add('GET', '/api/companies/:id/requests', 'user', ({ res, params }) => send(res, 200, { requests: listRequests(db, pathId(params[0])) }));
  add('POST', '/api/companies/:id/requests', 'user', async ({ req, res, actor, params }) => {
    const b = await readJson(req, 8192);
    const due = str(b, 'dueDate', 10);
    send(res, 201, { id: createRequest(db, uid(actor), pathId(params[0]), str(b, 'title', 120, true), str(b, 'detail', 1000), due === '' ? null : due) });
  });
  add('POST', '/api/requests/bulk', 'user', async ({ req, res, actor, access }) => {
    const b = await readJson(req, 32 * 1024);
    if (!Array.isArray(b.companyIds)) throw new AppError(400, 'BAD_INPUT', 'firma listesi gerekli');
    const due = str(b, 'dueDate', 10);
    const ids = b.companyIds.map((x) => int(x, 'firma')); for (const id of ids) assertCompany(access, id); // biri izinsizse hiçbiri yazılmaz
    send(res, 201, { created: createRequests(db, uid(actor), ids, str(b, 'title', 120, true), str(b, 'detail', 1000), due === '' ? null : due) });
  });
  add('POST', '/api/companies/:id/requests/:id2/close', 'user', ({ res, actor, params }) => {
    closeRequest(db, uid(actor), pathId(params[0]), pathId(params[1]));
    send(res, 200, { ok: true });
  });

  // ---- Banka, KDV devri, demirbaş (docs/KALAN_KONULAR_V4.md) ----
  const bankFile = async (b: Record<string, unknown>) => {
    const { table: raw, buf, filename } = await tableFromBody(b, true); const h = findBankHeader(raw); const am = autoMap(h.table.headers, BANK_FIELDS); let mapping: Mapping<BankField> = am.mapping;
    if (b.mapping !== undefined) try { mapping = validateMapping(b.mapping, BANK_FIELDS, h.table.headers.length); } catch (e) { throw new AppError(400, 'BAD_MAPPING', (e as Error).message); }
    return { ...h, buf, filename, mapping, am, fmt: moneyFmt(b.moneyFormat ?? 'auto') };
  };
  add('GET', '/api/companies/:id/bank', 'user', ({ res, params, url }) => send(res, 200, bankView(db, pathId(params[0]), url.searchParams.get('account') ?? '1020', url.searchParams.get('filter') === 'all' ? 'all' : 'open')));
  add('POST', '/api/companies/:id/bank/preview', 'user', async ({ req, res, params }) => {
    const b = await readJson(req); const f = await bankFile(b); const out = { headers: f.table.headers, mapping: f.mapping, ambiguous: f.am.ambiguous, missingRequired: f.am.missingRequired, fields: BANK_FIELDS };
    if (b.mapping === undefined && (!f.found || f.am.missingRequired.length || f.am.ambiguous.length)) return send(res, 200, { ...out, preview: null });
    send(res, 200, { ...out, ambiguous: [], missingRequired: [], preview: previewBank(db, pathId(params[0]), str(b, 'account', 20, true), f.table, f.offset, f.mapping, f.fmt) });
  });
  add('POST', '/api/companies/:id/bank/import', 'user', async ({ req, res, actor, params }) => {
    const b = await readJson(req); const f = await bankFile(b);
    send(res, 201, once(db, uid(actor), idem(req), () => importBank(db, uid(actor), pathId(params[0]), str(b, 'account', 20, true), f.table, f.offset, f.mapping, f.fmt, f.filename, f.buf, { expectedNew: int(b.expectedNew, 'hareket sayısı'), acknowledgeGap: b.acknowledgeGap === true })));
  });
  add('POST', '/api/companies/:id/bank/batches/:id2/undo', 'user', ({ res, actor, params }) => { undoBankImport(db, uid(actor), pathId(params[0]), pathId(params[1])); send(res, 200, { ok: true }); });
  add('POST', '/api/companies/:id/bank/lines/:id2/match', 'user', async ({ req, res, actor, params }) => {
    const b = await readJson(req, 16 * 1024); const ids = b.entryIds === undefined ? undefined : Array.isArray(b.entryIds) ? b.entryIds.slice(0, 61).map((x) => int(x, 'fiş')) : [];
    const inp: MatchInput = { kind: str(b, 'kind', 20, true) as MatchInput['kind'], entryIds: ids, payrollId: b.payrollId === undefined ? undefined : int(b.payrollId, 'bordro'), payKind: str(b, 'payKind', 10), partyKey: str(b, 'partyKey', 250), code: str(b, 'code', 20), note: str(b, 'note', 200), acknowledgeAdvance: b.acknowledgeAdvance === true, acknowledgeDuplicate: b.acknowledgeDuplicate === true, closeFx: b.closeFx === true };
    send(res, 201, once(db, uid(actor), idem(req), () => matchLine(db, uid(actor), pathId(params[0]), pathId(params[1]), inp)));
  });
  add('POST', '/api/companies/:id/bank/lines/:id2/unmatch', 'user', ({ res, actor, params }) => { unmatchLine(db, uid(actor), pathId(params[0]), pathId(params[1])); send(res, 200, { ok: true }); });
  add('POST', '/api/companies/:id/vat-carry', 'user', async ({ req, res, actor, params }) => { const b = await readJson(req, 4096); setVatCarry(db, uid(actor), pathId(params[0]), str(b, 'kind', 10, true), str(b, 'period', 7, true), cents(b.amount, 'auto', 'tutar')); send(res, 200, { ok: true }); });
  add('GET', '/api/companies/:id/assets', 'user', ({ res, params }) => { const co = pathId(params[0]); send(res, 200, { assets: listAssets(db, co), runs: listRuns(db, co), next: previewDepreciation(db, co) }); });
  add('POST', '/api/companies/:id/assets', 'user', async ({ req, res, actor, params }) => {
    const b = await readJson(req, 8192); const inp = { code: str(b, 'code', 10, true), name: str(b, 'name', 200, true), inUse: str(b, 'inUse', 10, true), costCents: cents(b.cost, 'auto', 'maliyet'), accumCents: str(b, 'accum', 20).trim() === '' ? 0 : cents(b.accum, 'auto', 'birikmiş amortisman'), firstYear: int(b.firstYear, 'yıl'), ...(b.years === undefined || b.years === '' ? {} : { rateBp: yearsBp(b.years) }) };
    send(res, 201, once(db, uid(actor), idem(req), () => addOpeningAsset(db, uid(actor), pathId(params[0]), inp)));
  });
  add('POST', '/api/companies/:id/assets/:id2/cancel', 'user', ({ res, actor, params }) => { cancelOpeningAsset(db, uid(actor), pathId(params[0]), pathId(params[1])); send(res, 200, { ok: true }); });
  add('POST', '/api/companies/:id/assets/:id2/dispose', 'user', async ({ req, res, actor, params }) => {
    const b = await readJson(req, 8192); const inp: DisposalInput = { date: str(b, 'date', 10, true), sale: b.sold !== true ? null : { customerName: str(b, 'customerName', 200, true), customerTaxId: str(b, 'customerTaxId', 40), docNo: str(b, 'docNo', 40, true), netCents: cents(b.net, 'auto', 'satış tutarı'), vatPercent: Number(b.vatPercent), zeroBox: str(b, 'zeroBox', 4) || null, paidAccountCode: str(b, 'paidAccountCode', 20) || undefined } };
    send(res, 201, once(db, uid(actor), idem(req), () => disposeAsset(db, uid(actor), pathId(params[0]), pathId(params[1]), inp)));
  });
  add('POST', '/api/companies/:id/depreciation', 'user', async ({ req, res, actor, params }) => { const b = await readJson(req, 4096); send(res, 201, once(db, uid(actor), idem(req), () => postDepreciation(db, uid(actor), pathId(params[0]), int(b.year, 'yıl'), int(b.expectedTotal, 'toplam')))); });

  // ---- Eski programdan geçiş (docs/VERI_AKTARIMI_V7.md) ----
  const transferKind = (v: unknown): FileKind => { if (!KINDS.includes(v as FileKind)) throw new AppError(400, 'BAD_INPUT', 'Dosya türü geçersiz'); return v as FileKind; };
  const transferIn = async (b: Record<string, unknown>) => {
    const kind = transferKind(b.kind); const { table: raw, buf, filename } = await tableFromBody(b, true); const h = findHeader(raw, kind), am = autoMap(h.table.headers, SPEC[kind]); let mapping: Mapping<string> = am.mapping;
    if (b.mapping !== undefined) try { mapping = validateMapping(b.mapping, SPEC[kind], h.table.headers.length); } catch (e) { throw new AppError(400, 'BAD_MAPPING', (e as Error).message); }
    const dec = typeof b.decisions === 'object' && b.decisions !== null && !Array.isArray(b.decisions) ? Object.fromEntries(Object.entries(b.decisions as Record<string, unknown>).filter((x): x is [string, string] => typeof x[1] === 'string').slice(0, 20_000)) : {};
    const opt: TransferOptions = { openingDate: str(b, 'openingDate', 10), decisions: dec, assetCode: str(b, 'assetCode', 10), firstYear: b.firstYear === undefined || b.firstYear === null || b.firstYear === '' ? null : int(Number(b.firstYear), 'yıl') };
    return { kind, buf, filename, am, found: h.found, headers: h.table.headers, file: { table: h.table, offset: h.offset, mapping, fmt: moneyFmt(b.moneyFormat ?? 'auto') }, opt };
  };
  add('GET', '/api/companies/:id/transfer', 'user', ({ res, params }) => send(res, 200, transferStatus(db, pathId(params[0]))));
  add('POST', '/api/companies/:id/transfer/setup', 'user', async ({ req, res, actor, params }) => { const b = await readJson(req, 4096); saveSetup(db, uid(actor), pathId(params[0]), str(b, 'cutoff', 10, true), str(b, 'sourceName', 80)); send(res, 200, { ok: true }); });
  add('POST', '/api/companies/:id/transfer/preview', 'user', async ({ req, res, params }) => {
    const b = await readJson(req), t = await transferIn(b), out = { headers: t.headers, mapping: t.file.mapping, fields: SPEC[t.kind] };
    if (b.mapping === undefined && (!t.found || t.am.missingRequired.length || t.am.ambiguous.length)) return send(res, 200, { ...out, preview: null });
    send(res, 200, { ...out, preview: previewTransfer(db, pathId(params[0]), t.kind, t.file, t.opt) });
  });
  add('POST', '/api/companies/:id/transfer/import', 'user', async ({ req, res, actor, params }) => {
    const b = await readJson(req), t = await transferIn(b);
    send(res, 201, once(db, uid(actor), idem(req), () => importTransfer(db, uid(actor), pathId(params[0]), t.kind, t.file, t.opt, t.filename, t.buf, { count: int(b.expectedCount, 'kayıt sayısı'), total: Number(b.expectedTotal) })));
  });
  add('POST', '/api/companies/:id/transfer/batches/:id2/undo', 'user', ({ res, actor, params }) => send(res, 200, undoTransfer(db, uid(actor), pathId(params[0]), pathId(params[1]))));
  add('GET', '/api/companies/:id/transfer/batches/:id2/file', 'user', ({ res, params }) => { const f = transferFile(db, pathId(params[0]), pathId(params[1])); sendBuffer(res, 200, f.data, { 'Content-Type': 'application/octet-stream', 'Content-Disposition': 'attachment; filename="eski-program-dosyasi"' }); });
  add('POST', '/api/companies/:id/transfer/complete', 'user', ({ res, actor, params }) => send(res, 200, completeTransfer(db, uid(actor), pathId(params[0]))));
  add('POST', '/api/companies/:id/transfer/reopen', 'user', ({ res, actor, params }) => { reopenTransfer(db, uid(actor), pathId(params[0])); send(res, 200, { ok: true }); });
  add('GET', '/api/transfer-template', 'user', ({ res, url }) => sendBuffer(res, 200, Buffer.from(templateCsv(transferKind(url.searchParams.get('kind')), (['sq', 'en'] as const).find((l) => l === url.searchParams.get('lang')) ?? 'tr')), { 'Content-Type': 'text/csv; charset=utf-8', 'Content-Disposition': 'attachment; filename="ornek.csv"' }));

  // ---- Bordro (docs/BORDRO_MUKELLEF_ATK_V3.md) ----
  const emp = (b: Record<string, unknown>): EmployeeInput => ({ firstName: str(b, 'firstName', 80, true), lastName: str(b, 'lastName', 80, true), personalNo: str(b, 'personalNo', 20, true), birthDate: str(b, 'birthDate', 10, true), startDate: str(b, 'startDate', 10, true), endDate: str(b, 'endDate', 10) || null, grossCents: cents(b.gross, 'auto', 'brüt ücret'), weeklyHours: int(b.weeklyHours, 'haftalık saat'), primary: b.primary !== false, pension: b.pension !== false, taxable: b.taxable !== false });
  const hrs = (v: unknown, l: string): number => (v === undefined || v === null || String(v).trim() === '' ? 0 : cents(v, 'auto', l));
  const payRows = (b: Record<string, unknown>): PayRow[] => {
    if (!Array.isArray(b.rows) || b.rows.length > 2000) throw new AppError(400, 'BAD_INPUT', 'çalışan satırları gerekli');
    return b.rows.map((x) => { const o = (typeof x === 'object' && x !== null ? x : {}) as Record<string, unknown>;
      const base = o.base === undefined || String(o.base).trim() === '' ? {} : { base: cents(o.base, 'auto', 'temel ücret') };
      return { employeeId: int(o.employeeId, 'çalışan'), ...base, overtimeH: hrs(o.overtimeH, 'fazla mesai saati'), holidayH: hrs(o.holidayH, 'hafta sonu/tatil saati'), nightH: hrs(o.nightH, 'gece saati'), bonus: hrs(o.bonus, 'ek ödeme'), deduction: hrs(o.deduction, 'kesinti') }; });
  };
  add('GET', '/api/companies/:id/employees', 'user', ({ res, params }) => send(res, 200, { employees: listEmployees(db, pathId(params[0])) }));
  add('POST', '/api/companies/:id/employees', 'user', async ({ req, res, actor, params }) => { const b = await readJson(req, 8192); send(res, 201, once(db, uid(actor), idem(req), () => saveEmployee(db, uid(actor), pathId(params[0]), null, emp(b)))); });
  add('POST', '/api/companies/:id/employees/:id2', 'user', async ({ req, res, actor, params }) => { const b = await readJson(req, 8192); send(res, 200, saveEmployee(db, uid(actor), pathId(params[0]), pathId(params[1]), emp(b))); });
  add('GET', '/api/companies/:id/payroll', 'user', ({ res, params, url }) => send(res, 200, { payroll: getPayroll(db, pathId(params[0]), periodParam(url)) }));
  add('POST', '/api/companies/:id/payroll/preview', 'user', async ({ req, res, params }) => { const b = await readJson(req, 512 * 1024); send(res, 200, previewPayroll(db, pathId(params[0]), str(b, 'period', 7, true), payRows(b))); });
  add('POST', '/api/companies/:id/payroll', 'user', async ({ req, res, actor, params }) => {
    const b = await readJson(req, 512 * 1024); const rows = payRows(b);
    send(res, 201, once(db, uid(actor), idem(req), () => postPayroll(db, uid(actor), pathId(params[0]), str(b, 'period', 7, true), rows, int(b.expectedNet, 'net toplam'), b.acknowledge === true)));
  });
  add('POST', '/api/companies/:id/payroll/:id2/pay', 'user', async ({ req, res, actor, params }) => {
    const b = await readJson(req, 4096);
    send(res, 201, once(db, uid(actor), idem(req), () => payPayroll(db, uid(actor), pathId(params[0]), pathId(params[1]), str(b, 'kind', 10, true), str(b, 'date', 10, true), str(b, 'accountCode', 20, true))));
  });
  // ---- Müşteri istekleri ve yetki ----
  add('POST', '/api/customer-logins/:id/finance', 'user', async ({ req, res, actor, params }) => { const b = await readJson(req, 1024); setFinance(db, uid(actor), pathId(params[0]), b.on === true); send(res, 200, { ok: true }); });
  add('GET', '/api/companies/:id/asks', 'user', ({ res, params }) => send(res, 200, { asks: listAsks(db, pathId(params[0])) }));
  add('POST', '/api/companies/:id/asks/:id2/answer', 'user', async ({ req, res, actor, params }) => {
    const b = await readJson(req, 15 * 1024 * 1024); const f = str(b, 'contentBase64', 15 * 1024 * 1024);
    answerAsk(db, uid(actor), pathId(params[0]), pathId(params[1]), { reject: b.reject === true, reply: str(b, 'reply', 1000), file: f ? { name: str(b, 'filename', 200, true), data: Buffer.from(f, 'base64') } : null });
    send(res, 200, { ok: true });
  });
  // ---- ATK dosyaları ----
  const fk = (v: string): FilingKind => v as FilingKind; // geçerlilik prepareFiling'de
  add('GET', '/api/companies/:id/filings', 'user', ({ res, params, url }) => {
    const co = pathId(params[0]), p = periodParam(url); const vat = (db.prepare('SELECT vat_registered AS v FROM companies WHERE id = ?').get(co) as { v: number } | undefined)?.v === 1;
    const kinds: FilingKind[] = vat ? ['payroll', 'purchases', 'sales', 'vat'] : ['payroll'];
    send(res, 200, { ready: kinds.map((k) => { const { rows, ...x } = prepareFiling(db, co, k, p); return { ...x, count: rows.length, ...(k === 'vat' ? { boxes: rows.map((r) => ({ label: r.text.filter(Boolean).join(' '), cents: r.amounts.a ?? 0 })) } : {}) }; }), filings: listFilings(db, co, p), templates: listTemplates(db) });
  });
  add('POST', '/api/companies/:id/filings', 'user', async ({ req, res, actor, params }) => { const b = await readJson(req, 4096); send(res, 201, await approveFiling(db, uid(actor), pathId(params[0]), fk(str(b, 'kind', 20, true)), str(b, 'period', 7, true), str(b, 'hash', 64, true), str(b, 'password', 200, true))); });
  add('GET', '/api/companies/:id/filings/:id2/file', 'user', ({ res, params }) => { const f = filingFile(db, pathId(params[0]), pathId(params[1])); sendBuffer(res, 200, f.data, { 'Content-Type': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', 'Content-Disposition': `attachment; filename="${f.name}"` }); });
  add('POST', '/api/companies/:id/filings/:id2/receipt', 'user', async ({ req, res, actor, params }) => { const b = await readJson(req, 4096); recordReceipt(db, uid(actor), pathId(params[0]), pathId(params[1]), str(b, 'receiptNo', 60, true), str(b, 'filedOn', 10, true)); send(res, 201, { ok: true }); });
  add('POST', '/api/atk-templates', 'user', async ({ req, res, actor }) => { const b = await readJson(req); await saveTemplate(db, uid(actor), str(b, 'kind', 20, true), Buffer.from(str(b, 'contentBase64', 8 * 1024 * 1024, true), 'base64')); send(res, 201, { ok: true }); });

  // ---- Diğer beyanlar (docs/DIGER_BEYANLAR.md) ----
  const yearParam = (url: URL): number => { const y = url.searchParams.get('year') ?? ''; if (!/^20\d\d$/.test(y)) throw new AppError(400, 'BAD_PERIOD', 'Yıl geçersiz'); return Number(y); };
  const maybe = (v: unknown, l: string): number | null => (v === undefined || v === null || String(v).trim() === '' ? null : cents(v, 'auto', l));
  const obj = (v: unknown): Record<string, unknown> => (typeof v === 'object' && v !== null && !Array.isArray(v) ? (v as Record<string, unknown>) : {});
  add('GET', '/api/companies/:id/tax/settings', 'user', ({ res, params, url }) => { const co = pathId(params[0]), y = yearParam(url); send(res, 200, { settings: taxSettings(db, co, y), accounts: incomeAccounts(db, co, y) }); });
  add('POST', '/api/companies/:id/tax/settings', 'user', async ({ req, res, actor, params }) => { const b = await readJson(req, 64 * 1024); saveTaxSettings(db, uid(actor), pathId(params[0]), { year: int(b.year, 'yıl'), form: str(b, 'form', 10, true), regime: str(b, 'regime', 10, true), method: str(b, 'method', 10, true), startYear: int(b.startYear, 'işe başlama yılı'), classes: obj(b.classes) }); send(res, 201, { ok: true }); });
  add('GET', '/api/companies/:id/tax/forms', 'user', ({ res, params, url }) => {
    const co = pathId(params[0]), kind = url.searchParams.get('kind') ?? '', period = url.searchParams.get('period') ?? ''; const prepared = prepareTax(db, co, kind, period);
    send(res, 200, { prepared, input: kind === 'annual' ? taxInput(db, co, 'annual', period) : kind === 'wht' ? null : taxInput(db, co, 'quarter', period), filings: listTaxFilings(db, co, kind, period), payments: listTaxPayments(db, co, kind, period), open: taxOpen(db, co, kind as TaxKind, period) });
  });
  add('POST', '/api/companies/:id/tax/inputs', 'user', async ({ req, res, actor, params }) => {
    const b = await readJson(req, 32 * 1024); const v = obj(b.values); const kind = str(b, 'kind', 10, true);
    const losses = (Array.isArray(b.losses) ? b.losses.slice(0, 20) : []).map((x) => { const o = obj(x); return { year: int(o.year, 'zarar yılı'), amount: cents(o.amount, 'auto', 'zarar tutarı') }; });
    saveTaxInput(db, uid(actor), pathId(params[0]), kind, str(b, 'period', 7, true), Object.fromEntries((kind === 'annual' ? ANNUAL_FIELDS : QUARTER_FIELDS).map((k) => [k, maybe(v[k], 'tutar')])), { priorLoss: b.priorLoss === true, losses }); send(res, 201, { ok: true });
  });
  add('POST', '/api/companies/:id/tax/filings', 'user', async ({ req, res, actor, params }) => { const b = await readJson(req, 4096); send(res, 201, await approveTax(db, uid(actor), pathId(params[0]), str(b, 'kind', 10, true) as TaxKind, str(b, 'period', 7, true), str(b, 'hash', 64, true), str(b, 'password', 200, true))); });
  add('GET', '/api/companies/:id/tax/filings/:id2/file', 'user', ({ res, params }) => { const f = taxFile(db, pathId(params[0]), pathId(params[1])); sendBuffer(res, 200, f.data, { 'Content-Type': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet', 'Content-Disposition': `attachment; filename="${f.name}"` }); });
  add('POST', '/api/companies/:id/tax/filings/:id2/receipt', 'user', async ({ req, res, actor, params }) => { const b = await readJson(req, 4096); recordTaxReceipt(db, uid(actor), pathId(params[0]), pathId(params[1]), str(b, 'receiptNo', 60), str(b, 'filedOn', 10, true)); send(res, 201, { ok: true }); });
  add('POST', '/api/companies/:id/tax/payments', 'user', async ({ req, res, actor, params }) => { const b = await readJson(req, 4096); send(res, 201, once(db, uid(actor), idem(req), () => payTax(db, uid(actor), pathId(params[0]), { kind: str(b, 'kind', 10, true) as TaxKind, period: str(b, 'period', 7, true), date: str(b, 'date', 10, true), amountCents: cents(b.amount, 'auto', 'tutar'), moneyCode: str(b, 'accountCode', 20, true) }))); });
  add('GET', '/api/companies/:id/tax/wht', 'user', ({ res, params, url }) => { const co = pathId(params[0]); send(res, 200, { records: listWht(db, co, periodParam(url)), leases: listLeases(db, co), form: taxSettings(db, co, Number(periodParam(url).slice(0, 4)))?.form ?? null }); });
  add('POST', '/api/companies/:id/tax/wht', 'user', async ({ req, res, actor, params }) => {
    const b = await readJson(req, 8192); const rate = maybe(b.rate, 'oran');
    send(res, 201, once(db, uid(actor), idem(req), () => recordWht(db, uid(actor), pathId(params[0]), { kind: str(b, 'kind', 20, true) as WhtKind, leaseId: b.leaseId === null || b.leaseId === undefined ? null : int(b.leaseId, 'sözleşme'), payeeName: str(b, 'payeeName', 160), payeeTaxId: str(b, 'payeeTaxId', 30), date: str(b, 'date', 10, true), grossCents: cents(b.gross, 'auto', 'tutar'), rateBp: rate, treaty: str(b, 'treaty', 200), invoiced: b.invoiced === true, totalCents: maybe(b.total, 'KDV dahil tutar'), expenseCode: str(b, 'expenseCode', 20), moneyCode: str(b, 'accountCode', 20, true), acknowledgeDuplicate: b.acknowledge === true })));
  });
  add('POST', '/api/companies/:id/tax/leases', 'user', async ({ req, res, actor, params }) => { const b = await readJson(req, 4096); send(res, 201, once(db, uid(actor), idem(req), () => addLease(db, uid(actor), pathId(params[0]), { name: str(b, 'name', 160, true), taxId: str(b, 'taxId', 30, true), areaCenti: cents(b.area, 'auto', 'alan'), monthlyCents: cents(b.monthly, 'auto', 'aylık kira'), from: str(b, 'from', 10, true) }))); });
  add('POST', '/api/companies/:id/tax/leases/:id2/end', 'user', async ({ req, res, actor, params }) => { const b = await readJson(req, 1024); endLease(db, uid(actor), pathId(params[0]), pathId(params[1]), str(b, 'to', 10, true)); send(res, 200, { ok: true }); });
  add('GET', '/api/companies/:id/tax/certificates', 'user', ({ res, params, url }) => send(res, 200, { certificates: certificates(db, pathId(params[0]), yearParam(url)) }));
  add('GET', '/api/companies/:id/tax/staff', 'user', ({ res, params }) => send(res, 200, { staff: staffList(db, pathId(params[0])) }));
  add('POST', '/api/companies/:id/tax/staff/approve', 'user', async ({ req, res, actor, params }) => { const b = await readJson(req, 128 * 1024); const rows = (Array.isArray(b.rows) ? b.rows : []).map((x) => { const o = obj(x); return { id: int(o.id, 'çalışan'), hash: str(o, 'hash', 64, true) }; }); send(res, 201, approveStaff(db, uid(actor), pathId(params[0]), rows, str(b, 'password', 200, true))); });
  add('POST', '/api/companies/:id/tax/staff/:id2', 'user', async ({ req, res, actor, params }) => { const b = await readJson(req, 4096); saveStaffInfo(db, uid(actor), pathId(params[0]), pathId(params[1]), { education: str(b, 'education', 20, true), profession: str(b, 'profession', 80, true), position: str(b, 'position', 80, true) }); send(res, 200, { ok: true }); });

  // ---- Müşteri cihazı (mobil) ----
  add('GET', '/api/m/summary', 'device', ({ res, actor, url }) => send(res, 200, clientSummary(db, requireFinance(db, actor).companyId, periodParam(url))));
  add('GET', '/api/m/news', 'device', ({ res, actor }) => { const { companyId, sessionId } = requireDevice(actor); send(res, 200, { items: clientNews(db, companyId, sessionId) }); });
  add('GET', '/api/m/payrolls', 'device', ({ res, actor }) => send(res, 200, { payrolls: payrollPeriods(db, requireFinance(db, actor).companyId) }));
  add('GET', '/api/m/payroll', 'device', ({ res, actor, url }) => { const { companyId } = requireFinance(db, actor); const p = getPayroll(db, companyId, periodParam(url)); if (!p) throw new AppError(404, 'NOT_FOUND', 'Bordro bulunamadı'); const { entryId: _e, payments: _p, ...x } = p; send(res, 200, x); });
  add('GET', '/api/m/asks', 'device', ({ res, actor }) => send(res, 200, { asks: listAsks(db, requireFinance(db, actor).companyId) }));
  add('POST', '/api/m/asks', 'device', async ({ req, res, actor }) => { const { companyId, loginId } = requireFinance(db, actor); const b = await readJson(req, 4096); send(res, 201, createAsk(db, companyId, loginId, str(b, 'kind', 20, true), str(b, 'note', 500))); });
  add('GET', '/api/m/file', 'device', ({ res, actor, url }) => { const f = clientFile(db, requireFinance(db, actor).companyId, pathId(url.searchParams.get('id') ?? undefined)); sendBuffer(res, 200, f.data, { 'Content-Type': f.mime, 'Content-Disposition': 'attachment; filename="belge"', 'Content-Security-Policy': "sandbox; default-src 'none'" }); });
  add('POST', '/api/m/documents', 'device', async ({ req, res, actor, url }) => {
    const { companyId, sessionId } = requireDevice(actor);
    const rq = url.searchParams.get('requestId');
    const body = await readBody(req, MAX_UPLOAD_BYTES + 1024);
    const r = uploadDocument(db, cfg.dataDir, companyId, sessionId, body, rq === null ? null : pathId(rq, 'requestId'), undefined, url.searchParams.get('kind') === 'z' ? 'z' : '');
    readLater(companyId, r);
    send(res, 201, r);
  });
  add('GET', '/api/m/documents', 'device', ({ res, actor }) => {
    const { companyId } = requireDevice(actor);
    const docs = (listDocuments(db, companyId) as Array<Record<string, unknown>>).map((d) => ({ id: d.id, createdAt: d.createdAt, status: d.status, detail: d.status === 'YENIDEN_ISTENDI' || d.status === 'REDDEDILDI' ? d.detail : '', supplier: d.supplier, total: d.totalText, requestId: d.requestId, z: d.z === true }));
    send(res, 200, { documents: docs });
  });
  add('GET', '/api/m/requests', 'device', ({ res, actor }) => {
    const { companyId } = requireDevice(actor);
    send(res, 200, { requests: listRequests(db, companyId) });
  });
  return R;
}

/** net üçüncü parametreyle değiştirilebilir: tünel kapısı aynı uygulamayı daha dar kuralla sunar. */
export function createApp(db: DB, cfg: AppConfig): (req: IncomingMessage, res: ServerResponse, net?: NetPolicy) => Promise<void> {
  const sub = new Subscription(db, cfg.subscription);
  const routes = buildRoutes(db, cfg.till ? cfg : { ...cfg, till: new TillWatcher(db, { writable: () => sub.status().writable }) }, sub);
  const base: NetPolicy = { ...cfg.net, lanPanel: () => lanPanel(db) };
  const nobody: Access = { userId: 0, name: '', role: null, perms: new Set(), companies: new Set(), mustChange: false };
  const limiter = new RateLimiter(base.ratePerMinute ?? 300);
  return async (req, res, net = base) => {
    try {
      const url = new URL(req.url ?? '/', 'http://localhost');
      const method = req.method ?? 'GET';
      const ip = clientIp(req, net.trustProxy === true, net.tunnel === true);
      assertNetwork(req, url.pathname, net);
      if (url.pathname.startsWith('/api/')) limiter.hit(ip);
      if (!url.pathname.startsWith('/api/')) {
        const s = method === 'GET' ? STATIC[url.pathname] : undefined;
        if (!s) throw new AppError(404, 'NOT_FOUND', 'Bulunamadı');
        const html = s.type.startsWith('text/html');
        sendBuffer(res, 200, readFileSync(join(PUBLIC_DIR, s.file)), { 'Content-Type': s.type, ...(html ? { 'Content-Security-Policy': HTML_CSP } : {}) });
        return;
      }
      for (const r of routes) {
        if (r.method !== method) continue;
        const m = r.re.exec(url.pathname);
        if (!m) continue;
        const actor = r.auth === 'none' ? ({ kind: 'user', userId: 0, sessionId: 0 } as Actor) : authenticate(db, bearer(req));
        const access = r.auth === 'user' ? authorize(db, requireUser(actor).userId, method, r.path, m.slice(1), isLocalOffice(req, net)) : nobody;
        if (r.auth === 'device') requireDevice(actor);
        sub.assertWritable(method, r.path, r.auth === 'device');
        await r.h({ req, res, actor, access, params: m.slice(1), url, ip });
        return;
      }
      throw new AppError(404, 'NOT_FOUND', 'Uç nokta bulunamadı');
    } catch (e) {
      if (!res.headersSent) sendError(res, e);
      else res.end();
    }
  };
}

// ---- Başlatma ----
if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  const problem = startupProblem(process.env);
  if (problem) {
    console.error(problem);
    process.exit(1);
  }
  const dataDir = resolve(process.env.DATA_DIR ?? join(here, '..', 'data'));
  const db = openDb(join(dataDir, 'muhasebe.db'));
  const secret = loadSecret(dataDir);
  const nUsers = (db.prepare('SELECT COUNT(*) n FROM users').get() as { n: number }).n;
  if (nUsers === 0) {
    // Canlı/barındırılan ortamda (NODE_ENV=production) parola ZORUNLU ortam değişkeni; rastgele parola günlüğe yazılmaz.
    if (process.env.NODE_ENV === 'production' && !process.env.DEMO_PASSWORD) {
      console.error('DEMO_PASSWORD ortam değişkeni zorunlu (production). Başlatılmadı.');
      process.exit(1);
    }
    const pw = process.env.DEMO_PASSWORD ?? randomBytes(9).toString('base64url');
    createUser(db, 'muhasebeci@demo.local', 'Demo Muhasebeci', pw);
    if (!process.env.DEMO_PASSWORD) console.log(`\n[ilk kurulum] Büro kullanıcısı: muhasebeci@demo.local  parola: ${pw}\n(Bu parola yalnız bir kez gösterilir.)\n`);
    else console.log('\n[ilk kurulum] Büro kullanıcısı: muhasebeci@demo.local (parola DEMO_PASSWORD ortam değişkeninden)\n');
    if (process.env.DEMO_SEED === '1') {
      const uid0 = (db.prepare('SELECT id FROM users ORDER BY id LIMIT 1').get() as { id: number }).id;
      try {
        const r = await seedDemo(db, dataDir, secret, uid0, join(here, '..', 'samples'));
        console.log('[tohum veri]', JSON.stringify(r));
      } catch (e) {
        console.error('[tohum veri] başarısız (sunucu yine de başlar):', (e as Error).message); // güvenli taraf: boş demo
      }
    }
  }
  const backup = new BackupService(db, dataDir, process.env.BACKUP_DIR || null); // konum geçersizse başlamaz
  if (!process.env.BACKUP_DIR) console.log('[yedek] KAPALI: BACKUP_DIR tanımlı değil');
  const till = new TillWatcher(db, { writable: () => new Subscription(db).status().writable });
  const app = createApp(db, { dataDir, secret, backup, till, backupDir: process.env.BACKUP_DIR || null, autoRead: true, net: { trustProxy: process.env.TRUST_PROXY === '1', lanPhoneOnly: process.env.LAN_PHONE_ONLY === '1' } });
  const port = Number(process.env.PORT ?? 3000);
  const host = process.env.HOST ?? '127.0.0.1';
  const server = createServer((req, res) => void app(req, res));
  server.requestTimeout = 60_000;
  server.headersTimeout = 20_000;
  // Tünel kapısı: yalnız bu bilgisayarda dinler, yalnız telefon yolları, HTTPS başlığı zorunlu. Açılamazsa program yerel ağda çalışmayı sürdürür.
  const tp = Number(process.env.TUNNEL_PORT ?? 0);
  if (Number.isInteger(tp) && tp > 1023 && tp < 65536) {
    const t = createServer((req, res) => void app(req, res, { tunnel: true, trustProxy: true }));
    t.requestTimeout = 60_000; t.headersTimeout = 20_000;
    t.on('error', (e) => console.error('[tünel] kapı açılamadı, büro dışı erişim kapalı:', e.message));
    t.listen(tp, '127.0.0.1', () => console.log(`[tünel] http://127.0.0.1:${tp} (yalnız telefon yolları)`));
  }
  server.listen(port, host, () => {
    console.log(`Demo: http://${host}:${port}/  (müşteri/mobil: /m)`);
    setTimeout(() => backup.tick(), 5_000).unref();
    setInterval(() => backup.tick(), 3600_000).unref();
    const look = (): void => void till.scan().catch((e: unknown) => console.error('[kasa] tarama:', (e as Error).name)); setTimeout(look, 8_000).unref(); setInterval(look, TILL.tickMs).unref();
  });
}
