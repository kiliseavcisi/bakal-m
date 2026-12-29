// AES-256-GCM zarfı: 'MUH1' | 12 bayt nonce | 16 bayt etiket | şifreli veri. aad: dosyanın kimliği (yer değiştirme/karıştırma engeli).
import { createCipheriv, createDecipheriv, hkdfSync, randomBytes } from 'node:crypto';

const MAGIC = Buffer.from('MUH1');
export const SEAL_OVERHEAD = 32;
export function seal(key: Buffer, data: Buffer, aad: string): Buffer {
  const iv = randomBytes(12);
  const c = createCipheriv('aes-256-gcm', key, iv);
  c.setAAD(Buffer.from(aad));
  const body = Buffer.concat([c.update(data), c.final()]);
  return Buffer.concat([MAGIC, iv, c.getAuthTag(), body]);
}
export function open(key: Buffer, box: Buffer, aad: string): Buffer {
  if (box.length < 32 || !box.subarray(0, 4).equals(MAGIC)) throw new Error('şifreli dosya biçimi geçersiz');
  const d = createDecipheriv('aes-256-gcm', key, box.subarray(4, 16), { authTagLength: 16 });
  d.setAAD(Buffer.from(aad));
  d.setAuthTag(box.subarray(16, 32));
  return Buffer.concat([d.update(box.subarray(32)), d.final()]);
}
export function deriveKey(secret: Buffer, purpose: string): Buffer {
  return Buffer.from(hkdfSync('sha256', secret, Buffer.alloc(0), `muhasebe:${purpose}`, 32));
}
