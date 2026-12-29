// Sunucu adresi normalleştirme. RN'in URL sınıfı eksik olabildiğinden düzenli ifade kullanılır.
const HOST_RE = /^(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)*$/;

/** HTTP yalnız büro içi adreslerde: özel ağ IP'si, localhost, .local veya noktasız bilgisayar adı. Alan adında parola açık gitmesin. */
const isLocal = (h: string): boolean => /^(10\.|127\.|192\.168\.|172\.(1[6-9]|2\d|3[01])\.)[\d.]+$/.test(h) || !h.includes('.') || h.endsWith('.local');

export function normalizeServerUrl(input: string): string | null {
  const raw = input.trim();
  if (raw === '' || raw.length > 200 || /[\s\u0000-\u001f]/.test(raw)) return null;
  const withScheme = /^[A-Za-z][A-Za-z0-9+.-]*:\/\//.test(raw) ? raw : `http://${raw}`;
  const m = /^(https?):\/\/([^/?#:@]+)(?::(\d{1,5}))?\/?$/i.exec(withScheme);
  if (!m) return null; // kimlik bilgisi, yol, sorgu, başka şema → reddet
  const host = (m[2] as string).toLowerCase();
  if (!HOST_RE.test(host)) return null;
  if (/^\d+(\.\d+){3}$/.test(host) && host.split('.').some((o) => Number(o) > 255)) return null; // geçersiz IPv4
  const scheme = (m[1] as string).toLowerCase() === 'https' || !isLocal(host) ? 'https' : 'http';
  const port = m[3];
  if (port !== undefined) {
    const n = Number(port);
    if (n < 1 || n > 65535) return null;
  }
  return `${scheme}://${host}${port !== undefined ? `:${Number(port)}` : ''}`;
}
