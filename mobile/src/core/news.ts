// Yeni haber denetimi (docs/KALAN_KONULAR_V4.md §2E). Saf mantık: ağ, depo ve bildirim dışarıdan verilir.
import { NEWS_KEY, type Store } from './finance.ts';
import { tr, type Lang } from './i18n.ts';

export type NewsKind = 'request' | 'resend' | 'answer' | 'payroll' | 'due';
const TEXT: Record<NewsKind, string> = { request: 'Muhasebecin bir belge istiyor', resend: 'Gönderdiğin bir belge geri geldi', answer: 'İsteğin yanıtlandı', payroll: 'Yeni bordro hazır', due: 'Yaklaşan bir vergi ödemesi var' };
const MAX_KEYS = 500;

export interface NewsDeps {
  store: Store;
  fetchNews: () => Promise<unknown>;
  /** Aynı id'li bildirim öncekinin yerine geçer; bu yüzden yarıda kalan denetim tekrarlanınca çift bildirim çıkmaz. */
  notify: (id: string, title: string, body: string) => Promise<void>;
  lang: Lang;
  /** Denetim sürerken çıkış yapıldıysa false: sonuç yazılmaz, bildirim gösterilmez. */
  valid: () => boolean;
}
let running = false;

/** silent: uygulama açıkken gelen haber görülmüş sayılır. Dönüş: gösterilen bildirim sayısı. Hata hiçbir şeyi değiştirmez; sonraki denetim yeniden dener. */
export async function checkNews(d: NewsDeps, silent = false): Promise<number> {
  if (running) return 0;
  running = true;
  try {
    const raw = (await d.fetchNews()) as { items?: unknown } | null;
    if (!raw || !Array.isArray(raw.items)) return 0;
    const items = raw.items.filter((x): x is { key: string; kind: NewsKind } => !!x && typeof x.key === 'string' && x.key.length < 100 && typeof x.kind === 'string' && Object.hasOwn(TEXT, x.kind));
    const saved = await d.store.getItem(NEWS_KEY); let seen: string[] | null = null;
    if (saved !== null) try { const j: unknown = JSON.parse(saved); if (Array.isArray(j)) seen = j.filter((x): x is string => typeof x === 'string'); } catch { /* bozuk kayıt: ilk denetim gibi sessiz başlar */ }
    const fresh = seen === null ? [] : items.filter((x) => !(seen as string[]).includes(x.key));
    if (!d.valid()) return 0;
    let shown = 0;
    if (!silent) for (const kind of new Set(fresh.map((x) => x.kind))) { await d.notify(kind, tr(d.lang, TEXT[kind]), tr(d.lang, 'Görmek için uygulamayı açın.')); shown++; }
    if (!d.valid()) return shown;
    if (seen === null || fresh.length) await d.store.setItem(NEWS_KEY, JSON.stringify([...new Set([...items.map((x) => x.key), ...(seen ?? [])])].slice(0, MAX_KEYS)));
    return shown;
  } catch { return 0; } finally { running = false; }
}
