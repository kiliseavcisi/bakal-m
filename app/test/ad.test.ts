import { test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { AD } from '../src/core/ad.ts';

test('görünen ad tek kaynaktan: üretilmiş bütün dosyalar aynı; iç kimlikler değişmez', async () => {
  const m = (await import('../scripts/dil-kopyala.mjs' as string)) as { adOf: (s: string) => string; TARGETS: Array<[string, (s: string, ad: string) => string]> };
  const at = (p: string): string => readFileSync(new URL(p.replace(/^\.\.\//, '../'), new URL('../scripts/', import.meta.url)), 'utf8');
  const ad = m.adOf(at('../public/i18n.js')); assert.equal(ad, AD);
  for (const [p, f] of m.TARGETS) assert.equal(at(p), f(at(p), ad), `${p} eski; dil-kopyala.mjs çalıştırın`);
  assert.throws(() => m.adOf("export const AD = '<b>';"));
  const e = (JSON.parse(at('../../mobile/app.json')) as { expo: { slug: string; android: { package: string } } }).expo; // değişirse telefon güncellemeyi ayrı uygulama sayar
  assert.equal(e.android.package, 'com.example.muhasebefatura'); assert.equal(e.slug, 'muhasebe-fatura');
  assert.match(at('../src/server.ts'), /app: 'muhasebe'/); assert.match(at('../src/server.ts'), /'muhasebe\.db'/); // eski telefonlar ve veri dosyası
});
