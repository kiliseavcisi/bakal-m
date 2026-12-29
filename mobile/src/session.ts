// Oturum + kuyruk + istemci tek yerde. Ekranlar yalnız bunu kullanır.
import { createApi, type Api } from './core/api.ts';
import { clearCaches } from './core/finance.ts';
import { UploadQueue } from './core/queue.ts';
import { fetchFn, files, secure, settings, shareRemote, storage, uploader } from './platform/native.ts';

let token: string | null = null;
let server: string | null = null;
export let api: Api | null = null;

export const queue = new UploadQueue(storage, files, async (item) => {
  if (!api) throw Object.assign(new Error('Sunucu yok'), { status: 0 });
  return api.uploadDocument(item.uri, item.requestId);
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
export async function dropToken(): Promise<void> { token = null; await secure.clearToken().catch(() => {}); }
export async function signOut(): Promise<void> {
  try { await api?.logout(); } catch { /* sunucuya ulaşılamasa da yerelde çık */ }
  await dropToken(); await clearCaches(storage);
}
export async function changeServer(): Promise<void> { await dropToken(); await clearCaches(storage); server = null; await settings.clearServer().catch(() => {}); build(); }
