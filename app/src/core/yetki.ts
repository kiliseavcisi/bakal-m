// Büro kullanıcılarının yetkileri (docs/KULLANICILAR_V8.md §1). Listede olmayan uç KAPALIDIR.
export type Role = 'owner' | 'accountant' | 'assistant' | 'viewer';
export type Perm = 'self' | 'view' | 'entry' | 'accounting' | 'payroll' | 'filing' | 'clients' | 'companies' | 'office';
export type Scope = 'path' | 'all' | 'invite' | 'device' | 'login' | 'filter' | 'none';

export const ROLE_PERMS: Readonly<Record<Role, readonly Perm[]>> = {
  owner: ['self', 'view', 'entry', 'accounting', 'payroll', 'filing', 'clients', 'companies', 'office'],
  accountant: ['self', 'view', 'entry', 'accounting', 'payroll', 'filing', 'clients', 'companies'],
  assistant: ['self', 'view', 'entry'],
  viewer: ['self', 'view'],
};
export const isRole = (v: unknown): v is Role => typeof v === 'string' && Object.hasOwn(ROLE_PERMS, v);

/** "YÖNTEM /yol" → yetki[@kapsam]. /api/companies/:id… yollarında firma izni kendiliğinden denetlenir, kapsam yazılmaz. */
export const ROUTES: Readonly<Record<string, Perm | `${Perm}@${Exclude<Scope, 'path'>}`>> = {
  // Kendi hesabı
  'GET /api/me': 'self@none', 'POST /api/logout': 'self@none', 'GET /api/subscription': 'self@none', 'GET /api/security': 'self@none',
  'POST /api/security/mfa/start': 'self@none', 'POST /api/security/mfa/confirm': 'self@none', 'POST /api/security/mfa/disable': 'self@none',
  'POST /api/security/password': 'self@none', 'POST /api/security/email': 'self@none', 'POST /api/security/sessions/revoke-others': 'self@none',
  // Büro
  'GET /api/users': 'office@none', 'POST /api/users': 'office@none', 'POST /api/users/:id': 'office@none', 'POST /api/users/:id/disable': 'office@none', 'POST /api/users/:id/reset': 'office@none',
  'POST /api/lan-panel': 'office@none', 'POST /api/subscription': 'office@none', 'POST /api/backup/run': 'office@none', 'POST /api/backup/recovery-code': 'office@none', 'POST /api/phone-address': 'office@none',
  // Firmalar
  'GET /api/companies': 'view@filter', 'GET /api/overview': 'view@filter', 'GET /api/search': 'view@filter',
  'POST /api/companies': 'companies@all', 'POST /api/companies/import/preview': 'companies@all', 'POST /api/companies/import/apply': 'companies@all', 'POST /api/companies/import/undo': 'companies@all',
  'POST /api/companies/:id/update': 'companies',
  // Müşteri erişimi
  'GET /api/phone-address': 'clients@none',
  'GET /api/companies/:id/customer-logins': 'clients', 'POST /api/companies/:id/customer-logins': 'clients', 'GET /api/companies/:id/invites': 'clients', 'POST /api/companies/:id/invites': 'clients',
  'POST /api/customer-logins/:id/reset': 'clients@login', 'POST /api/customer-logins/:id/disable': 'clients@login', 'POST /api/customer-logins/:id/finance': 'clients@login',
  'POST /api/invites/:id/revoke': 'clients@invite', 'POST /api/devices/:id/revoke': 'clients@device',
  // Görme
  'GET /api/fx': 'view@none', 'GET /api/companies/:id/accounts': 'view', 'GET /api/companies/:id/accounts/:id2/statement': 'view',
  'GET /api/companies/:id/documents': 'view', 'GET /api/companies/:id/documents/:id2/file': 'view', 'GET /api/companies/:id/documents/:id2/previous': 'view',
  'GET /api/companies/:id/invoices': 'view', 'GET /api/companies/:id/invoices/:id2/document': 'view', 'GET /api/companies/:id/supplier-suggestion': 'view',
  'GET /api/companies/:id/sales': 'view', 'GET /api/companies/:id/balances': 'view', 'GET /api/companies/:id/summary': 'view', 'GET /api/companies/:id/status': 'view',
  'GET /api/companies/:id/entries': 'view', 'GET /api/companies/:id/integrity': 'view', 'GET /api/companies/:id/archive': 'view', 'GET /api/companies/:id/archive/package': 'view',
  'GET /api/companies/:id/reports/sales-book.csv': 'view', 'GET /api/companies/:id/reports/profit-loss': 'view', 'GET /api/companies/:id/reports/profit-loss.csv': 'view', 'GET /api/companies/:id/reports/balance-sheet': 'view',
  'GET /api/companies/:id/reports/trial-balance': 'view', 'GET /api/companies/:id/reports/trial-balance.csv': 'view', 'GET /api/companies/:id/reports/vat-book': 'view', 'GET /api/companies/:id/reports/vat-book.csv': 'view', 'GET /api/companies/:id/reports/atk-summary': 'view',
  'GET /api/companies/:id/requests': 'view', 'GET /api/companies/:id/asks': 'view', 'GET /api/companies/:id/bank': 'view', 'GET /api/companies/:id/assets': 'view',
  // Veri girişi
  'POST /api/companies/:id/documents': 'entry', 'POST /api/companies/:id/documents/:id2/extract': 'entry', 'POST /api/companies/:id/documents/:id2/reject': 'entry',
  'POST /api/companies/:id/invoices/check': 'entry', 'POST /api/companies/:id/invoices': 'entry', 'POST /api/companies/:id/sales': 'entry',
  'POST /api/companies/:id/sales/file/preview': 'entry', 'POST /api/companies/:id/sales/file/import': 'entry', 'POST /api/companies/:id/payments': 'entry',
  'POST /api/companies/:id/bank/preview': 'entry', 'POST /api/companies/:id/bank/import': 'entry', 'POST /api/companies/:id/bank/lines/:id2/match': 'entry',
  'POST /api/companies/:id/requests': 'entry', 'POST /api/requests/bulk': 'entry@filter', 'POST /api/companies/:id/requests/:id2/close': 'entry', 'POST /api/companies/:id/asks/:id2/answer': 'entry',
  // Muhasebe kararı ve geri alma
  'POST /api/companies/:id/accounts': 'accounting', 'POST /api/companies/:id/accounts/:id2/classify': 'accounting', 'POST /api/companies/:id/opening/preview': 'accounting', 'POST /api/companies/:id/opening/apply': 'accounting',
  'POST /api/companies/:id/invoices/:id2/vat-rule': 'accounting', 'POST /api/companies/:id/entries': 'accounting', 'POST /api/companies/:id/entries/:id2/void': 'accounting',
  'POST /api/companies/:id/no-sales': 'accounting', 'POST /api/companies/:id/periods': 'accounting', 'POST /api/companies/:id/vat-carry': 'accounting',
  'POST /api/companies/:id/sales/batches/:id2/undo': 'accounting', 'POST /api/companies/:id/bank/batches/:id2/undo': 'accounting', 'POST /api/companies/:id/bank/lines/:id2/unmatch': 'accounting',
  'POST /api/companies/:id/assets': 'accounting', 'POST /api/companies/:id/assets/:id2/cancel': 'accounting', 'POST /api/companies/:id/assets/:id2/dispose': 'accounting', 'POST /api/companies/:id/depreciation': 'accounting',
  'GET /api/transfer-template': 'accounting@none', 'GET /api/companies/:id/transfer': 'accounting', 'POST /api/companies/:id/transfer/setup': 'accounting', 'POST /api/companies/:id/transfer/preview': 'accounting', 'POST /api/companies/:id/transfer/import': 'accounting',
  'POST /api/companies/:id/transfer/batches/:id2/undo': 'accounting', 'GET /api/companies/:id/transfer/batches/:id2/file': 'accounting', 'POST /api/companies/:id/transfer/complete': 'accounting', 'POST /api/companies/:id/transfer/reopen': 'accounting',
  // Bordro
  'GET /api/companies/:id/employees': 'payroll', 'POST /api/companies/:id/employees': 'payroll', 'POST /api/companies/:id/employees/:id2': 'payroll',
  'GET /api/companies/:id/payroll': 'payroll', 'POST /api/companies/:id/payroll/preview': 'payroll', 'POST /api/companies/:id/payroll': 'payroll', 'POST /api/companies/:id/payroll/:id2/pay': 'payroll',
  // Vergi dairesi
  'GET /api/companies/:id/filings': 'filing', 'POST /api/companies/:id/filings': 'filing', 'GET /api/companies/:id/filings/:id2/file': 'filing', 'POST /api/companies/:id/filings/:id2/receipt': 'filing', 'POST /api/atk-templates': 'filing@all',
};

/** Ucun yetkisi ve kapsamı; tanımsızsa ya da kapsamı belirsizse null (kapalı). */
export function routeRule(method: string, path: string): { perm: Perm; scope: Scope } | null {
  const key = `${method} ${path}`; if (!Object.hasOwn(ROUTES, key)) return null;
  const [perm, scope] = (ROUTES[key] as string).split('@') as [Perm, Scope | undefined];
  if (scope) return { perm, scope };
  return /^\/api\/companies\/:id(\/|$)/.test(path) ? { perm, scope: 'path' } : null;
}
