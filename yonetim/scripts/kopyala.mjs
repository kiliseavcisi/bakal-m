// Kod biçimi ve gün hesabı büro programıyla AYNI olsun diye app/src/core'dan üretilir. Test farkı yakalar.
import { readFileSync, writeFileSync } from 'node:fs';
import { stripTypeScriptTypes } from 'node:module';
import { fileURLToPath } from 'node:url';
const at = (p) => fileURLToPath(new URL(p, import.meta.url));
export const FILES = ['abonelik', 'dates'];
export const make = (n) => `// OTOMATİK ÜRETİLDİ: app/src/core/${n}.ts → node yonetim/scripts/kopyala.mjs. Elle değiştirmeyin.\n` + stripTypeScriptTypes(readFileSync(at(`../../app/src/core/${n}.ts`), 'utf8')).replace("'./dates.ts'", "'./dates.mjs'").replace(/[ \t]+$/gm, '');
export const target = (n) => at(`../src/uretilen/${n}.mjs`);
if (process.argv[1] === fileURLToPath(import.meta.url)) for (const n of FILES) writeFileSync(target(n), make(n));
