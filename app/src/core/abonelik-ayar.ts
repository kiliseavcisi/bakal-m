// Aboneliğin satıcıya ait ayarları (docs/ABONELIK_V7.md §5). TEK YER: ücret, iletişim ve açık anahtar burada değişir.
/** Açık anahtarlar (base64url, 32 bayt). Boşken abonelik denetimi KAPALIDIR. Gizli anahtar buraya YAZILMAZ. Anahtar değişince yenisi eklenir. */
export const PUBLIC_KEYS: readonly string[] = [];
/** Ücretsiz deneme: ilk girişten başlayarak bu kadar gün tam kullanım. */
export const TRIAL_DAYS = 7;
/** Yıllık ücret (cent). null: henüz belirlenmedi, ekranda yazmaz. */
export const PRICE_CENTS: number | null = null;
/** Yenileme için telefon ya da e-posta. Boşken yazmaz. */
export const CONTACT = '';
