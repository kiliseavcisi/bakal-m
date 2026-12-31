// Oturum + kuyruk + istemci tek yerde. Ekranlar yalnız bunu kullanır.
import { createApi, type Api } from './core/api.ts';
import { clearCaches } from './core/finance.ts';
import { pickLang } from './core/i18n.ts';
import { checkNews } from './core/news.ts';
import { canNotify, clearShown, showNews, startBackground, stopBackground } from './platform/notify.ts';
import { UploadQueue } from './core/queue.ts';
import { fetchFn, files, secure, settings, shareRemote, storage, uploader } from './platform/native.ts';

let token: string | null = null;
let server: string | null = null;
export let api: Api | null = null;

export const queue = new UploadQueue(storage, files, async (item) => {
  if (!api) throw Object.assign(new Error('Sunucu yok'), { status: 0 });
  return api.uploadDocument(item.uri, item.requestId, item.kind);
});

function build(): void {
  api = server ? createApi(server, { fetchFn, uploader, getToken: () => token }) : null;
}
/** Muhasebecinin gönderdiği dosyayı geçici indirir, paylaşım/görüntüleme penceresini açar, sonra siler. */
export async function openFile(id: number, name: string, mime: string): Promise<void> { if (api && token) await shareRemote(api.fileUrl(id), token, name, mime); }
export function makeApi(url: string): Api {
  return createApi(url, { fetchFn, uploader, getToken: () => token });
}

export async function restore(): Promise<{ server: string | null; hasToken: boolean }> {
  server = await settings.getServer().catch(() => null);
  token = await secure.getToken().catch(() => null);
  build();
  await queue.load();
  return { server, hasToken: token !== null };
}
export async function saveServer(url: string): Promise<void> { await settings.setServer(url); server = url; build(); }
export async function saveToken(t: string): Promise<void> { await secure.setToken(t); token = t; queue.resumeAfterLogin(); }
export async function dropToken(): Promise<void> { token = null; await stopBackground(); await clearShown(); await secure.clearToken().catch(() => {}); }
export async function signOut(): Promise<void> {
  try { await api?.logout(); } catch { /* sunucuya ulaşılamasa da yerelde çık */ }
  await dropToken(); await clearCaches(storage);
}
export async function changeServer(): Promise<void> { await dropToken(); await clearCaches(storage); server = null; await settings.clearServer().catch(() => {}); build(); }

// ---- Haber denetimi (docs/KALAN_KONULAR_V4.md §2E) ----
/** silent: uygulama öne geldi, müşteri zaten bakıyor. İzin yoksa sunucuya hiç sorulmaz. */
export async function news(silent = false): Promise<void> {
  if (!(await canNotify())) return;
  if (!api || !token) { // arka planda uygulama ekranı hiç açılmamış olabilir: yalnız oturumu oku, kuyruğa dokunma
    server = await settings.getServer().catch(() => null); token = await secure.getToken().catch(() => null); build();
  }
  const mine = token; const a = api; if (!a || !mine) return;
  const lang = pickLang(await storage.getItem('dil').catch(() => null), locale());
  await checkNews({ store: storage, fetchNews: () => a.news(), notify: showNews, lang, valid: () => token === mine }, silent);
  if (silent) await clearShown();
}
const locale = (): string | undefined => { try { return Intl.DateTimeFormat().resolvedOptions().locale; } catch { return undefined; } };
export async function watchNews(): Promise<void> { if (token && (await canNotify())) await startBackground(); }
