// Okuma modellerini kurar (docs/OKUMA_MOTORU_V1.md §1). Kaynak: PyPI rapidocr 3.10.1 (Apache-2.0). SHA-256 tutmazsa hiçbir şey yazılmaz.
import { createHash } from 'node:crypto';
import { existsSync, mkdirSync, readFileSync, renameSync, writeFileSync } from 'node:fs';
import { join } from 'node:path';
import { inflateRawSync } from 'node:zlib';
const DIR = join(import.meta.dirname, '..', 'modeller');
const FILES = { 'bul.onnx': ['rapidocr/models/PP-OCRv6_det_small.onnx', '090f04abcd9d9a7498bc4ebf677e4cb9bdce1fe4197ddb7e529f1ef44e1ff94f'], 'tani.onnx': ['rapidocr/models/PP-OCRv6_rec_small.onnx', '6f327246b50388f3c176ae304bd95767ea6dc0c9ae92153ef8cbe210b3c14884'], 'LISANS.md': ['rapidocr-3.10.1.dist-info/licenses/MODEL_LICENSES.md', null] };
const sha = (b) => createHash('sha256').update(b).digest('hex');
const ok = ([n, [, h]]) => existsSync(join(DIR, n)) && (!h || sha(readFileSync(join(DIR, n))) === h);
if (Object.entries(FILES).every(ok)) { console.log('Okuma modelleri hazır.'); process.exit(0); }
const meta = await (await fetch('https://pypi.org/pypi/rapidocr/3.10.1/json')).json();
const url = meta.urls.find((u) => u.filename.endsWith('.whl')).url;
const r = await fetch(url); if (!r.ok) throw new Error(`İndirilemedi (HTTP ${r.status})`);
const z = Buffer.from(await r.arrayBuffer()); const end = z.lastIndexOf(Buffer.from('PK\x05\x06', 'latin1')); const got = {};
for (let p = z.readUInt32LE(end + 16), i = z.readUInt16LE(end + 10); i > 0; i--) {
  const method = z.readUInt16LE(p + 10), size = z.readUInt32LE(p + 20), nl = z.readUInt16LE(p + 28), xl = z.readUInt16LE(p + 30), cl = z.readUInt16LE(p + 32), at = z.readUInt32LE(p + 42), name = z.toString('utf8', p + 46, p + 46 + nl);
  const s = at + 30 + z.readUInt16LE(at + 26) + z.readUInt16LE(at + 28);
  for (const [n, [src]] of Object.entries(FILES)) if (src === name) got[n] = method === 8 ? inflateRawSync(z.subarray(s, s + size)) : z.subarray(s, s + size);
  p += 46 + nl + xl + cl;
}
for (const [n, [, h]] of Object.entries(FILES)) if (!got[n] || (h && sha(got[n]) !== h)) throw new Error(`Model doğrulanamadı: ${n}. Hiçbir şey kurulmadı.`);
mkdirSync(DIR, { recursive: true });
for (const [n, b] of Object.entries(got)) { writeFileSync(join(DIR, n + '.yeni'), b); renameSync(join(DIR, n + '.yeni'), join(DIR, n)); }
console.log('Okuma modelleri kuruldu.');
