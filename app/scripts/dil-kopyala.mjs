// Telefon metinlerinin tek kaynağı app/public/i18n.js; mobil uygulamaya tipli kopya üretir.
import { readFileSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
const at = (p) => fileURLToPath(new URL(p, import.meta.url));
export function toTs(js) {
  return '// OTOMATİK ÜRETİLDİ: app/public/i18n.js → node app/scripts/dil-kopyala.mjs. Elle değiştirmeyin.\nexport type Lang = \'tr\' | \'sq\';\n' + js
    .replace('export const SQ = {', 'export const SQ: Record<string, string> = {').replace('const MONTHS = {', 'const MONTHS: Record<Lang, string[]> = {')
    .replace('pickLang(saved, locale)', 'pickLang(saved: string | null, locale: string | undefined): Lang').replace('tr(lang, text) {', 'tr(lang: Lang, text: string): string {').replace('Object.hasOwn(SQ, text) ? SQ[text] : text', 'SQ[text] ?? text')
    .replace('when(lang, iso, now = new Date()) {', 'when(lang: Lang, iso: string | null, now = new Date()): string {').replace('const k = (x) =>', 'const k = (x: Date): number =>')
    .replace('export const DOC_STATUS = {', "export const DOC_STATUS: Record<string, ['ok' | 'warn' | 'err', string]> = {")
    .replace('export const ASK = {', 'export const ASK: Record<string, string> = {').replace('export const ASK_STATUS = {', "export const ASK_STATUS: Record<string, ['ok' | 'warn' | 'err', string]> = {").replace('export const DUE = {', 'export const DUE: Record<string, string> = {')
    .replace('monthLabel(lang, p) { const m = MONTHS[lang][Number(p.slice(5, 7)) - 1];', 'monthLabel(lang: Lang, p: string): string { const m = MONTHS[lang][Number(p.slice(5, 7)) - 1] as string;').replace('m[0].toUpperCase()', '(m[0] as string).toUpperCase()').replace('addMonth(p, k) {', 'addMonth(p: string, k: number): string {').replace('thisMonth(now = new Date()) {', 'thisMonth(now = new Date()): string {').replace('eur(c) {', 'eur(c: number): string {')
    .replace('export function slipRows(l) {', "export interface SlipLine { id: number; firstName: string; lastName: string; personalNo: string; base: number; overtime: number; holiday: number; night: number; bonus: number; gross: number; employeePension: number; employerPension: number; taxBase: number; tax: number; deduction: number; net: number }\nexport type SlipRow = [string, number, string];\nexport function slipRows(l: SlipLine): SlipRow[] {")
    .replace('const opt = [[', 'const opt: SlipRow[] = [[').replace("-l.deduction, '']] : [])", "-l.deduction, '']] as SlipRow[] : [])");
}
/** Görünen adın yazıldığı bütün üretilmiş dosyalar: [yol, eski içerik → yeni içerik]. Test aynı listeyle farkı yakalar. */
export const adOf = (js) => { const m = /export const AD = '([A-Za-z0-9ÇĞİÖŞÜËçğıöşüë ]{2,30})';/.exec(js); if (!m) throw new Error('i18n.js içinde AD bulunamadı ya da geçersiz'); return m[1]; };
export const TARGETS = [
  ['../public/index.html', (s, ad) => s.replace(/<title>[^<]*<\/title>/, `<title>${ad}</title>`)],
  ['../public/m.html', (s, ad) => s.replace(/<title>[^<]*<\/title>/, `<title>${ad}</title>`)],
  ['../src/core/ad.ts', (_s, ad) => `// OTOMATİK ÜRETİLDİ (app/public/i18n.js → AD). Elle değiştirmeyin.\nexport const AD = '${ad}';\n`],
  ['../../desktop/src/ad.json', (_s, ad) => JSON.stringify({ ad }) + '\n'],
  ['../../mobile/app.json', (s, ad) => { const j = JSON.parse(s); j.expo.name = ad; return JSON.stringify(j, null, 2) + '\n'; }],
];
if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const js = readFileSync(at('../public/i18n.js'), 'utf8'); const ad = adOf(js); writeFileSync(at('../../mobile/src/core/i18n.ts'), toTs(js));
  for (const [p, f] of TARGETS) { let old = ''; try { old = readFileSync(at(p), 'utf8'); } catch { /* ilk üretim */ } writeFileSync(at(p), f(old, ad)); }
}
