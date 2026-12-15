// Davet kodu: 10 hane, Crockford base32 (sunucuyla aynı normalleştirme). İstemci yalnız biçimi denetler; doğruluğu sunucu bilir.
const ALPHABET = '0123456789ABCDEFGHJKMNPQRSTVWXYZ';
export const INVITE_LEN = 10;

export function normalizeInviteCode(input: string): string {
  return input.toUpperCase().replace(/[\s-]/g, '').replace(/O/g, '0').replace(/[IL]/g, '1');
}
export function isValidInviteFormat(input: string): boolean {
  const c = normalizeInviteCode(input);
  return c.length === INVITE_LEN && [...c].every((ch) => ALPHABET.includes(ch));
}
/** Yazarken XXXXX-XXXXX görünümü. */
export function formatInviteInput(input: string): string {
  const c = normalizeInviteCode(input).slice(0, INVITE_LEN);
  return c.length > 5 ? `${c.slice(0, 5)}-${c.slice(5)}` : c;
}
