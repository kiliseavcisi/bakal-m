export function isValidDate(s: string): boolean {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(s);
  if (!m) return false;
  const y = Number(m[1]);
  const mo = Number(m[2]);
  const d = Number(m[3]);
  if (y < 1990 || y > 2100 || mo < 1 || mo > 12 || d < 1) return false;
  const dim = new Date(Date.UTC(y, mo, 0)).getUTCDate();
  return d <= dim;
}

export function periodOf(date: string): string {
  if (!isValidDate(date)) throw new Error('geçersiz tarih');
  return date.slice(0, 7);
}

export function yearOf(date: string): number {
  return Number(periodOf(date).slice(0, 4));
}

export function todayLocalDate(now = new Date(), timeZone = 'Europe/Belgrade'): string {
  const parts = new Intl.DateTimeFormat('en-CA', { timeZone, year: 'numeric', month: '2-digit', day: '2-digit' }).format(now);
  return parts; // YYYY-MM-DD
}
