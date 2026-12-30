import { test } from 'node:test';
import assert from 'node:assert/strict';
import ExcelJS from 'exceljs';
import { setup, mkCompany, jpeg, mkSession } from './helpers.ts';
import { readTable } from '../src/import/table.ts';
import { autoMap, COMPANY_FIELDS, TB_FIELDS } from '../src/import/mapping.ts';
import { previewCompanyImport, applyCompanyImport, undoCompanyBatch, listCompanies } from '../src/services/companies.ts';
import { previewOpening, applyOpening } from '../src/services/opening.ts';
import { approveInvoice, checkInvoice } from '../src/services/invoices.ts';
import type { InvoiceInput } from '../src/services/invoices.ts';
import { uploadDocument, listDocuments, readDocumentFile, rejectDocument, currentStatus } from '../src/services/documents.ts';
import { trialBalance, reconcileLedger, accountByCode } from '../src/services/ledger.ts';
import { vatPurchaseBook, vatBookCsv } from '../src/services/reports.ts';
import { verifyAuditChain } from '../src/services/audit.ts';
import { createInvite, redeemInvite, authenticate, login, revokeInvite, revokeDevice, MAX_FAILS } from '../src/services/auth.ts';
import { createRequest, listRequests } from '../src/services/requests.ts';
import { AppError } from '../src/db/db.ts';

async function xlsx(rows: Array<Array<string | number>>): Promise<Buffer> {
  const wb = new ExcelJS.Workbook();
  const ws = wb.addWorksheet('S1');
  rows.forEach((r) => ws.addRow(r));
  return Buffer.from(await wb.xlsx.writeBuffer());
}
const csv = (s: string): Buffer => Buffer.from(s, 'utf-8');

test('firma içe aktarma: CSV (; ayraç, BOM, ë/Kiril), önizleme, uygula, geri al', async () => {
  const c = setup();
  const text = '﻿Emri;NUI;TVSH;Adresa;Email\nPëllumbi Sh.p.k.;810123456;po;Prishtinë;a@b.com\nКафана Београд;810123457;jo;;\nPëllumbi shpk;810123456;po;;\n';
  const buf = csv(text);
  const t = await readTable(buf, 'musteriler.csv');
  assert.equal(t.headers[0], 'Emri');
  const m = autoMap(t.headers, COMPANY_FIELDS);
  assert.deepEqual(m.missingRequired, []);
  const p = previewCompanyImport(c.db, t, m.mapping);
  assert.equal(p.summary.new, 2);
  assert.equal(p.summary.duplicateFile, 1);
  assert.equal(p.rows[1]?.data.name, 'Кафана Београд');
  assert.equal(p.rows[1]?.data.vat, false);
  // yanlış onay sayısı → reddedilir, hiçbir şey yazılmaz
  assert.throws(() => applyCompanyImport(c.db, c.userId, t, m.mapping, 'm.csv', buf, 99), /Önizleme değişti/);
  assert.equal(listCompanies(c.db).length, 0);
  const r = applyCompanyImport(c.db, c.userId, t, m.mapping, 'm.csv', buf, 2);
  assert.equal(r.created, 2);
  assert.equal(listCompanies(c.db).length, 2);
  // ikinci kez: hepsi veritabanında mükerrer
  const p2 = previewCompanyImport(c.db, t, m.mapping);
  assert.equal(p2.summary.duplicateDb, 3); // 1. ve 3. satır aynı firmaya, 2. satır ikinci firmaya denk
  // geri al
  assert.equal(undoCompanyBatch(c.db, c.userId, r.batchId).removed, 2);
  assert.equal(listCompanies(c.db).length, 0);
  assert.throws(() => undoCompanyBatch(c.db, c.userId, r.batchId), /zaten geri alınmış/);
});

test('firma içe aktarma: hatalı satır varsa hiçbiri yazılmaz', async () => {
  const c = setup();
  const buf = csv('Ünvan,VKN,E-posta\nA Ltd,ABC12345,x@y.com\nB Ltd,!!,bozuk\n');
  const t = await readTable(buf, 'x.csv');
  const m = autoMap(t.headers, COMPANY_FIELDS);
  const p = previewCompanyImport(c.db, t, m.mapping);
  assert.equal(p.summary.errors, 1);
  assert.throws(() => applyCompanyImport(c.db, c.userId, t, m.mapping, 'x.csv', buf, 1), /hatalı satır/);
  assert.equal(listCompanies(c.db).length, 0);
});

test('firma içe aktarma: XLSX, sayısal vergi no uyarısı, formül/hata hücresi', async () => {
  const c = setup();
  const buf = await xlsx([['Firma', 'Vergi No', 'KDV'], ['Restoran X', 810123456, 'evet'], ['Restoran Y', '000123456', 'hayır']]);
  const t = await readTable(buf, 'f.xlsx');
  const m = autoMap(t.headers, COMPANY_FIELDS);
  const p = previewCompanyImport(c.db, t, m.mapping);
  assert.equal(p.summary.new, 2);
  assert.ok(p.rows[0]?.warnings.some((w) => /sıfır/.test(w)));
  assert.equal(p.rows[1]?.data.taxId, '000123456'); // metin hücresinde baştaki sıfır korunur
  await assert.rejects(() => readTable(Buffer.from('PK\u0003\u0004bozuk'), 'x.xlsx'), /xlsx|zip|Bozuk/i);
  await assert.rejects(() => readTable(csv('a,b\n1,2\n'), 'x.xls'), /xls/);
  await assert.rejects(() => readTable(Buffer.alloc(0), 'x.csv'), /boş/);
  await assert.rejects(() => readTable(Buffer.alloc(6 * 1024 * 1024, 65), 'x.csv'), /5 MB/);
  await assert.rejects(() => readTable(csv('sadece,baslik\n'), 'x.csv'), /en az bir veri/);
});

test('başlık eşleme: belirsiz ve eksik zorunlu alan', () => {
  const r = autoMap(['Unvan', 'Firma', 'VKN'], COMPANY_FIELDS);
  assert.ok(r.ambiguous.includes('name'));
  assert.ok(r.missingRequired.includes('name'));
  const r2 = autoMap(['Foo', 'Bar'], COMPANY_FIELDS);
  assert.deepEqual(r2.missingRequired, ['name']);
});

test('açılış mizanı: dengeli uygulanır; dengesiz/yanlış kontrol toplamı/ikinci kez reddedilir', async () => {
  const c = setup();
  const co = mkCompany(c, 'Restoran A');
  const good = csv('Hesap kodu;Hesap adı;Borç;Alacak\n1010;Banka;10.000,00;\n5020;Gider;500,50;\n2010;Satıcılar;;3.500,50\n3010;Sermaye;;7.000,00\n');
  const t = await readTable(good, 'mizan.csv');
  const m = autoMap(t.headers, TB_FIELDS).mapping;
  const opt = { format: 'eu' as const, cutoffDate: '2026-01-01', controlTotalCents: 1050050 };
  const p = previewOpening(c.db, co, t, m, opt);
  assert.equal(p.totalDebit, 1050050);
  assert.equal(p.canApply, true);
  assert.deepEqual(p.newAccounts, []);
  const bad = previewOpening(c.db, co, t, m, { ...opt, controlTotalCents: 1 });
  assert.equal(bad.canApply, false);
  assert.throws(() => applyOpening(c.db, c.userId, co, t, m, { ...opt, controlTotalCents: 1 }, 'm.csv', good), /uygulanamaz/);
  assert.equal(trialBalance(c.db, co).rows.length, 0); // hiçbir şey yazılmadı
  const r = applyOpening(c.db, c.userId, co, t, m, opt, 'mizan.csv', good);
  assert.equal(r.entryNo, 1);
  const tb = trialBalance(c.db, co);
  assert.equal(tb.balanced, true);
  assert.equal(tb.totalDebit, 1050050);
  assert.throws(() => applyOpening(c.db, c.userId, co, t, m, opt, 'mizan.csv', good), /uygulanamaz/);
  assert.equal(reconcileLedger(c.db, co).ok, true);
});

test('açılış mizanı: dengesiz, belirsiz sayı, tekrar kod, net mod', async () => {
  const c = setup();
  const co = mkCompany(c, 'A');
  const unb = await readTable(csv('kod,ad,borc,alacak\n1010,Banka,100.00,\n2010,Sat,,90.00\n'), 'a.csv');
  const um = autoMap(unb.headers, TB_FIELDS).mapping;
  const pu = previewOpening(c.db, co, unb, um, { format: 'us', cutoffDate: '2026-01-01' });
  assert.equal(pu.canApply, false);
  assert.equal(pu.difference, 1000);
  const amb = await readTable(csv('kod,ad,borc,alacak\n1010,Banka,"1,234",\n2010,Sat,,1234\n'), 'a.csv');
  const pa = previewOpening(c.db, co, amb, autoMap(amb.headers, TB_FIELDS).mapping, { format: 'auto', cutoffDate: '2026-01-01' });
  assert.ok(pa.errorCount >= 1 && !pa.canApply);
  const dup = await readTable(csv('kod,ad,borc,alacak\n1010,Banka,10,\n1010,Banka2,,10\n'), 'a.csv');
  assert.ok(previewOpening(c.db, co, dup, autoMap(dup.headers, TB_FIELDS).mapping, { format: 'us', cutoffDate: '2026-01-01' }).errorCount >= 1);
  const net = await readTable(csv('kod;ad;bakiye\n1010;Banka;100,00\n2010;Sat;-100,00\n9999;Yeni hesap;0\n'), 'n.csv');
  const nm = autoMap(net.headers, TB_FIELDS).mapping;
  const pn = previewOpening(c.db, co, net, nm, { format: 'eu', cutoffDate: '2026-01-01' });
  assert.equal(pn.canApply, true);
  assert.throws(() => previewOpening(c.db, co, net, nm, { format: 'eu', cutoffDate: '2026-02-30' }), /tarih/);
});

function inv(over: Partial<InvoiceInput> = {}): InvoiceInput {
  return { supplierName: 'Unë Gıda Ltd', supplierTaxId: '810999888', invoiceNo: 'F-0012', date: '2026-12-01', lines: [{ description: 'un', netCents: 10000, vatPercent: 18 }], statedVatCents: 1800, statedTotalCents: 11800, ...over };
}

test('fatura onayı: fiş+fatura atomik; mükerrer engeli (yazım farkları dahil)', () => {
  const c = setup();
  const co = mkCompany(c, 'A');
  const r = approveInvoice(c.db, c.userId, co, inv());
  assert.equal(r.entryNo, 1);
  const tb = trialBalance(c.db, co);
  assert.equal(tb.balanced, true);
  assert.equal(tb.rows.find((x) => x.code === '2010')?.credit, 11800);
  assert.equal(tb.rows.find((x) => x.code === '1820')?.debit, 1800); // varsayılan: şüpheli havuz
  assert.equal(tb.rows.find((x) => x.code === '1810')?.debit ?? 0, 0);
  for (const dupNo of ['F-0012', 'f0012', ' F 0012 ', 'F/0012']) {
    assert.throws(() => approveInvoice(c.db, c.userId, co, inv({ invoiceNo: dupNo, supplierName: 'UNË GIDA LTD' })), (e: unknown) => e instanceof AppError && /Mükerrer/.test(e.message));
  }
  // başarısız denemeler fiş numarası tüketmedi
  assert.equal(approveInvoice(c.db, c.userId, co, inv({ invoiceNo: 'F-0013', date: '2026-12-02' })).entryNo, 2);
  // aynı numara başka satıcıda serbest
  assert.equal(approveInvoice(c.db, c.userId, co, inv({ supplierTaxId: '810111222', supplierName: 'Başka', invoiceNo: 'F-0012' })).entryNo, 3);
  // aynı fatura başka firmada serbest (tenant)
  const co2 = mkCompany(c, 'B');
  assert.equal(approveInvoice(c.db, c.userId, co2, inv()).entryNo, 1);
  assert.equal(reconcileLedger(c.db, co).ok, true);
});

test('fatura onayı: matematik hataları ve kurallar', () => {
  const c = setup();
  const co = mkCompany(c, 'A');
  assert.throws(() => approveInvoice(c.db, c.userId, co, inv({ statedTotalCents: 11900 })), /toplam/i);
  assert.throws(() => approveInvoice(c.db, c.userId, co, inv({ statedVatCents: 1000, statedTotalCents: 11000 })), /KDV/);
  assert.throws(() => approveInvoice(c.db, c.userId, co, inv({ date: '2090-01-01' })), /gelecekte/);
  assert.throws(() => approveInvoice(c.db, c.userId, co, inv({ date: '2026-02-30' })), /geçersiz/);
  assert.throws(() => approveInvoice(c.db, c.userId, co, inv({ lines: [{ description: 'x', netCents: 10000, vatPercent: 7 }] })), /oranı/);
  assert.throws(() => approveInvoice(c.db, c.userId, co, inv({ statedTotalCents: 0, statedVatCents: 0, lines: [] })), /pozitif|kalem/);
  assert.throws(() => approveInvoice(c.db, c.userId, co, inv({ expenseAccountCode: '1010' })), /Gider hesabı/);
  assert.throws(() => approveInvoice(c.db, c.userId, co, inv({ lines: [{ description: 'x', netCents: 100.5, vatPercent: 18 }] })));
  assert.equal(trialBalance(c.db, co).rows.length, 0);
  // yuvarlama farkı: uyarı ama izinli (faturadaki KDV esas)
  const r = approveInvoice(c.db, c.userId, co, inv({ invoiceNo: 'R1', lines: [{ description: 'a', netCents: 555, vatPercent: 8 }], statedVatCents: 45, statedTotalCents: 600 }));
  assert.ok(r.invoiceId > 0);
  assert.equal(trialBalance(c.db, co).balanced, true);
});

test('numarasız fatura: olası mükerrer bilinçli onay ister', () => {
  const c = setup();
  const co = mkCompany(c, 'A');
  approveInvoice(c.db, c.userId, co, inv({ invoiceNo: '' }));
  const chk = checkInvoice(c.db, co, inv({ invoiceNo: '' }));
  assert.equal(chk.duplicate?.hard, false);
  assert.throws(() => approveInvoice(c.db, c.userId, co, inv({ invoiceNo: '' })), /bilinçli onay/);
  assert.ok(approveInvoice(c.db, c.userId, co, inv({ invoiceNo: '', acknowledgePossibleDuplicate: true })).invoiceId > 0);
});

test('açılış mizanı: başka fiş varsa reddedilir (kronolojik numara)', async () => {
  const c = setup();
  const co = mkCompany(c, 'A');
  approveInvoice(c.db, c.userId, co, inv());
  const t = await readTable(csv('kod;ad;borc;alacak\n1010;B;10,00;\n3010;S;;10,00\n'), 'a.csv');
  const p = previewOpening(c.db, co, t, autoMap(t.headers, TB_FIELDS).mapping, { format: 'eu', cutoffDate: '2026-01-01' });
  assert.equal(p.canApply, false);
  assert.ok(p.warnings.some((w) => /ilk fişten önce/.test(w)));
});

test('belge: yükleme, L1 mükerrer, tür doğrulama, bütünlük, tenant', () => {
  const c = setup();
  const a = mkCompany(c, 'A');
  const b = mkCompany(c, 'B');
  const r1 = uploadDocument(c.db, c.dir, a, mkSession(c, a), jpeg(1), null);
  assert.equal(r1.duplicate, false);
  assert.equal(currentStatus(c.db, r1.documentId), 'INCELEMEDE');
  const r2 = uploadDocument(c.db, c.dir, a, mkSession(c, a), jpeg(1), null);
  assert.deepEqual(r2, { documentId: r1.documentId, duplicate: true });
  assert.equal(listDocuments(c.db, a).length, 1);
  // aynı dosya başka firmada ayrı belge
  assert.equal(uploadDocument(c.db, c.dir, b, mkSession(c, b), jpeg(1), null).duplicate, false);
  assert.throws(() => uploadDocument(c.db, c.dir, a, mkSession(c, a), Buffer.from('MZ-exe'), null), /JPEG/);
  assert.throws(() => uploadDocument(c.db, c.dir, a, mkSession(c, a), Buffer.alloc(0), null), /boş/);
  assert.throws(() => uploadDocument(c.db, c.dir, a, mkSession(c, a), Buffer.concat([Buffer.from([0xff, 0xd8, 0xff]), Buffer.alloc(11 * 1024 * 1024)]), null), /10 MB/);
  // başka firmanın belgesini okuma/onaylama yok
  assert.throws(() => readDocumentFile(c.db, c.dir, b, r1.documentId), /bulunamadı/);
  assert.throws(() => approveInvoice(c.db, c.userId, b, inv({ documentId: r1.documentId })), /Belge bulunamadı/);
  assert.equal(readDocumentFile(c.db, c.dir, a, r1.documentId).data.equals(jpeg(1)), true);
  // listeler firmaya özel
  assert.equal(listDocuments(c.db, b).length, 1);
});

test('belge: onay → ONAYLANDI; ikinci onay ve reddetme engellenir; red akışı', () => {
  const c = setup();
  const a = mkCompany(c, 'A');
  const d1 = uploadDocument(c.db, c.dir, a, mkSession(c, a), jpeg(11), null).documentId;
  approveInvoice(c.db, c.userId, a, inv({ documentId: d1 }));
  assert.equal(currentStatus(c.db, d1), 'ONAYLANDI');
  assert.throws(() => approveInvoice(c.db, c.userId, a, inv({ documentId: d1, invoiceNo: 'ZZ' })), /uygun değil/);
  assert.throws(() => rejectDocument(c.db, c.userId, a, d1, 'neden', false), /reddedilemez/);
  const d2 = uploadDocument(c.db, c.dir, a, mkSession(c, a), jpeg(12), null).documentId;
  assert.throws(() => rejectDocument(c.db, c.userId, a, d2, 'x', true), /Gerekçe/);
  rejectDocument(c.db, c.userId, a, d2, 'Okunmuyor, tekrar çekin', true);
  assert.equal(currentStatus(c.db, d2), 'YENIDEN_ISTENDI');
  assert.equal(verifyAuditChain(c.db, a).ok, true);
});

test('belge bütünlüğü: dosya değiştirilirse okuma reddedilir', async () => {
  const { writeFileSync } = await import('node:fs');
  const { join } = await import('node:path');
  const c = setup();
  const a = mkCompany(c, 'A');
  const id = uploadDocument(c.db, c.dir, a, mkSession(c, a), jpeg(21), null).documentId;
  const path = (c.db.prepare('SELECT storage_path p FROM documents WHERE id = ?').get(id) as { p: string }).p;
  writeFileSync(join(c.dir, 'docs', path), jpeg(22));
  assert.throws(() => readDocumentFile(c.db, c.dir, a, id), /bütünlük/);
});

test('davet kodu: tek kullanım, süre, iptal, kaba kuvvet kilidi, tenant', () => {
  const c = setup();
  const a = mkCompany(c, 'A');
  const i1 = createInvite(c.db, c.secret, c.userId, a, 'Mutfak telefonu');
  assert.match(i1.code, /^[0-9A-Z]{5}-[0-9A-Z]{5}$/);
  const red = redeemInvite(c.db, c.secret, i1.code.toLowerCase().replace('-', ' '), 'Telefon', '1.1.1.1');
  assert.equal(red.companyId, a);
  const act = authenticate(c.db, red.token);
  assert.equal(act.kind, 'device');
  assert.throws(() => redeemInvite(c.db, c.secret, i1.code, 'Telefon2', '1.1.1.1'), /geçersiz/);
  // iptal edilen davet
  const i2 = createInvite(c.db, c.secret, c.userId, a, 'x');
  const id2 = (c.db.prepare('SELECT id FROM invites ORDER BY id DESC LIMIT 1').get() as { id: number }).id;
  revokeInvite(c.db, c.userId, id2);
  assert.throws(() => redeemInvite(c.db, c.secret, i2.code, 'T', '2.2.2.2'), /geçersiz/);
  // süresi dolmuş
  const i3 = createInvite(c.db, c.secret, c.userId, a, 'y');
  c.db.prepare("UPDATE invites SET expires_at = '2000-01-01T00:00:00.000Z' WHERE id = (SELECT MAX(id) FROM invites)").run();
  assert.throws(() => redeemInvite(c.db, c.secret, i3.code, 'T', '3.3.3.3'), /geçersiz/);
  // kaba kuvvet: IP başına kilit; kilitliyken doğru kod bile reddedilir
  const i4 = createInvite(c.db, c.secret, c.userId, a, 'z');
  for (let k = 0; k < MAX_FAILS; k++) assert.throws(() => redeemInvite(c.db, c.secret, 'AAAAA-AAAAA', 'T', '9.9.9.9'), /geçersiz/);
  assert.throws(() => redeemInvite(c.db, c.secret, i4.code, 'T', '9.9.9.9'), (e: unknown) => e instanceof AppError && e.status === 429);
  assert.equal(redeemInvite(c.db, c.secret, i4.code, 'T', '4.4.4.4').companyId, a); // başka IP serbest
  // cihaz iptali oturumu öldürür
  const sid = (c.db.prepare("SELECT id FROM sessions WHERE kind = 'device' ORDER BY id LIMIT 1").get() as { id: number }).id;
  revokeDevice(c.db, c.userId, sid);
  assert.throws(() => authenticate(c.db, red.token), /geçersiz/);
  // kod veritabanında düz saklanmaz
  assert.equal((c.db.prepare('SELECT COUNT(*) n FROM invites WHERE code_hash LIKE ?').get(`%${i1.code.replace('-', '')}%`) as { n: number }).n, 0);
  assert.equal(verifyAuditChain(c.db, a).ok, true);
});

test('giriş: yanlış parola, kilit, süre', () => {
  const c = setup();
  assert.throws(() => login(c.db, 'a@test.example', 'yanlis-parola', '5.5.5.5'), /hatalı/);
  assert.throws(() => login(c.db, 'yok@test.example', 'x', '5.5.5.5'), /hatalı/);
  const ok = login(c.db, 'a@test.example', 'parola-123456', '6.6.6.6');
  assert.equal(authenticate(c.db, ok.token).kind, 'user');
  for (let k = 0; k < MAX_FAILS; k++) assert.throws(() => login(c.db, 'a@test.example', 'yanlis', '7.7.7.7'));
  assert.throws(() => login(c.db, 'a@test.example', 'parola-123456', '7.7.7.7'), (e: unknown) => e instanceof AppError && e.status === 429);
  assert.ok(login(c.db, 'a@test.example', 'parola-123456', '8.8.8.8').token); // kilit adres başına (V7 §2B); hesap geneli sınır v7.test.ts'te
  assert.throws(() => authenticate(c.db, 'kısa'), /Oturum/);
  assert.throws(() => authenticate(c.db, undefined), /Oturum/);
});

test('talep: açılır, belge yüklenince yanıtlandı olur; başka firmanın talebine yüklenemez', () => {
  const c = setup();
  const a = mkCompany(c, 'A');
  const b = mkCompany(c, 'B');
  const rid = createRequest(c.db, c.userId, a, 'Kasım ekstresi', 'PDF', '2026-12-20');
  assert.equal(listRequests(c.db, a)[0]?.status, 'open');
  assert.throws(() => uploadDocument(c.db, c.dir, b, mkSession(c, b), jpeg(31), rid), /Talep bulunamadı/);
  uploadDocument(c.db, c.dir, a, mkSession(c, a), jpeg(32), rid);
  assert.equal(listRequests(c.db, a)[0]?.status, 'answered');
  assert.equal(listRequests(c.db, b).length, 0);
  assert.throws(() => createRequest(c.db, c.userId, a, 'x', '', null), /Başlık/);
  assert.throws(() => createRequest(c.db, c.userId, a, 'Geçerli', '', '2026-13-01'), /tarih/);
});

test('rapor: KDV alış defteri ve CSV enjeksiyon koruması', () => {
  const c = setup();
  const a = mkCompany(c, 'A');
  approveInvoice(c.db, c.userId, a, inv());
  approveInvoice(c.db, c.userId, a, inv({ invoiceNo: 'F2', supplierName: '=HYPERLINK("http://x")', supplierTaxId: '810000001', lines: [{ description: 'a', netCents: 10000, vatPercent: 8 }, { description: 'b', netCents: 5000, vatPercent: 0 }], statedVatCents: 800, statedTotalCents: 15800 }));
  const b = vatPurchaseBook(c.db, a, '2026-12');
  assert.equal(b.rows.length, 2);
  assert.equal(b.totals.base18, 10000);
  assert.equal(b.totals.base8, 10000);
  assert.equal(b.totals.base0, 5000);
  assert.equal(b.totals.statedVat, 2600);
  const csvOut = vatBookCsv(c.db, a, '2026-12');
  assert.ok(csvOut.includes("\"'=HYPERLINK"));
  assert.equal(vatPurchaseBook(c.db, a, '2026-11').rows.length, 0);
});

test('KDV indirilebilirliği: varsayılan şüpheli; açık seçimle 1810; geçersiz değer şüpheli', () => {
  const c = setup();
  const co = mkCompany(c, 'A');
  approveInvoice(c.db, c.userId, co, inv({ invoiceNo: 'A1', vatTreatment: 'deductible' }));
  approveInvoice(c.db, c.userId, co, inv({ invoiceNo: 'A2', date: '2026-12-02', vatTreatment: 'HEPSİ' }));
  approveInvoice(c.db, c.userId, co, inv({ invoiceNo: 'A3', date: '2026-12-03' }));
  const tb = trialBalance(c.db, co);
  assert.equal(tb.balanced, true);
  assert.equal(tb.rows.find((x) => x.code === '1810')?.debit, 1800);
  assert.equal(tb.rows.find((x) => x.code === '1820')?.debit, 3600);
  const book = vatPurchaseBook(c.db, co, '2026-12');
  assert.equal(book.totals.deductibleVat, 1800);
  assert.equal(book.totals.suspectVat, 3600);
  assert.ok(vatBookCsv(c.db, co, '2026-12').includes('şüpheli'));
});

test('KDV: 1820 hesabı eski planda yoksa onayda açılır', () => {
  const c = setup();
  const co = mkCompany(c, 'A');
  c.db.prepare('DELETE FROM accounts WHERE company_id = ? AND code = ?').run(co, '1820'); // eski plan simülasyonu
  assert.equal(accountByCode(c.db, co, '1820'), undefined);
  approveInvoice(c.db, c.userId, co, inv({ invoiceNo: 'E1' }));
  assert.equal(accountByCode(c.db, co, '1820')?.type, 'asset');
  assert.equal(trialBalance(c.db, co).balanced, true);
});

test('içerik mükerrer: numara farklı, satıcı+tarih+toplam aynı → onay şart; onayla geçer', () => {
  const c = setup();
  const co = mkCompany(c, 'A');
  approveInvoice(c.db, c.userId, co, inv({ invoiceNo: 'F-0012' }));
  const wrong = inv({ invoiceNo: 'F-0O12x' }); // OCR numarayı yanlış okudu
  const chk = checkInvoice(c.db, co, wrong);
  assert.ok(chk.issues.some((x) => x.code === 'SIMILAR_INVOICE' && x.level === 'error'));
  assert.throws(() => approveInvoice(c.db, c.userId, co, wrong), (e: unknown) => e instanceof AppError && /Benzer/.test(e.message));
  const ok = approveInvoice(c.db, c.userId, co, { ...wrong, acknowledgePossibleDuplicate: true });
  assert.ok(ok.invoiceId > 0);
  // farklı tutar → uyarı yok
  assert.equal(checkInvoice(c.db, co, inv({ invoiceNo: 'Z9', statedTotalCents: 11800, date: '2026-12-05' })).issues.some((x) => x.code === 'SIMILAR_INVOICE'), false);
});
