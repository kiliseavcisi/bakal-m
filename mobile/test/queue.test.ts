import { test } from 'node:test';
import assert from 'node:assert/strict';
import { UploadQueue, validateImage, classifyError, STORAGE_KEY, MAX_ITEMS, MAX_BYTES } from '../src/core/queue.ts';
import type { FileOps, KeyValueStorage, UploadFn } from '../src/core/queue.ts';
import { ApiError } from '../src/core/api.ts';

function mem(): KeyValueStorage & { data: Map<string, string>; failNext: boolean } {
  const data = new Map<string, string>();
  const s = { data, failNext: false, async getItem(k: string) { return data.get(k) ?? null; }, async setItem(k: string, v: string) { if (s.failNext) { s.failNext = false; throw new Error('disk dolu'); } data.set(k, v); } };
  return s;
}
function fakeFiles() {
  const present = new Set<string>();
  const f: FileOps & { present: Set<string>; failCopy: boolean } = {
    present, failCopy: false,
    async copyIn(src, id, ext) { if (f.failCopy) throw new Error('kopyalanamadı'); const u = `file:///doc/${id}.${ext}`; present.add(u); return u; },
    async remove(u) { present.delete(u); },
  };
  return f;
}
function mk(upload: UploadFn, start = 1_000_000) {
  const storage = mem(); const files = fakeFiles(); let t = start;
  const q = new UploadQueue(storage, files, upload, () => t, () => 0.5);
  return { q, storage, files, tick: (ms: number) => { t += ms; }, now: () => t };
}
const ok: UploadFn = async () => ({ documentId: 1, duplicate: false });

test('doğrulama: biçim ve boyut', () => {
  assert.equal(validateImage('image/jpeg', 1000), null);
  assert.equal(validateImage('IMAGE/PNG', 1000), null);
  assert.match(validateImage('image/heic', 1000) ?? '', /HEIC/);
  assert.match(validateImage('application/pdf', 1000) ?? '', /JPEG veya PNG/);
  assert.match(validateImage(undefined, 1000) ?? '', /JPEG veya PNG/);
  assert.match(validateImage('image/jpeg', MAX_BYTES + 1) ?? '', /10 MB/);
  assert.match(validateImage('image/jpeg', 0) ?? '', /boyutu/);
  assert.match(validateImage('image/jpeg', undefined) ?? '', /boyutu/);
});

test('kuyruk: tür (Z raporu) yeniden başlatmada da korunur', async () => {
  const seen: Array<string | undefined> = [];
  const { q, storage, files } = mk(async (it) => { seen.push(it.kind); return { documentId: 1, duplicate: false }; });
  await q.add('file:///z.jpg', 'image/jpeg', 10, null, 'z'); await q.add('file:///f.jpg', 'image/jpeg', 10, null);
  const q2 = new UploadQueue(storage, files, async (it) => { seen.push(it.kind); return { documentId: 1, duplicate: false }; }, () => 2_000_000, () => 0.5);
  await q2.load(); await q2.drain(); assert.deepEqual(seen, ['z', undefined]);
});

test('hata sınıflandırma', () => {
  assert.equal(classifyError(new ApiError(0, 'NETWORK', 'x')), 'retry');
  assert.equal(classifyError(new ApiError(503, 'X', 'x')), 'retry');
  assert.equal(classifyError(new ApiError(402, 'SUBSCRIPTION_ENDED', 'x')), 'retry');
  assert.equal(classifyError(new ApiError(429, 'X', 'x')), 'retry');
  assert.equal(classifyError(new ApiError(408, 'X', 'x')), 'retry');
  assert.equal(classifyError(new ApiError(401, 'X', 'x')), 'auth');
  assert.equal(classifyError(new ApiError(415, 'X', 'x')), 'fail');
  assert.equal(classifyError(new ApiError(413, 'X', 'x')), 'fail');
  assert.equal(classifyError(new Error('bilinmeyen')), 'retry');
});

test('başarılı yükleme: kuyruğa al → gönder → done, yerel kopya silinir, kayıt diskte', async () => {
  const c = mk(ok);
  const it = await c.q.add('file:///cache/x.jpg', 'image/jpeg', 5000, null);
  assert.ok(c.files.present.has(it.uri));
  assert.equal(await c.q.processOnce(), 'uploaded');
  const [done] = c.q.list();
  assert.equal(done?.state, 'done');
  assert.equal(done?.documentId, 1);
  assert.equal(c.files.present.size, 0);
  assert.equal(JSON.parse(c.storage.data.get(STORAGE_KEY) ?? '[]')[0].state, 'done');
  assert.equal(await c.q.processOnce(), 'idle');
});

test('ağ hatası: pending kalır, geri çekilme; zaman gelince tekrar denenir ve başarır', async () => {
  let calls = 0;
  const c = mk(async () => { calls++; if (calls < 3) throw new ApiError(0, 'NETWORK', 'koptu'); return { documentId: 9, duplicate: true }; });
  await c.q.add('file:///a.jpg', 'image/jpeg', 100, null);
  assert.equal(await c.q.processOnce(), 'retry');
  assert.equal(c.q.list()[0]?.state, 'pending');
  assert.equal(await c.q.processOnce(), 'idle'); // geri çekilme süresi dolmadı
  assert.ok((c.q.nextDelay() ?? 0) > 0);
  c.tick(6_000);
  assert.equal(await c.q.processOnce(), 'retry'); // 2. deneme de başarısız
  assert.equal(c.q.list()[0]?.attempts, 2);
  c.tick(11_000);
  assert.equal(await c.q.processOnce(), 'uploaded');
  assert.equal(c.q.list()[0]?.duplicate, true);
});

test('kalıcı hata (415): failed, otomatik tekrar yok; kullanıcı yeniden dener veya siler', async () => {
  let mode: 'bad' | 'good' = 'bad';
  const c = mk(async () => { if (mode === 'bad') throw new ApiError(415, 'BAD_TYPE', 'Yalnız JPEG, PNG veya PDF kabul edilir'); return { documentId: 2, duplicate: false }; });
  const it = await c.q.add('file:///a.jpg', 'image/jpeg', 100, null);
  assert.equal(await c.q.processOnce(), 'failed');
  assert.equal(c.q.list()[0]?.state, 'failed');
  assert.match(c.q.list()[0]?.error ?? '', /JPEG/);
  assert.equal(await c.q.processOnce(), 'idle');
  mode = 'good';
  await c.q.retry(it.id);
  assert.equal(await c.q.processOnce(), 'uploaded');
  await c.q.remove(it.id);
  assert.equal(c.q.list().length, 0);
});

test('401: kuyruk KORUNUR ve duraklar; giriş sonrası devam eder', async () => {
  let authed = false;
  const c = mk(async () => { if (!authed) throw new ApiError(401, 'UNAUTHENTICATED', 'Oturum geçersiz'); return { documentId: 3, duplicate: false }; });
  await c.q.add('file:///a.jpg', 'image/jpeg', 100, null);
  await c.q.add('file:///b.jpg', 'image/jpeg', 100, 5);
  assert.equal(await c.q.processOnce(), 'auth');
  assert.equal(c.q.isPausedForAuth(), true);
  assert.equal(c.q.list().filter((x) => x.state === 'pending').length, 2);
  assert.equal(c.q.list()[0]?.attempts, 0); // oturum hatası deneme sayılmaz
  assert.equal(await c.q.processOnce(), 'paused');
  authed = true;
  c.q.resumeAfterLogin();
  await c.q.drain();
  assert.deepEqual(c.q.list().map((x) => x.state), ['done', 'done']);
});

test('yeniden başlatma: uploading → pending; bozuk kayıt tolere edilir; yeniden yükleme güvenli', async () => {
  const c = mk(ok);
  await c.q.add('file:///a.jpg', 'image/jpeg', 100, null);
  const raw = JSON.parse(c.storage.data.get(STORAGE_KEY) ?? '[]');
  raw[0].state = 'uploading'; // uygulama yükleme ortasında öldü
  c.storage.data.set(STORAGE_KEY, JSON.stringify(raw));
  const q2 = new UploadQueue(c.storage, c.files, ok, c.now, () => 0.5);
  await q2.load();
  assert.equal(q2.list()[0]?.state, 'pending');
  assert.equal(await q2.processOnce(), 'uploaded');
  c.storage.data.set(STORAGE_KEY, '{bozuk json');
  const q3 = new UploadQueue(c.storage, c.files, ok, c.now, () => 0.5);
  await q3.load();
  assert.deepEqual(q3.list(), []);
  c.storage.data.set(STORAGE_KEY, JSON.stringify([{ foo: 1 }, null, 5]));
  await q3.load();
  assert.deepEqual(q3.list(), []);
});

test('eşzamanlılık: ikinci processOnce meşgul döner, tek gönderim yapılır', async () => {
  let calls = 0; let release: () => void = () => {};
  const gate = new Promise<void>((r) => { release = r; });
  const c = mk(async () => { calls++; await gate; return { documentId: 1, duplicate: false }; });
  await c.q.add('file:///a.jpg', 'image/jpeg', 100, null);
  await c.q.add('file:///b.jpg', 'image/jpeg', 100, null);
  const p1 = c.q.processOnce();
  assert.equal(await c.q.processOnce(), 'busy');
  release();
  assert.equal(await p1, 'uploaded');
  assert.equal(calls, 1);
});

test('ekleme hataları: geçersiz dosya girmez; kopya/disk hatasında yarım kayıt ve yetim dosya kalmaz; kuyruk sınırı', async () => {
  const c = mk(ok);
  await assert.rejects(() => c.q.add('file:///a.heic', 'image/heic', 100, null), /HEIC/);
  assert.equal(c.q.list().length, 0);
  c.files.failCopy = true;
  await assert.rejects(() => c.q.add('file:///a.jpg', 'image/jpeg', 100, null), /kopyalanamadı/);
  assert.equal(c.q.list().length, 0);
  c.files.failCopy = false;
  c.storage.failNext = true;
  await assert.rejects(() => c.q.add('file:///a.jpg', 'image/jpeg', 100, null), /kaydedilemedi/);
  assert.equal(c.q.list().length, 0);
  assert.equal(c.files.present.size, 0, 'yetim dosya bırakılmamalı');
  for (let i = 0; i < MAX_ITEMS; i++) await c.q.add('file:///a.jpg', 'image/jpeg', 100, null);
  await assert.rejects(() => c.q.add('file:///a.jpg', 'image/jpeg', 100, null), /Kuyruk dolu/);
});

test('büro yeni belge alamıyor (402): fotoğraf silinmez, bir saat sonra denenir, açılınca gider', async () => {
  let closed = true, n = 0;
  const { q, files, tick } = mk(async () => { n++; if (closed) throw new ApiError(402, 'SUBSCRIPTION_ENDED', 'x'); return { documentId: 1, duplicate: false }; });
  await q.add('file:///f.jpg', 'image/jpeg', 10, null); await q.drain();
  assert.equal(q.list()[0]?.state, 'pending'); assert.equal(files.present.size, 1); assert.equal(q.nextDelay(), 3600_000);
  tick(3_000_000); await q.drain(); assert.equal(n, 1);
  closed = false; tick(600_000); await q.drain(); assert.equal(q.list()[0]?.state, 'done'); assert.equal(n, 2);
});
