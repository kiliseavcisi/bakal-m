import { createServer } from 'node:http';
import type { IncomingMessage, ServerResponse } from 'node:http';
import { randomBytes } from 'node:crypto';
import { existsSync, mkdirSync, readFileSync, writeFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { openDb, AppError } from './db/db.ts';
import type { DB } from './db/db.ts';
import { HTML_CSP, bearer, int, pathId, readBody, readJson, send, sendBuffer, sendError, str } from './http.ts';
import { authenticate, createCustomerLogin, deviceLogin, listCustomerLogins, resetCustomerPassword, setCustomerLoginDisabled, createInvite, createUser, login, logout, redeemInvite, requireDevice, requireUser, revokeDevice, revokeInvite } from './services/auth.ts';
import type { Actor } from './services/auth.ts';
import { applyCompanyImport, createCompany, listCompanies, previewCompanyImport, undoCompanyBatch } from './services/companies.ts';
import { COMPANY_FIELDS, TB_FIELDS, autoMap, validateMapping } from './import/mapping.ts';
import { readTable } from './import/table.ts';
import type { Table } from './import/table.ts';
import { applyOpening, previewOpening } from './services/opening.ts';
import { TesseractExtractor } from './ocr/tesseract.ts';
import type { Extractor } from './ocr/index.ts';
import { seedDemo } from './seed.ts';
import { buildPresentationPackage, openInvoiceDocument, searchInvoices } from './services/archive.ts';
import { extractDocument, listDocuments, readDocumentFile, rejectDocument, uploadDocument, MAX_UPLOAD_BYTES } from './services/documents.ts';
import { approveInvoice, checkInvoice } from './services/invoices.ts';
import type { InvoiceInput } from './services/invoices.ts';
import { listEntries, reconcileLedger, setPeriodLock, trialBalance } from './services/ledger.ts';
import { atkSummary, trialBalanceCsv, vatBookCsv, vatPurchaseBook } from './services/reports.ts';
import { verifyAuditChain } from './services/audit.ts';
import { closeRequest, createRequest, listRequests } from './services/requests.ts';
import { parseMoney } from './core/money.ts';
import type { MoneyFormat } from './core/money.ts';
import { isValidDate } from './core/dates.ts';
import { RULES_VERSION } from './core/vat.ts';
import { addAccount, classifyAccount, listAccounts } from './services/accounts.ts';
import { changePassword, confirmMfa, consumeCode, disableMfa, listUserSessions, mfaEnabled, revokeOtherSessions, startMfa } from './services/mfa.ts';
import { BackupService, loadBackupKey, recoveryCode } from './services/backup.ts';
import { RateLimiter, assertNetwork, clientIp, startupProblem } from './net.ts';
import type { NetPolicy } from './net.ts';
import { checkUserPassword } from './services/auth.ts';

const here = dirname(fileURLToPath(import.meta.url));
const PUBLIC_DIR = resolve(here, '..', 'public');
const STATIC: Record<string, { file: string; type: string }> = {
  '/': { file: 'index.html', type: 'text/html; charset=utf-8' },
  '/m': { file: 'm.html', type: 'text/html; charset=utf-8' },
  '/style.css': { file: 'style.css', type: 'text/css; charset=utf-8' },
  '/dom.js': { file: 'dom.js', type: 'text/javascript; charset=utf-8' },
  '/app.js': { file: 'app.js', type: 'text/javascript; charset=utf-8' },
  '/m.js': { file: 'm.js', type: 'text/javascript; charset=utf-8' },
};

export interface AppConfig {
  dataDir: string;
  extractor?: Extractor; // yoksa Tesseract
  secret: Buffer;
  net?: NetPolicy;
  backup?: BackupService;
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
    vatTreatment: typeof b.vatTreatment === 'string' ? b.vatTreatment : 'suspect',
  };
}

async function tableFromBody(b: Record<string, unknown>): Promise<{ table: Table; buf: Buffer; filename: string }> {
  const filename = str(b, 'filename', 200, true);
  const b64 = str(b, 'contentBase64', 8 * 1024 * 1024, true);
  if (!/^[A-Za-z0-9+/=\r\n]+$/.test(b64)) throw new AppError(400, 'BAD_INPUT', 'contentBase64 geçersiz');
  const buf = Buffer.from(b64, 'base64');
  const table = await readTable(buf, filename);
  return { table, buf, filename };
}

type Handler = (ctx: { req: IncomingMessage; res: ServerResponse; actor: Actor; params: string[]; url: URL; ip: string }) => Promise<void> | void;
interface Route {
  method: string;
  re: RegExp;
  auth: 'none' | 'user' | 'device';
  h: Handler;
}

export function buildRoutes(db: DB, cfg: AppConfig): Route[] {
  const R: Route[] = [];
  const add = (method: string, path: string, auth: Route['auth'], h: Handler): void => {
    R.push({ method, re: new RegExp(`^${path.replace(/\./g, '\\.').replace(/:(\w+)/g, '(\\d+)')}$`), auth, h });
  };
  const uid = (a: Actor): number => requireUser(a).userId;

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
  add('GET', '/api/me', 'user', ({ res }) => send(res, 200, { kind: 'user', rulesVersion: RULES_VERSION }));
  // ---- Büro hesabı güvenliği ve yedek ----
  const sid = (a: Actor): number => a.sessionId;
  add('GET', '/api/security', 'user', ({ res, actor }) => {
    const id = uid(actor);
    send(res, 200, { mfa: mfaEnabled(db, id), sessions: listUserSessions(db, id, sid(actor)), backup: cfg.backup?.status() ?? null });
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
    const { companyId } = requireDevice(actor);
    const c = db.prepare('SELECT name FROM companies WHERE id = ?').get(companyId) as { name: string };
    send(res, 200, { companyName: c.name });
  });

  // ---- Firmalar ----
  add('GET', '/api/companies', 'user', ({ res }) => send(res, 200, { companies: listCompanies(db) }));
  add('POST', '/api/companies', 'user', async ({ req, res, actor }) => {
    const b = await readJson(req, 16 * 1024);
    const id = createCompany(db, uid(actor), { name: str(b, 'name', 200, true), taxId: str(b, 'taxId', 40), vat: b.vat !== false, address: str(b, 'address', 300), email: str(b, 'email', 120), phone: str(b, 'phone', 40) });
    send(res, 201, { id });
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

  // ---- Belgeler / faturalar ----
  add('GET', '/api/companies/:id/documents', 'user', ({ res, params, url }) => {
    send(res, 200, { documents: listDocuments(db, pathId(params[0]), url.searchParams.get('status') ?? undefined) });
  });
  add('GET', '/api/companies/:id/documents/:id2/file', 'user', ({ res, params }) => {
    const f = readDocumentFile(db, cfg.dataDir, pathId(params[0]), pathId(params[1]));
    sendBuffer(res, 200, f.data, { 'Content-Type': f.mime, 'Content-Disposition': 'inline; filename="belge"', 'Content-Security-Policy': "sandbox; default-src 'none'" });
  });
  const extractor: Extractor = cfg.extractor ?? new TesseractExtractor();
  add('POST', '/api/companies/:id/documents/:id2/extract', 'user', async ({ res, params }) => {
    send(res, 200, await extractDocument(db, cfg.dataDir, pathId(params[0]), pathId(params[1]), extractor));
  });
  add('POST', '/api/companies/:id/documents/:id2/reject', 'user', async ({ req, res, actor, params }) => {
    const b = await readJson(req, 4096);
    rejectDocument(db, uid(actor), pathId(params[0]), pathId(params[1]), str(b, 'reason', 300, true), b.reupload === true);
    send(res, 200, { ok: true });
  });
  add('POST', '/api/companies/:id/invoices/check', 'user', async ({ req, res, params }) => {
    const b = await readJson(req, 64 * 1024);
    send(res, 200, checkInvoice(db, pathId(params[0]), parseInvoiceBody(b)));
  });
  add('POST', '/api/companies/:id/invoices', 'user', async ({ req, res, actor, params }) => {
    const b = await readJson(req, 64 * 1024);
    send(res, 201, approveInvoice(db, uid(actor), pathId(params[0]), parseInvoiceBody(b)));
  });

  // ---- Defter / raporlar ----
  add('GET', '/api/companies/:id/entries', 'user', ({ res, params }) => send(res, 200, { entries: listEntries(db, pathId(params[0])) }));
  add('GET', '/api/companies/:id/reports/trial-balance', 'user', ({ res, params, url }) => send(res, 200, trialBalance(db, pathId(params[0]), url.searchParams.get('asOf') ?? undefined)));
  add('GET', '/api/companies/:id/reports/trial-balance.csv', 'user', ({ res, params }) =>
    sendBuffer(res, 200, trialBalanceCsv(db, pathId(params[0])), { 'Content-Type': 'text/csv; charset=utf-8', 'Content-Disposition': 'attachment; filename="mizan.csv"' }));
  const periodParam = (url: URL): string => {
    const p = url.searchParams.get('period') ?? '';
    if (!/^\d{4}-(0[1-9]|1[0-2])$/.test(p)) throw new AppError(400, 'BAD_PERIOD', 'period=YYYY-AA gerekli');
    return p;
  };
  add('GET', '/api/companies/:id/reports/vat-book', 'user', ({ res, params, url }) => send(res, 200, vatPurchaseBook(db, pathId(params[0]), periodParam(url))));
  add('GET', '/api/companies/:id/reports/atk-summary', 'user', ({ res, params, url }) => send(res, 200, atkSummary(db, pathId(params[0]), periodParam(url))));
  add('GET', '/api/companies/:id/reports/vat-book.csv', 'user', ({ res, params, url }) =>
    sendBuffer(res, 200, vatBookCsv(db, pathId(params[0]), periodParam(url)), { 'Content-Type': 'text/csv; charset=utf-8', 'Content-Disposition': 'attachment; filename="kdv-alis-defteri.csv"' }));
  // ---- Arşiv / ibraz ----
  const optCents = (v: string | null, label: string): number | undefined => {
    if (v === null || v.trim() === '') return undefined;
    const r = parseMoney(v, 'eu');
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
  add('POST', '/api/companies/:id/requests/:id2/close', 'user', ({ res, actor, params }) => {
    closeRequest(db, uid(actor), pathId(params[0]), pathId(params[1]));
    send(res, 200, { ok: true });
  });

  // ---- Müşteri cihazı (mobil) ----
  add('POST', '/api/m/documents', 'device', async ({ req, res, actor, url }) => {
    const { companyId, sessionId } = requireDevice(actor);
    const rq = url.searchParams.get('requestId');
    const body = await readBody(req, MAX_UPLOAD_BYTES + 1024);
    send(res, 201, uploadDocument(db, cfg.dataDir, companyId, sessionId, body, rq === null ? null : pathId(rq, 'requestId')));
  });
  add('GET', '/api/m/documents', 'device', ({ res, actor }) => {
    const { companyId } = requireDevice(actor);
    const docs = (listDocuments(db, companyId) as Array<Record<string, unknown>>).map((d) => ({ id: d.id, createdAt: d.createdAt, status: d.status, detail: d.status === 'YENIDEN_ISTENDI' || d.status === 'REDDEDILDI' ? d.detail : '', requestId: d.requestId }));
    send(res, 200, { documents: docs });
  });
  add('GET', '/api/m/requests', 'device', ({ res, actor }) => {
    const { companyId } = requireDevice(actor);
    send(res, 200, { requests: listRequests(db, companyId) });
  });
  return R;
}

export function createApp(db: DB, cfg: AppConfig): (req: IncomingMessage, res: ServerResponse) => Promise<void> {
  const routes = buildRoutes(db, cfg);
  const net = cfg.net ?? {};
  const limiter = new RateLimiter(net.ratePerMinute ?? 300);
  return async (req, res) => {
    try {
      const url = new URL(req.url ?? '/', 'http://localhost');
      const method = req.method ?? 'GET';
      const ip = clientIp(req, net.trustProxy === true);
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
        if (r.auth === 'user') requireUser(actor);
        if (r.auth === 'device') requireDevice(actor);
        await r.h({ req, res, actor, params: m.slice(1), url, ip });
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
  const app = createApp(db, { dataDir, secret, backup, net: { trustProxy: process.env.TRUST_PROXY === '1', lanPhoneOnly: process.env.LAN_PHONE_ONLY === '1' } });
  const port = Number(process.env.PORT ?? 3000);
  const host = process.env.HOST ?? '127.0.0.1';
  const server = createServer((req, res) => void app(req, res));
  server.requestTimeout = 60_000;
  server.headersTimeout = 20_000;
  server.listen(port, host, () => {
    console.log(`Demo: http://${host}:${port}/  (müşteri/mobil: /m)`);
    setTimeout(() => backup.tick(), 5_000).unref();
    setInterval(() => backup.tick(), 3600_000).unref();
  });
}
