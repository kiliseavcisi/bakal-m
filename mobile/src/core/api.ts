// Sunucu istemcisi. Ağ/zaman aşımı/HTTP hataları ApiError'a çevrilir; çağıran güvenli tarafta kalır.
export class ApiError extends Error {
  readonly status: number; // 0 = ağ/zaman aşımı (sunucudan yanıt yok)
  readonly code: string;
  constructor(status: number, code: string, message: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

export interface FetchResponseLike {
  ok: boolean;
  status: number;
  text(): Promise<string>;
}
export type FetchLike = (url: string, init: { method: string; headers: Record<string, string>; body?: string; signal?: AbortSignal }) => Promise<FetchResponseLike>;
/** Ham ikili yükleme (RN'de expo-file-system uploadAsync). */
export type Uploader = (url: string, fileUri: string, headers: Record<string, string>, timeoutMs: number) => Promise<{ status: number; body: string }>;

export interface ApiDeps {
  fetchFn: FetchLike;
  uploader: Uploader;
  getToken: () => string | null;
  timeoutMs?: number;
  uploadTimeoutMs?: number;
}

export interface RequestItem { id: number; title: string; detail: string; dueDate: string | null; status: string }
export interface DocItem { id: number; createdAt: string; status: string; detail: string; requestId: number | null; supplier?: string | null; total?: string | null }
export interface UploadResult { documentId: number; duplicate: boolean }

function parseJson(text: string): unknown {
  try { return JSON.parse(text); } catch { return null; }
}
function errorFrom(status: number, text: string): ApiError {
  const j = parseJson(text) as { error?: { code?: string; message?: string } } | null;
  const code = j?.error?.code ?? `HTTP_${status}`;
  const message = j?.error?.message ?? (status >= 500 ? 'Sunucu hatası' : `Hata ${status}`);
  return new ApiError(status, code, message);
}

export function createApi(baseUrl: string, deps: ApiDeps) {
  const timeoutMs = deps.timeoutMs ?? 8_000;
  const uploadTimeoutMs = deps.uploadTimeoutMs ?? 30_000;

  async function call<T>(method: string, path: string, body?: unknown, auth = true): Promise<T> {
    const headers: Record<string, string> = {};
    if (auth) {
      const t = deps.getToken();
      if (!t) throw new ApiError(401, 'NO_TOKEN', 'Oturum yok');
      headers.Authorization = `Bearer ${t}`;
    }
    if (body !== undefined) headers['Content-Type'] = 'application/json';
    const ac = new AbortController();
    const timer = setTimeout(() => ac.abort(), timeoutMs);
    let res: FetchResponseLike;
    try {
      res = await deps.fetchFn(baseUrl + path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body), signal: ac.signal });
    } catch (e) {
      throw new ApiError(0, ac.signal.aborted ? 'TIMEOUT' : 'NETWORK', ac.signal.aborted ? 'Sunucu yanıt vermedi (zaman aşımı)' : 'Sunucuya ulaşılamadı');
    } finally {
      clearTimeout(timer);
    }
    const text = await res.text().catch(() => '');
    if (!res.ok) throw errorFrom(res.status, text);
    const j = parseJson(text);
    if (j === null) throw new ApiError(res.status, 'BAD_RESPONSE', 'Sunucudan beklenmeyen yanıt');
    return j as T;
  }

  return {
    /** Adres doğru mu? Yalnız bu uygulamanın sunucusu {ok:true, app:'muhasebe'} döner. */
    async health(): Promise<boolean> {
      try {
        const j = await call<{ ok?: boolean; app?: string }>('GET', '/api/health', undefined, false);
        return j.ok === true && j.app === 'muhasebe';
      } catch {
        return false;
      }
    },
    redeem: (code: string, label: string) => call<{ token: string }>('POST', '/api/device/redeem', { code, label }, false),
    login: (username: string, password: string, label: string) => call<{ token: string }>('POST', '/api/device/login', { username, password, label }, false),
    me: () => call<{ companyName: string }>('GET', '/api/m/me'),
    requests: async (): Promise<RequestItem[]> => (await call<{ requests: RequestItem[] }>('GET', '/api/m/requests')).requests,
    documents: async (): Promise<DocItem[]> => (await call<{ documents: DocItem[] }>('GET', '/api/m/documents')).documents,
    logout: () => call<{ ok: boolean }>('POST', '/api/m/logout', {}),
    /** Ham dosya gövdesiyle yükleme; sunucu SHA-256 ile mükerrer fotoğrafı tekrar kaydetmez (güvenli yeniden deneme). */
    async uploadDocument(fileUri: string, requestId: number | null): Promise<UploadResult> {
      const t = deps.getToken();
      if (!t) throw new ApiError(401, 'NO_TOKEN', 'Oturum yok');
      let r: { status: number; body: string };
      try {
        r = await deps.uploader(`${baseUrl}/api/m/documents${requestId !== null ? `?requestId=${requestId}` : ''}`, fileUri, { Authorization: `Bearer ${t}` }, uploadTimeoutMs);
      } catch {
        throw new ApiError(0, 'NETWORK', 'Yükleme sırasında bağlantı koptu');
      }
      if (r.status !== 201 && r.status !== 200) throw errorFrom(r.status, r.body);
      const j = parseJson(r.body) as { documentId?: number; duplicate?: boolean } | null;
      if (!j || typeof j.documentId !== 'number') throw new ApiError(r.status, 'BAD_RESPONSE', 'Sunucudan beklenmeyen yanıt');
      return { documentId: j.documentId, duplicate: j.duplicate === true };
    },
  };
}
export type Api = ReturnType<typeof createApi>;
