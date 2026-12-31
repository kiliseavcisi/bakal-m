// Ağ sınırları (docs/GUVENLIK_YEDEK_KDV_V1.md §2E).
import type { IncomingMessage } from 'node:http';
import { AppError } from './db/db.ts';

export interface NetPolicy { trustProxy?: boolean; lanPhoneOnly?: boolean; ratePerMinute?: number; tunnel?: boolean; lanPanel?: () => boolean }

export function isLoopback(ip: string): boolean {
  return ip === '::1' || /^(::ffff:)?127\.\d+\.\d+\.\d+$/.test(ip);
}
/** Araya giren her vekil bu başlıklardan birini ekler: yerelden gelmiş gibi görünse de istek dışarıdandır. */
export const relayed = (req: IncomingMessage): boolean => ['cf-connecting-ip', 'cf-ray', 'x-forwarded-for', 'forwarded'].some((h) => req.headers[h] !== undefined);

/** Vekil arkasında yalnız en yakın vekilin yazdığı SON değer güvenilirdir; öndekileri istemci uydurabilir. */
export function clientIp(req: IncomingMessage, trustProxy: boolean, cloudflare = false): string {
  const direct = req.socket.remoteAddress ?? 'unknown';
  if (!trustProxy) return direct;
  // Yalnız tünel kapısında: Cloudflare bu başlığı kendi yazar. Başka vekilde istemci uydurabileceği için bakılmaz.
  const cf = cloudflare ? req.headers['cf-connecting-ip'] : undefined;
  if (typeof cf === 'string' && cf.length <= 45) return cf;
  const xf = req.headers['x-forwarded-for'];
  const last = String(Array.isArray(xf) ? xf.at(-1) : (xf ?? '')).split(',').at(-1)?.trim();
  return last || direct;
}
/** Büronun kendi ağı: özel IPv4 ile IPv6 yerel adresleri. */
export const isPrivate = (ip: string): boolean => /^(::ffff:)?(10\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.)\d/i.test(ip) || /^(f[cd][0-9a-f]{2}|fe[89ab][0-9a-f]):/i.test(ip);
/** Yönetici işlemleri: masaüstünde yalnız kurulu bilgisayardan; HTTPS sunucuda (lanPhoneOnly yok) her yerden. */
export const isLocalOffice = (req: IncomingMessage, p: NetPolicy): boolean => !p.tunnel && (!p.lanPhoneOnly || (isLoopback(req.socket.remoteAddress ?? '') && !relayed(req)));
/** Yönetici izin verdiyse bürodaki diğer bilgisayarlar; araya vekil girmişse asla (docs/KULLANICILAR_V8.md §2L). */
const lanAllowed = (req: IncomingMessage, p: NetPolicy): boolean => !p.tunnel && !relayed(req) && isPrivate(req.socket.remoteAddress ?? '') && p.lanPanel?.() === true;
const PHONE_PATHS = /^\/(?:m|m\.js|dom\.js|i18n\.js|durum\.js|style\.css|m\.webmanifest|logo\.svg|favicon\.(?:svg|ico)|apple-touch-icon\.png|icon-(?:192|512|maskable-512)\.png|fonts\/[a-z0-9-]+\.woff2|api\/health|api\/device\/(?:redeem|login)|api\/m\/[a-z]+)$/;

export function assertNetwork(req: IncomingMessage, path: string, p: NetPolicy): void {
  if ((p.tunnel || (p.lanPhoneOnly && (!isLoopback(req.socket.remoteAddress ?? '') || relayed(req)))) && !PHONE_PATHS.test(path) && !lanAllowed(req, p)) {
    throw new AppError(403, 'OFFICE_LOCAL_ONLY', 'Büro paneli yalnız programın kurulu olduğu bilgisayardan açılır');
  }
  if (p.trustProxy && (p.tunnel || path.startsWith('/api/')) && path !== '/api/health' && req.headers['x-forwarded-proto'] !== 'https') {
    throw new AppError(403, 'HTTPS_REQUIRED', 'Bağlantı HTTPS olmalı');
  }
}

/** Sabit pencereli istek sınırı; bellek tavanı dolunca en eski kayıt düşer. */
export class RateLimiter {
  readonly max: number;
  readonly cap: number;
  private readonly m = new Map<string, { start: number; n: number }>();
  constructor(max: number, cap = 10_000) { this.max = max; this.cap = cap; }
  get size(): number { return this.m.size; }
  hit(ip: string, now = Date.now()): void {
    const e = this.m.get(ip);
    if (!e || now - e.start >= 60_000 || now < e.start) {
      this.m.delete(ip);
      if (this.m.size >= this.cap) this.m.delete(this.m.keys().next().value as string);
      this.m.set(ip, { start: now, n: 1 });
      return;
    }
    if (++e.n > this.max) throw new AppError(429, 'RATE_LIMIT', 'Çok fazla istek; bir dakika sonra tekrar deneyin');
  }
}

/** Yayın ortamında HTTPS'siz dışa açık başlatmayı engeller. Dönüş: hata metni veya null. */
export function startupProblem(env: Record<string, string | undefined>): string | null {
  const host = env.HOST ?? '127.0.0.1';
  const open = !isLoopback(host) && host !== 'localhost';
  if (env.NODE_ENV === 'production' && open && env.TRUST_PROXY !== '1' && env.ALLOW_HTTP !== '1') {
    return 'Dışa açık yayında HTTPS vekili gerekir: TRUST_PROXY=1 verin (yalnız yerel deneme için ALLOW_HTTP=1).';
  }
  return null;
}
