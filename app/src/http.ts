import type { IncomingMessage, ServerResponse } from 'node:http';
import { AppError } from './db/db.ts';

export const SECURITY_HEADERS: Record<string, string> = {
  'X-Content-Type-Options': 'nosniff',
  'Referrer-Policy': 'no-referrer',
  'X-Frame-Options': 'DENY',
  'Cross-Origin-Resource-Policy': 'same-origin',
};
export const HTML_CSP = "default-src 'self'; img-src 'self' blob: data:; frame-src blob:; object-src 'none'; base-uri 'none'; form-action 'self'; frame-ancestors 'none'";

export async function readBody(req: IncomingMessage, limit: number): Promise<Buffer> {
  const declared = Number(req.headers['content-length'] ?? 0);
  if (declared > limit) throw new AppError(413, 'TOO_BIG', 'İstek çok büyük');
  const chunks: Buffer[] = [];
  let size = 0;
  for await (const ch of req) {
    const b = ch as Buffer;
    size += b.length;
    if (size > limit) {
      req.destroy();
      throw new AppError(413, 'TOO_BIG', 'İstek çok büyük');
    }
    chunks.push(b);
  }
  return Buffer.concat(chunks);
}

export async function readJson(req: IncomingMessage, limit = 8 * 1024 * 1024): Promise<Record<string, unknown>> {
  const ct = String(req.headers['content-type'] ?? '');
  if (!ct.startsWith('application/json')) throw new AppError(415, 'BAD_TYPE', 'application/json bekleniyor');
  const buf = await readBody(req, limit);
  try {
    const v = JSON.parse(buf.toString('utf-8')) as unknown;
    if (typeof v !== 'object' || v === null || Array.isArray(v)) throw new Error('nesne bekleniyor');
    return v as Record<string, unknown>;
  } catch {
    throw new AppError(400, 'BAD_JSON', 'Geçersiz JSON');
  }
}

export function send(res: ServerResponse, status: number, body: unknown, extra: Record<string, string> = {}): void {
  const data = JSON.stringify(body);
  res.writeHead(status, { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'no-store', ...SECURITY_HEADERS, ...extra });
  res.end(data);
}

export function sendBuffer(res: ServerResponse, status: number, data: Buffer | string, headers: Record<string, string>): void {
  res.writeHead(status, { 'Cache-Control': 'no-store', ...SECURITY_HEADERS, ...headers });
  res.end(data);
}

export function sendError(res: ServerResponse, e: unknown): void {
  if (e instanceof AppError) {
    send(res, e.status, { error: { code: e.code, message: e.message, details: e.details } }, e.code === 'RATE_LIMIT' ? { 'Retry-After': '60' } : {});
    return;
  }
  console.error('[500]', e);
  send(res, 500, { error: { code: 'INTERNAL', message: 'Beklenmeyen sunucu hatası' } });
}

export function bearer(req: IncomingMessage): string | undefined {
  const h = String(req.headers.authorization ?? '');
  return h.startsWith('Bearer ') ? h.slice(7).trim() : undefined;
}

const LABEL: Readonly<Record<string, string>> = { password: 'Parola', current: 'Şimdiki parola', next: 'Yeni parola', code: 'Kod', name: 'Ad', username: 'Kullanıcı adı', email: 'E-posta', reason: 'Neden', title: 'Başlık', address: 'Adres' };
export function str(o: Record<string, unknown>, k: string, max = 500, required = false): string {
  const v = o[k];
  if (v === undefined || v === null) {
    if (required) throw new AppError(400, 'BAD_INPUT', `${LABEL[k] ?? k} gerekli`);
    return '';
  }
  if (typeof v !== 'string') throw new AppError(400, 'BAD_INPUT', `${k} metin olmalı`);
  if (v.length > max) throw new AppError(400, 'BAD_INPUT', `${k} çok uzun`);
  if (required && v.trim() === '') throw new AppError(400, 'BAD_INPUT', `${LABEL[k] ?? k} gerekli`);
  return v;
}
export function int(v: unknown, label: string): number {
  if (typeof v !== 'number' || !Number.isSafeInteger(v) || v < 0) throw new AppError(400, 'BAD_INPUT', `${label} geçersiz`);
  return v;
}
export function pathId(s: string | undefined, label = 'id'): number {
  const n = Number(s);
  if (!/^\d{1,12}$/.test(s ?? '') || !Number.isSafeInteger(n) || n < 1) throw new AppError(400, 'BAD_INPUT', `${label} geçersiz`);
  return n;
}
