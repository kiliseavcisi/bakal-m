import { test } from 'node:test';
import assert from 'node:assert/strict';
import { checkNews, type NewsDeps } from '../src/core/news.ts';
import { CACHE_KEYS, NEWS_KEY, clearCaches } from '../src/core/finance.ts';
import { SQ } from '../src/core/i18n.ts';

function rig(items: unknown, saved: string | null = null) {
  const m = new Map<string, string>(); if (saved !== null) m.set(NEWS_KEY, saved); const shown: string[] = [];
  const st = { items, fail: false, valid: true, lang: 'tr' as const, notifyFail: '' };
  const store = { getItem: async (k: string) => m.get(k) ?? null, setItem: async (k: string, v: string) => { m.set(k, v); }, removeItem: async (k: string) => { m.delete(k); } };
  const d: NewsDeps = { store, lang: 'tr', valid: () => st.valid, fetchNews: async () => { if (st.fail) throw new Error('ağ'); return { items: st.items }; }, notify: async (id, title, body) => { if (st.notifyFail === id) throw new Error('bildirim'); shown.push(`${id}|${title}|${body}`); } };
  return { d, m, st, shown, store };
}
const A = { key: 'request:1', kind: 'request' }, B = { key: 'answer:4', kind: 'answer' }, C2 = { key: 'answer:5', kind: 'answer' };

test('ilk denetim sessizdir, sonra yalnız yeni haber bildirilir, aynı haber ikinci kez bildirilmez', async () => {
  const r = rig([A]); assert.equal(await checkNews(r.d), 0); r.st.items = [A, B, C2]; assert.equal(await checkNews(r.d), 1); assert.match(r.shown[0] as string, /^answer\|İsteğin yanıtlandı/); assert.equal(await checkNews(r.d), 0);
  r.st.items = [B]; await checkNews(r.d); r.st.items = [A, B]; assert.equal(await checkNews(r.d), 0); // listeden düşüp dönen eski haber
});
test('uygulama açılınca gelen haber görülmüş sayılır', async () => { const r = rig([A], '[]'); assert.equal(await checkNews(r.d, true), 0); assert.equal(await checkNews(r.d), 0); });
test('ağ hatası, eski sunucu, bozuk yanıt ve bozuk kayıt: bildirim yok, durum bozulmaz', async () => {
  const r = rig([A], '["x"]'); r.st.fail = true; assert.equal(await checkNews(r.d), 0); assert.equal(r.m.get(NEWS_KEY), '["x"]'); r.st.fail = false;
  for (const bad of [null, 'x', { a: 1 }]) { r.st.items = bad; assert.equal(await checkNews(r.d), 0); } assert.equal(r.m.get(NEWS_KEY), '["x"]');
  r.st.items = [{ key: 'z:1', kind: 'bilinmeyen' }, { key: 'k:1', kind: 'toString' }, null, { key: 5, kind: 'due' }]; assert.equal(await checkNews(r.d), 0);
  const b = rig([A], '{bozuk'); assert.equal(await checkNews(b.d), 0); assert.equal(b.m.get(NEWS_KEY), '["request:1"]');
});
test('bildirim yarıda kalırsa görüldü yazılmaz; sonraki denetim aynı kimlikle yeniler', async () => { const r = rig([A, B], '[]'); r.st.notifyFail = 'answer'; await checkNews(r.d); assert.equal(r.m.get(NEWS_KEY), '[]'); r.st.notifyFail = ''; assert.equal(await checkNews(r.d), 2); assert.equal(new Set(r.shown.map((x) => x.split('|')[0])).size, 2); });
test('denetim sürerken çıkış: ne bildirim ne kayıt; eşzamanlı iki denetim tek sayılır; çıkış kaydı siler', async () => {
  const r = rig([A], '[]'); r.d.fetchNews = async () => { r.st.valid = false; return { items: [A] }; }; assert.equal(await checkNews(r.d), 0); assert.equal(r.shown.length, 0); assert.equal(r.m.get(NEWS_KEY), '[]');
  const q = rig([A], '[]'); assert.deepEqual((await Promise.all([checkNews(q.d), checkNews(q.d)])).sort(), [0, 1]); assert.ok(CACHE_KEYS.includes(NEWS_KEY)); await clearCaches(q.store); assert.equal(q.m.has(NEWS_KEY), false);
});
test('kayıt büyümez; metinlerin Arnavutçası var', async () => {
  const r = rig([], JSON.stringify(Array.from({ length: 900 }, (_, i) => `e:${i}`))); r.st.items = [A]; await checkNews(r.d); assert.equal((JSON.parse(r.m.get(NEWS_KEY) as string) as string[]).length, 500);
  for (const kind of ['request', 'resend', 'answer', 'payroll', 'due']) { const q = rig([{ key: 'k', kind }], '[]'); q.d.lang = 'sq'; await checkNews(q.d); const [, title, body] = (q.shown[0] as string).split('|') as [string, string, string]; assert.ok(Object.values(SQ).includes(title)); assert.ok(Object.values(SQ).includes(body)); }
});
