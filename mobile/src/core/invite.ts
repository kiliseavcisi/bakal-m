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

/** Parola girişi: sunucuyla aynı tolerans (büyük/küçük, tire, boşluk, O/0, I/L/1). */
export const normalizePassword = normalizeInviteCode;
export function isValidPasswordFormat(input: string): boolean {
  return /^[0-9A-HJKMNP-TV-Z]{12}$/.test(normalizeInviteCode(input));
}
/** Yazarken 4'lü gruplara böl: ABCD-EFGH-JKMN */
export function formatPasswordInput(input: string): string {
  const c = normalizeInviteCode(input).slice(0, 12);
  return [c.slice(0, 4), c.slice(4, 8), c.slice(8)].filter(Boolean).join('-');
}
export function isValidUsername(input: string): boolean {
  return /^[a-z0-9._-]{3,30}$/.test(input.trim().toLowerCase());
}
