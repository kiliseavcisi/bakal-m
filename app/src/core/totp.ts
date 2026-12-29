// TOTP (RFC 6238: SHA-1, 30 sn, 6 hane) ve base32. Bağımlılıksız, saf.
import { createHmac } from 'node:crypto';

const B32 = 'ABCDEFGHIJKLMNOPQRSTUVWXYZ234567';
export const STEP_SECONDS = 30;

export function base32(b: Buffer): string {
  let bits = 0, val = 0, out = '';
  for (const x of b) {
    val = (val << 8) | x; bits += 8;
    while (bits >= 5) { out += B32[(val >>> (bits - 5)) & 31]; bits -= 5; }
    val &= (1 << bits) - 1;
  }
  return bits > 0 ? out + B32[(val << (5 - bits)) & 31] : out;
}

export function totpAt(secret: Buffer, step: number): string {
  const msg = Buffer.alloc(8);
  msg.writeBigUInt64BE(BigInt(step));
  const h = createHmac('sha1', secret).update(msg).digest();
  const o = (h[19] as number) & 15;
  return String((h.readUInt32BE(o) & 0x7fffffff) % 1_000_000).padStart(6, '0');
}

/** Kodun ait olduğu adımı döndürür (±1 adım); lastStep ve öncesi tekrar sayılır → null. */
export function matchTotp(secret: Buffer, code: string, nowMs: number, lastStep: number): number | null {
  const now = Math.floor(nowMs / 1000 / STEP_SECONDS);
  for (const s of [now, now - 1, now + 1]) if (s > lastStep && totpAt(secret, s) === code) return s;
  return null;
}
