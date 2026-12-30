// Telefon metinlerinin tek kaynağı app/public/i18n.js; mobil uygulamaya tipli kopya üretir.
import { readFileSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
const at = (p) => fileURLToPath(new URL(p, import.meta.url));
export function toTs(js) {
  return '// OTOMATİK ÜRETİLDİ: app/public/i18n.js → node app/scripts/dil-kopyala.mjs. Elle değiştirmeyin.\nexport type Lang = \'tr\' | \'sq\' | \'en\';\n' + js
    .replace('export const SQ = {', 'export const SQ: Record<string, string> = {').replace('export const EN = {', 'export const EN: Record<string, string> = {').replace('const DICT = {', 'const DICT: Partial<Record<Lang, Record<string, string>>> = {').replace('const MONTHS = {', 'const MONTHS: Record<Lang, string[]> = {')
    .replace('pickLang(saved, locale)', 'pickLang(saved: string | null, locale: string | undefined): Lang').replace('tr(lang, text) {', 'tr(lang: Lang, text: string): string {').replace('return D[text];\n', 'return D[text] as string;\n').replace("? D[k].replace('{0}', n[2])", "? (D[k] as string).replace('{0}', n[2] as string)")
    .replace('message(lang, address, username, password) {', 'message(lang: Lang, address: string, username: string, password: string): string {').replace('parseMessage(text) {', 'parseMessage(text: string): { address: string; username: string; password: string } | null {').replace('const g = (re) =>', 'const g = (re: RegExp): string =>')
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
  ['../public/m.html', (s, ad) => s.replace(/<title>[^<]*<\/title>/, `<title>${ad}</title>`).replace(/(web-app-title" content=")[^"]*/, `$1${ad}`)],
  ['../public/m.webmanifest', (_s, ad) => JSON.stringify({ name: ad, short_name: ad, id: '/m', start_url: '/m', scope: '/m', display: 'standalone', background_color: '#ffffff', theme_color: '#ffffff', icons: [['192', 'any'], ['512', 'any'], ['maskable-512', 'maskable']].map(([n, purpose]) => ({ src: `/icon-${n}.png`, sizes: n === '192' ? '192x192' : '512x512', type: 'image/png', purpose })) }, null, 2) + '\n'],
  ['../src/core/ad.ts', (_s, ad) => `// OTOMATİK ÜRETİLDİ (app/public/i18n.js → AD). Elle değiştirmeyin.\nexport const AD = '${ad}';\n`],
  ['../../desktop/src/ad.json', (_s, ad) => JSON.stringify({ ad }) + '\n'],
  ['../../mobile/app.json', (s, ad) => { const j = JSON.parse(s); j.expo.name = ad; return JSON.stringify(j, null, 2) + '\n'; }],
];
/** Masaüstü sözlüğü: panel sözlüğü ve çevirici tek dosyada; ana süreç require ile, ATK yan paneli <script> ile okur. */
export function toDesktop(i18n, dilSq, dilEn, dil) {
  const obj = (js, name) => { const m = new RegExp(`export const ${name} = (\\{[\\s\\S]*?\\n\\});`).exec(js); const f = /export function translator[\s\S]*?\n\}\n/.exec(js); if (name ? !m : !f) throw new Error('sözlük okunamadı'); return name ? m[1] : f[0].replace('export ', ''); };
  return `// OTOMATİK ÜRETİLDİ: app/public/{i18n,dil-sq,dil-en,dil}.js → node app/scripts/dil-kopyala.mjs. Elle değiştirmeyin.\n(function (g) {\n'use strict';\nconst SQ = ${obj(i18n, 'SQ')};\nconst PANEL = ${obj(dilSq, 'PANEL')};\nconst EN = ${obj(i18n, 'EN')};\nconst PANEL_EN = ${obj(dilEn, 'PANEL_EN')};\n${obj(dil, '')}const TO = { sq: translator({ ...SQ, ...PANEL }), en: translator({ ...EN, ...PANEL_EN }) };\nconst X = { ceviri: (l, s) => (Object.hasOwn(TO, l) ? TO[l](String(s)) : s) };\nif (typeof module !== 'undefined') module.exports = X; else g.DIL = X;\n})(this);\n`;
}
if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const js = readFileSync(at('../public/i18n.js'), 'utf8'); const ad = adOf(js); writeFileSync(at('../../mobile/src/core/i18n.ts'), toTs(js));
  writeFileSync(at('../../desktop/src/dil-kopya.js'), toDesktop(js, readFileSync(at('../public/dil-sq.js'), 'utf8'), readFileSync(at('../public/dil-en.js'), 'utf8'), readFileSync(at('../public/dil.js'), 'utf8')));
  for (const [p, f] of TARGETS) { let old = ''; try { old = readFileSync(at(p), 'utf8'); } catch { /* ilk üretim */ } writeFileSync(at(p), f(old, ad)); }
}
