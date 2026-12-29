// Alan doğruluğu ölçümü. Kullanım: node olcum/olc.ts <klasör> <motor: eski|yeni> [küme]
// "sessiz yanlış" = yanlış değer, ama ekranda uyarı işareti yok (en tehlikeli hata).
import { readFileSync, readdirSync, writeFileSync } from 'node:fs';
import { parseMoney } from '../src/core/money.ts';
import type { Extractor } from '../src/ocr/index.ts';
const [dir = '', engine = 'yeni', only] = process.argv.slice(2);
const make = async (): Promise<Extractor> => engine === 'eski' ? new (await import('../src/ocr/tesseract.ts')).TesseractExtractor() : new (await import('../src/ocr/yerlesik.ts')).AutoExtractor();
const FIELDS = ['supplierName', 'supplierTaxId', 'invoiceNo', 'date', 'net', 'vat', 'total'];
const norm = (k: string, v: string): string => {
  if (['net', 'vat', 'total'].includes(k)) { const r = parseMoney(v, 'eu'); return r.ok ? String(r.cents) : `?${v}`; }
  return v.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/ı/g, 'i').replace(/[^a-z0-9]/g, k === 'invoiceNo' ? '#' : '');
};
type Row = { ok: number; miss: number; silent: number; flagged: number; n: number }; const zero = (): Row => ({ ok: 0, miss: 0, silent: 0, flagged: 0, n: 0 });
const ex = await make();
for (const set of ['gelistir', 'sinav'].filter((s) => !only || s === only)) {
  const byField = new Map<string, Row>(), byKind = new Map<string, Row & { full: number; docs: number }>(); const bad: string[] = []; let ms = 0, docs = 0, max = 0;
  for (const f of readdirSync(`${dir}/${set}`).filter((n) => n.endsWith('.jpg')).sort()) {
    const truth = JSON.parse(readFileSync(`${dir}/${set}/${f.slice(0, 5)}.json`, 'utf8')) as Record<string, string | number>; const kind = f.split('.')[1] as string;
    const t = performance.now(); const r = await ex.extract(readFileSync(`${dir}/${set}/${f}`), 'image/jpeg').catch((e: Error) => { bad.push(`${f} HATA ${e.message}`); return null; }); const dt = performance.now() - t; ms += dt; max = Math.max(max, dt); docs++;
    const K = byKind.get(kind) ?? { ...zero(), full: 0, docs: 0 }; byKind.set(kind, K); K.docs++; let all = true;
    for (const k of FIELDS) {
      const F = byField.get(k) ?? zero(); byField.set(k, F); const x = r?.fields[k]; const want = typeof truth[k] === 'number' ? String(truth[k]) : norm(k, String(truth[k]));
      const res: keyof Row = !x ? 'miss' : norm(k, x.value) === want ? 'ok' : x.suspicious || x.derived || x.confidence < 0.6 ? 'flagged' : 'silent';
      for (const R of [F, K]) { R.n++; R[res]++; } if (res !== 'ok') { all = false; bad.push(`${f} ${k} ${res}: "${x?.value ?? ''}" ≠ "${truth[k]}"`); }
    }
    if (all) K.full++;
  }
  const line = (n: string, r: Row): string => `${n.padEnd(15)} doğru %${(100 * r.ok / r.n).toFixed(1).padStart(5)}  boş ${r.miss}  işaretli yanlış ${r.flagged}  sessiz yanlış ${r.silent}`;
  console.log(`\n== ${set} (${docs} belge, motor ${engine}, ort ${(ms / docs / 1000).toFixed(1)} sn, en uzun ${(max / 1000).toFixed(1)} sn)`); for (const [k, r] of byField) console.log(line(k, r)); for (const [k, r] of byKind) console.log(line(k, r), ` eksiksiz belge ${r.full}/${r.docs}`);
  const A = [...byField.values()].reduce((a, r) => { for (const k of Object.keys(a) as Array<keyof Row>) a[k] += r[k]; return a; }, zero()); console.log(line('TOPLAM', A)); writeFileSync(`${dir}/${set}-${engine}.txt`, bad.join('\n'));
}
