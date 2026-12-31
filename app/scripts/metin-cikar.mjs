// Büro panelinde görünen Türkçe metinleri kaynak koddan toplar (docs/PANEL_DILI_V6.md §2A). Çeviri eksiğini test bununla yakalar.
// Şablon metinlerde değişken yerleri {0}, {1}… olur. Kullanım: node scripts/metin-cikar.mjs [--eksik]
import { parse } from 'acorn';
import { stripTypeScriptTypes } from 'node:module';
import { readdirSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
const at = (p) => fileURLToPath(new URL(p, import.meta.url));
const files = (d, re) => readdirSync(at(d), { recursive: true }).filter((f) => re.test(f)).map((f) => `${d}/${f}`);
export const SOURCES = { panel: files('../public', /\.js$/).filter((f) => !/\/(m|i18n|dil-sq|dil-en|dil)\.js$/.test(f)), sunucu: files('../src', /\.ts$/), masaustu: files('../../desktop/src', /\.(cjs|js)$/).filter((f) => !/dil/.test(f)) };
const TRCH = /[çğıöşüÇĞİÖŞÜ]/;
const letters = (s) => s.replace(/\{\d+\}/g, '').replace(/[^\p{L}]/gu, '');
const KEYS = /^(class|id|type|href|accept|inputmode|autocomplete|role|for|name|list|style|kind|key|code|scope|pattern|rel|target|viewBox|d|format|script|language)$/;
const CALLS = /^(prepare|exec|querySelector|querySelectorAll|addEventListener|removeEventListener|test|replace|split|includes|startsWith|endsWith|getElementById|createElement|join|send|on|once|handle|invoke|match|fromPartition|sendCommand|appendAudit|createHash|toString|from|digest|str|setHeader|getHeader)$/;
/** Metnin çevresine göre: görünmeyen metin (sınıf, yol, SQL, anahtar) atlanır. Türkçe harf taşıyan metin işlev adına bakılmadan alınır. */
function skip(path, text) {
  for (let i = path.length - 1; i > 0; i--) { const p = path[i - 1], c = path[i];
    if (/^(Import|Export(All|Named))Declaration$/.test(p.type) && c.type !== 'VariableDeclaration') return p.type === 'ImportDeclaration' || p.source === c;
    if (p.type === 'Property') { if (p.key === c) return true; const k = p.key.name ?? p.key.value; if (KEYS.test(k) && i === path.length - 1) return true; }
    if (p.type === 'MemberExpression' && p.computed && p.property === c) return true;
    if (p.type === 'BinaryExpression' && ['===', '!==', '==', '!='].includes(p.operator)) return true;
    if (p.type === 'SwitchCase' && p.test === c) return true;
    if (p.type === 'CallExpression' && p.arguments.includes(c) && !TRCH.test(text) && CALLS.test(p.callee.property?.name ?? p.callee.name ?? '')) return true;
    if (/^(BlockStatement|ArrowFunctionExpression|FunctionDeclaration)$/.test(p.type)) return false;
  } return false;
}
export function extract(path) {
  let src = readFileSync(at(path), 'utf8'); if (path.endsWith('.ts')) src = stripTypeScriptTypes(src); const out = [];
  const ast = parse(src, { ecmaVersion: 'latest', sourceType: path.endsWith('.cjs') ? 'script' : 'module', allowReturnOutsideFunction: true });
  const add = (path2, s) => { const t = s.trim(); if (letters(t).length < 2 || /\b(SELECT|INSERT|UPDATE|DELETE|CREATE|ALTER|PRAGMA)\b/.test(t) || skip(path2, t)) return; out.push(t); };
  const walk = (n, path2) => { if (!n || typeof n.type !== 'string') return; const me = [...path2, n];
    if (n.type === 'Literal' && typeof n.value === 'string') add(me, n.value);
    else if (n.type === 'TemplateLiteral') add(me, n.quasis.map((q, i) => q.value.cooked + (i < n.expressions.length ? `{${i}}` : '')).join(''));
    for (const [k, v] of Object.entries(n)) if (k !== 'type' && v && typeof v === 'object') (Array.isArray(v) ? v : [v]).forEach((x) => walk(x, me)); };
  walk(ast, []); return out;
}
if (process.argv[1] === fileURLToPath(import.meta.url)) for (const [k, fs] of Object.entries(SOURCES)) { const seen = new Set(); for (const f of fs) for (const t of extract(f)) seen.add(t); console.log(`== ${k} ${seen.size}`); for (const t of seen) console.log(t); }
