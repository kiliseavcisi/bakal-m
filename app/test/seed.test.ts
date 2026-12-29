import { test } from 'node:test';
import assert from 'node:assert/strict';
import { setup } from './helpers.ts';
import { seedDemo } from '../src/seed.ts';
import { listCompanies } from '../src/services/companies.ts';
import { trialBalance, reconcileLedger } from '../src/services/ledger.ts';
import { verifyAuditChain } from '../src/services/audit.ts';
import { listDocuments } from '../src/services/documents.ts';
import { listRequests } from '../src/services/requests.ts';
import { searchInvoices } from '../src/services/archive.ts';

const SAMPLES = new URL('../samples', import.meta.url).pathname;

test('tohum veri: 3 firma, açılış mizanı, 2 onaylı fatura (biri demirbaş), banka ekstresi, 2 bekleyen belge, 1 talep; defter dengeli; açık cihaz oturumu yok', async () => {
  const c = setup();
  const r = await seedDemo(c.db, c.dir, c.secret, c.userId, SAMPLES);
  assert.deepEqual(r.warnings, []);
  assert.equal(r.companies, 3);
  assert.ok(r.opening && r.approvedInvoice && r.pendingDocument && r.request);
  const co = listCompanies(c.db).find((x) => String(x.name).includes('Pëllumbi')) as { id: number };
  const tb = trialBalance(c.db, co.id);
  assert.equal(tb.balanced, true);
  assert.equal(searchInvoices(c.db, co.id, {}).total, 2);
  assert.ok(searchInvoices(c.db, co.id, {}).rows.every((x) => x.vatTreatment === 'deductible'));
  assert.equal((c.db.prepare('SELECT COUNT(*) AS n FROM assets').get() as { n: number }).n, 1);
  assert.equal((c.db.prepare('SELECT COUNT(*) AS n FROM bank_lines').get() as { n: number }).n, 8);
  const docs = listDocuments(c.db, co.id);
  assert.equal(docs.length, 3);
  assert.deepEqual(docs.map((d) => d.status).sort(), ['INCELEMEDE', 'INCELEMEDE', 'ONAYLANDI']);
  assert.equal(listRequests(c.db, co.id).length, 1);
  assert.equal(reconcileLedger(c.db, co.id).ok, true);
  assert.equal(verifyAuditChain(c.db, co.id).ok, true);
  const active = (c.db.prepare("SELECT COUNT(*) AS n FROM sessions WHERE kind = 'device' AND revoked_at IS NULL").get() as { n: number }).n;
  assert.equal(active, 0, 'tohum cihaz oturumu iptal edilmiş olmalı');
});

test('tohum veri: ikinci çağrı hiçbir şey eklemez (idempotent); örnek dizini yoksa hata fırlatır (başlatma yakalar)', async () => {
  const c = setup();
  await seedDemo(c.db, c.dir, c.secret, c.userId, SAMPLES);
  const n = listCompanies(c.db).length;
  const again = await seedDemo(c.db, c.dir, c.secret, c.userId, SAMPLES);
  assert.equal(listCompanies(c.db).length, n);
  assert.match(again.warnings[0] ?? '', /atlandı/);
  const c2 = setup();
  await assert.rejects(() => seedDemo(c2.db, c2.dir, c2.secret, c2.userId, '/yok/dizin')); // çağıran (server.ts) try/catch ile yakalar
});
