// Sunucu adresi normalleştirme. RN'in URL sınıfı eksik olabildiğinden düzenli ifade kullanılır.
const HOST_RE = /^(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)*$/;

export function normalizeServerUrl(input: string): string | null {
  const raw = input.trim();
  if (raw === '' || raw.length > 200 || /[\s\u0000-\u001f]/.test(raw)) return null;
  const withScheme = /^[A-Za-z][A-Za-z0-9+.-]*:\/\//.test(raw) ? raw : `http://${raw}`;
  const m = /^(https?):\/\/([^/?#:@]+)(?::(\d{1,5}))?\/?$/i.exec(withScheme);
  if (!m) return null; // kimlik bilgisi, yol, sorgu, başka şema → reddet
  const scheme = (m[1] as string).toLowerCase();
  const host = m[2] as string;
  if (!HOST_RE.test(host)) return null;
  if (/^\d+(\.\d+){3}$/.test(host) && host.split('.').some((o) => Number(o) > 255)) return null; // geçersiz IPv4
  const port = m[3];
  if (port !== undefined) {
    const n = Number(port);
    if (n < 1 || n > 65535) return null;
  }
  return `${scheme}://${host.toLowerCase()}${port !== undefined ? `:${Number(port)}` : ''}`;
}
