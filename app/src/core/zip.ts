// Bağımlılıksız, sıkıştırmasız (STORE) ZIP yazıcı. Ad: UTF-8 bayrağı. CRC32: node:zlib.
import { crc32 } from 'node:zlib';

export interface ZipFile {
  name: string; // '/' ayraçlı göreli yol; mutlak yol, '..' ve ters eğik çizgi yasak
  data: Buffer;
}

export function safeZipName(name: string): boolean {
  return name.length > 0 && name.length <= 200 && !name.startsWith('/') && !name.includes('\\') && !name.split('/').some((p) => p === '..' || p === '' || p === '.');
}

export function makeZip(files: ZipFile[], when = new Date()): Buffer {
  if (files.length > 65000) throw new Error('çok fazla dosya');
  const dosTime = (when.getHours() << 11) | (when.getMinutes() << 5) | (when.getSeconds() >> 1);
  const dosDate = (Math.max(0, when.getFullYear() - 1980) << 9) | ((when.getMonth() + 1) << 5) | when.getDate();
  const locals: Buffer[] = [];
  const centrals: Buffer[] = [];
  let offset = 0;
  const seen = new Set<string>();
  for (const f of files) {
    if (!safeZipName(f.name)) throw new Error(`geçersiz zip adı: ${f.name}`);
    if (seen.has(f.name)) throw new Error(`yinelenen zip adı: ${f.name}`);
    seen.add(f.name);
    if (f.data.length >= 0xffffffff) throw new Error('dosya çok büyük');
    const name = Buffer.from(f.name, 'utf8');
    const crc = crc32(f.data) >>> 0;
    const lh = Buffer.alloc(30);
    lh.writeUInt32LE(0x04034b50, 0); lh.writeUInt16LE(20, 4); lh.writeUInt16LE(0x0800, 6); lh.writeUInt16LE(0, 8);
    lh.writeUInt16LE(dosTime, 10); lh.writeUInt16LE(dosDate, 12); lh.writeUInt32LE(crc, 14);
    lh.writeUInt32LE(f.data.length, 18); lh.writeUInt32LE(f.data.length, 22); lh.writeUInt16LE(name.length, 26); lh.writeUInt16LE(0, 28);
    const ch = Buffer.alloc(46);
    ch.writeUInt32LE(0x02014b50, 0); ch.writeUInt16LE(20, 4); ch.writeUInt16LE(20, 6); ch.writeUInt16LE(0x0800, 8); ch.writeUInt16LE(0, 10);
    ch.writeUInt16LE(dosTime, 12); ch.writeUInt16LE(dosDate, 14); ch.writeUInt32LE(crc, 16);
    ch.writeUInt32LE(f.data.length, 20); ch.writeUInt32LE(f.data.length, 24); ch.writeUInt16LE(name.length, 28);
    ch.writeUInt32LE(offset, 42);
    locals.push(lh, name, f.data);
    centrals.push(ch, name);
    offset += 30 + name.length + f.data.length;
    if (offset >= 0xffffffff) throw new Error('paket çok büyük (ZIP64 V2)');
  }
  const cd = Buffer.concat(centrals);
  const end = Buffer.alloc(22);
  end.writeUInt32LE(0x06054b50, 0); end.writeUInt16LE(files.length, 8); end.writeUInt16LE(files.length, 10);
  end.writeUInt32LE(cd.length, 12); end.writeUInt32LE(offset, 16);
  return Buffer.concat([...locals, cd, end]);
}
