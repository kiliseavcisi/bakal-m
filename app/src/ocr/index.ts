// Çıkarım motoru arayüzü. Çıktı yalnız ÖNERİDİR (I9): insan onayı olmadan deftere geçmez.
export interface ExtractedField {
  value: string;
  confidence: number; // 0..1
  box?: [number, number, number, number]; // kaynak bölge (yoksa alan güvenilmez sayılır)
  source?: string; // alanın okunduğu satır (insan doğrulaması için)
  suspicious?: boolean; // çapraz kontrol tutmadı
  derived?: boolean; // okunmadı, hesaplandı
}
export interface Extraction {
  engine: string;
  version: string;
  fields: Record<string, ExtractedField>;
}
export interface Extractor {
  readonly name: string;
  /** Sonuçta yazabileceği motor adları (saklanan sonucu bulmak için); yoksa name. */
  readonly engines?: string[];
  /** own: belgenin ait olduğu firma; onun numarası ve adı satıcı olarak önerilmez. */
  extract(image: Buffer, mime: string, own?: { taxId?: string | null; name?: string | null; hint?: string }): Promise<Extraction | null>;
}

/** V1: motor yok → elle giriş. Azure/diğer bağlayıcılar V2 (bağlantı ve doğruluk ölçümü sonrası). */
export class NoopExtractor implements Extractor {
  readonly name = 'none';
  async extract(): Promise<null> {
    return null;
  }
}
