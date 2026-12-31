// Aboneliğin durumu ve yazma kapısı (docs/ABONELIK_V7.md §2). Belirsizlikte okuma açık, yazma kapalı.
import type { DB } from '../db/db.ts';
import { AppError, nowIso, tx } from '../db/db.ts';
import { addDays, coveredUntil, dayDiff, newOfficeNo, publicKey, readLicence } from '../core/abonelik.ts';
import type { Licence } from '../core/abonelik.ts';
import { CONTACT, PRICE_CENTS, PUBLIC_KEYS, TRIAL_DAYS } from '../core/abonelik-ayar.ts';
import { todayLocalDate } from '../core/dates.ts';

export type SubState = 'off' | 'active' | 'trial' | 'ended' | 'trial_ended' | 'unknown';
export interface SubStatus { state: SubState; writable: boolean; until: string | null; startsOn: string | null; daysLeft: number | null; officeNo: string | null; priceCents: number | null; contact: string }
export interface SubConfig { keys?: readonly string[]; now?: () => Date }

/** Abonelik bitince de açık kalan yazma uçları. Burada olmayan her yazma ucu KAPALIDIR. */
export const ALWAYS_OPEN: ReadonlySet<string> = new Set([
  '/api/login', '/api/logout', '/api/m/logout', '/api/device/redeem', '/api/device/login',
  '/api/security/mfa/start', '/api/security/mfa/confirm', '/api/security/mfa/disable', '/api/security/password', '/api/security/sessions/revoke-others',
  '/api/backup/run', '/api/backup/recovery-code', '/api/subscription',
  '/api/invites/:id/revoke', '/api/devices/:id/revoke', '/api/customer-logins/:id/disable', '/api/customer-logins/:id/reset', '/api/customer-logins/:id/finance',
  '/api/security/email', '/api/phone-address',
  '/api/users/:id', '/api/users/:id/disable', '/api/users/:id/reset', '/api/lan-panel', // erişimi daraltma ve parola; yeni kullanıcı kapalı
]);

interface Row { office_no: string; seen_day: string; ended_days: number; ended_day: string; trial_start: string }

export class Subscription {
  private readonly db: DB;
  private readonly keys: readonly string[];
  private readonly now: () => Date;
  private warned = false;
  constructor(db: DB, cfg: SubConfig = {}) { this.db = db; this.keys = cfg.keys ?? PUBLIC_KEYS; this.now = cfg.now ?? (() => new Date()); }

  private row(): Row {
    const get = (): Row | undefined => this.db.prepare('SELECT office_no, seen_day, ended_days, ended_day, trial_start FROM subscription_state WHERE id = 1').get() as unknown as Row | undefined;
    const r = get();
    if (r) return r;
    this.db.prepare("INSERT OR IGNORE INTO subscription_state (id, office_no, seen_day, ended_days, ended_day) VALUES (1, ?, '', 0, '')").run(newOfficeNo());
    return get() as Row;
  }
  private licences(office: string): Licence[] {
    const keys = this.keys.map(publicKey); // satıra değil imzaya güvenilir: elle eklenen satır sayılmaz
    return (this.db.prepare('SELECT code FROM subscriptions ORDER BY id').all() as Array<{ code: string }>).map((x) => readLicence(keys, x.code)).filter((l): l is Licence => l !== null && l.office === office);
  }

  status(): SubStatus {
    const base = { until: null, startsOn: null, daysLeft: null, officeNo: null, priceCents: PRICE_CENTS, contact: CONTACT };
    if (this.keys.length === 0) return { ...base, state: 'off', writable: true };
    try {
      const r = this.row(), ls = this.licences(r.office_no), clock = todayLocalDate(this.now());
      const day = clock > r.seen_day ? clock : r.seen_day;
      // Deneme bir kez, ilk girişte başlar; başlangıcı sonra değişmez
      const start = r.trial_start || day;
      if (!r.trial_start) this.db.prepare("UPDATE subscription_state SET trial_start = ? WHERE id = 1 AND trial_start = ''").run(start);
      const trial = { from: start, until: addDays(start, TRIAL_DAYS - 1) };
      // Denemede alınan bitişik abonelik denemeyi uzatır: ödeyen büroya "deneme bitiyor" denmez
      const joined = coveredUntil([...ls, trial], day);
      const paid = coveredUntil(ls, day) ?? (joined !== null && joined > trial.until ? joined : null), until = paid ?? joined;
      const next = ls.map((l) => l.from).filter((d) => d > day).sort()[0] ?? null;
      if (until !== null) {
        if (day !== r.seen_day || r.ended_days) this.db.prepare("UPDATE subscription_state SET seen_day = ?, ended_days = 0, ended_day = '' WHERE id = 1").run(day);
        return { ...base, state: paid ? 'active' : 'trial', writable: true, until, startsOn: paid ? null : next, daysLeft: dayDiff(day, until), officeNo: r.office_no };
      }
      // Saat yanlışlıkla ileri kaymış olabilir: "bitti" üç ayrı günde görülmeden son görülen gün ilerlemez
      if (clock > r.ended_day && clock > r.seen_day) {
        const n = r.ended_days + 1;
        if (n >= 3) this.db.prepare("UPDATE subscription_state SET seen_day = ?, ended_days = 0, ended_day = '' WHERE id = 1").run(clock);
        else this.db.prepare('UPDATE subscription_state SET ended_days = ?, ended_day = ? WHERE id = 1').run(n, clock);
      }
      const past = ls.map((l) => l.until).filter((d) => d < day).sort().at(-1) ?? null;
      return { ...base, state: past || next ? 'ended' : 'trial_ended', writable: false, until: past ?? trial.until, startsOn: next, officeNo: r.office_no };
    } catch (e) {
      if (!this.warned) { this.warned = true; console.error('[abonelik] durum okunamadı, yeni kayıt kapalı:', (e as Error).message); }
      return { ...base, state: 'unknown', writable: false };
    }
  }

  /** Yönlendiricideki tek kapı. Gövde okunmadan önce çağrılır. */
  assertWritable(method: string, path: string, phone: boolean): void {
    if (method === 'GET' || ALWAYS_OPEN.has(path) || this.status().writable) return;
    // Mükellefe büronun aboneliğinden söz edilmez
    throw new AppError(402, 'SUBSCRIPTION_ENDED', phone ? 'Muhasebecin şu an yeni belge ve istek alamıyor. Eski kayıtların duruyor.' : 'Abonelik etkin değil: kayıtlarınızı görüp indirebilirsiniz, yeni kayıt giremezsiniz. Abonelik için Ayarlar ve yedek sayfasını açın.');
  }

  install(userId: number, code: string): SubStatus {
    if (this.keys.length === 0) throw new AppError(409, 'SUBSCRIPTION_OFF', 'Abonelik denetimi kapalı; kod gerekmiyor');
    let keys;
    try { keys = this.keys.map(publicKey); } catch { throw new AppError(500, 'SUBSCRIPTION_KEY', 'Programdaki abonelik anahtarı bozuk; satıcıya bildirin'); }
    const l = readLicence(keys, code);
    if (!l) throw new AppError(422, 'BAD_LICENCE', 'Abonelik kodu geçersiz. Kodun tamamını kopyaladığınızdan emin olun.');
    tx(this.db, () => {
      const r = this.row();
      if (l.office !== r.office_no) throw new AppError(422, 'OTHER_OFFICE', 'Bu kod başka bir müşteri numarası için verilmiş');
      if (this.db.prepare('SELECT 1 FROM subscriptions WHERE licence_id = ?').get(l.id)) return;
      // Süresi geçmiş kodu saat yanlış olabilir diye bilgisayar saatine göre değil, veriliş gününe göre ele al
      if (l.until < l.issued) throw new AppError(422, 'LICENCE_EXPIRED', 'Bu kodun süresi geçmiş');
      this.db.prepare('INSERT INTO subscriptions (licence_id, code, from_day, until_day, created_by, created_at) VALUES (?,?,?,?,?,?)').run(l.id, code.replace(/\s+/g, ''), l.from, l.until, userId, nowIso());
      this.db.prepare("UPDATE subscription_state SET seen_day = ?, ended_days = 0, ended_day = '' WHERE id = 1").run(l.issued);
    });
    return this.status();
  }
}
