// Cihaza özgü bağdaştırıcılar. Mantık src/core içinde (test edilir); burası ince bir kabuktur.
import AsyncStorage from '@react-native-async-storage/async-storage';
import * as SecureStore from 'expo-secure-store';
import * as FS from 'expo-file-system/legacy';
import type { FileOps, KeyValueStorage } from '../core/queue.ts';
import type { FetchLike, Uploader } from '../core/api.ts';

export const storage: KeyValueStorage = {
  getItem: (k) => AsyncStorage.getItem(k),
  setItem: (k, v) => AsyncStorage.setItem(k, v),
};

const TOKEN_KEY = 'device-token';
const SERVER_KEY = 'server-url';
export const secure = {
  getToken: () => SecureStore.getItemAsync(TOKEN_KEY),
  setToken: (t: string) => SecureStore.setItemAsync(TOKEN_KEY, t),
  clearToken: () => SecureStore.deleteItemAsync(TOKEN_KEY),
};
export const settings = {
  getServer: () => AsyncStorage.getItem(SERVER_KEY),
  setServer: (u: string) => AsyncStorage.setItem(SERVER_KEY, u),
  clearServer: () => AsyncStorage.removeItem(SERVER_KEY),
};

const DIR = `${FS.documentDirectory ?? ''}yuklemeler/`;
export const files: FileOps = {
  async copyIn(srcUri, id, ext) {
    await FS.makeDirectoryAsync(DIR, { intermediates: true }).catch(() => {});
    const dest = `${DIR}${id}.${ext}`;
    await FS.copyAsync({ from: srcUri, to: dest });
    return dest;
  },
  async remove(uri) {
    await FS.deleteAsync(uri, { idempotent: true });
  },
};

export const fetchFn: FetchLike = (url, init) => fetch(url, init);

export const uploader: Uploader = async (url, fileUri, headers, timeoutMs) => {
  // uploadAsync'in zaman aşımı yok; yarışla sınırla. Sunucu SHA-256 ile mükerrer yüklemeyi tekrar kaydetmez.
  const task = FS.uploadAsync(url, fileUri, {
    httpMethod: 'POST',
    uploadType: FS.FileSystemUploadType.BINARY_CONTENT,
    headers: { ...headers, 'Content-Type': 'application/octet-stream' },
  });
  let timer: ReturnType<typeof setTimeout> | undefined;
  const limit = new Promise<never>((_, rej) => { timer = setTimeout(() => rej(new Error('timeout')), timeoutMs); });
  try {
    const r = await Promise.race([task, limit]);
    return { status: r.status, body: r.body };
  } finally {
    if (timer) clearTimeout(timer);
  }
};
