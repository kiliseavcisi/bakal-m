// OTOMATİK ÜRETİLDİ: app/src/core/dates.ts → node yonetim/scripts/kopyala.mjs. Elle değiştirmeyin.
export function isValidDate(s        )          {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(s);
  if (!m) return false;
  const y = Number(m[1]);
  const mo = Number(m[2]);
  const d = Number(m[3]);
  if (y < 1990 || y > 2100 || mo < 1 || mo > 12 || d < 1) return false;
  const dim = new Date(Date.UTC(y, mo, 0)).getUTCDate();
  return d <= dim;
}

export function periodOf(date        )         {
  if (!isValidDate(date)) throw new Error('geçersiz tarih');
  return date.slice(0, 7);
}

export function yearOf(date        )         {
  return Number(periodOf(date).slice(0, 4));
}

export function todayLocalDate(now = new Date(), timeZone = 'Europe/Belgrade')         {
  const parts = new Intl.DateTimeFormat('en-CA', { timeZone, year: 'numeric', month: '2-digit', day: '2-digit' }).format(now);
  return parts; // YYYY-MM-DD
}

export function addMonths(period        , n        )         {
  const t = Number(period.slice(0, 4)) * 12 + Number(period.slice(5, 7)) - 1 + n;
  return `${Math.floor(t / 12)}-${String((t % 12) + 1).padStart(2, '0')}`;
}
/** Üzerinde çalışılan dönem: ayın 20'sine kadar (dahil) önceki ay, sonra bu ay. */
export function workingPeriod(today        )         {
  return Number(today.slice(8, 10)) <= 20 ? addMonths(today.slice(0, 7), -1) : today.slice(0, 7);
}
/** Beyan/defter son günü: KDV mükellefi izleyen ayın 20'si; değilse çeyreği izleyen ayın 15'i. */
export function filingDue(period        , vatRegistered         )         {
  if (vatRegistered) return `${addMonths(period, 1)}-20`;
  const m = Number(period.slice(5, 7));
  return `${addMonths(period, ((3 - (m % 3)) % 3) + 1)}-15`;
}
