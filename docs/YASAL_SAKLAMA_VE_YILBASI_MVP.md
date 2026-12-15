# Yasal Saklama, Müşteri Aktarımı ve Yılbaşı Hedefi (v0.1, kod YOK)

Tarih: 15.12.2026. Hedef: yılbaşı (≈16 gün). Ana belgeler: `ALGORITMA_VE_YOL_HARITASI.md`, `TEKNOLOJI_VE_DOGRULUK.md`, `URUN_VE_SATIS.md`.

## 1. Dürüst takvim değerlendirmesi
16 günde **tam ürün (defter + ATK + AI + masaüstü) çıkmaz.** Çıkabilecek, riski kabul edilebilir kapsam: **"iç pilot (alfa)"** — 1 büro + birkaç müşteri, paralel çalışma, ücretsiz, **yasal iddia yok, ATK gönderimi yok.**
Bunun dışındaki her şey (ücretli satış, ATK entegrasyonu, defter) yılbaşından sonraya kalır. Ölçütler tutmadan "yayına çıktı" denmez.

### Yılbaşı alfa kapsamı (öneri)
| Dahil | Dahil değil (sonra) |
|---|---|
| Müşteri uygulaması: davet kodu, foto çekim + kalite rehberi, yükleme kuyruğu, durum | ATK gönderimi/dosya çıktısı; mobilde beyan/vergi özeti paylaşımı; mesajlaşma; push zinciri ayrıntıları |
| Sunucu: kayıt, belge deposu (şifreli, değişmez orijinal), OCR çağrısı (tek motor), doğrulama kuralları | Çift motor/LLM çapraz doğrulama |
| Muhasebeci inceleme tablosu (masaüstü/web): görüntü + alanlar + onay/düzelt/reddet | Defter, bilanço, bordro |
| Mükerrer L1 (dosya hash) + L3 (iş anahtarı, DB benzersiz kısıt) | L2/L4–L7 |
| **Basit belge talebi** (muhasebeci talep açar → müşteri mobilde görür, belge yükler, durum) — ana belge §0B |
| Mevcut müşteri listesi **içe aktarma** (CSV/Excel) | Eski programdan tam veri geçişi |
| Saklama politikası **alanları** ve silme kilidi (silme yok) | Otomatik imha, e-imzalı defter |
| Dışa aktarım: onaylı faturalar CSV/Excel (muhasebecinin programına elle yükleme) | Doğrudan program entegrasyonu |

**Seçilecek kapsamı sizin onayınıza bırakıyorum**; kapsamı genişletirsek takvim kayar, bunu gizlemem.

## 2. Yasal saklama — araştırma sonucu (alt-ajan raporu; **hiçbiri resmî metinden doğrulanmadı**)
Ajan resmî PDF'lere ağ kısıtı nedeniyle ulaşamadı; bilgiler arama özetlerinden. **Hiç madde "DOĞRULANDI" değil.**

| Belge | Süre (iddia) | Kaynak | Güven |
|---|---|---|---|
| Günlük defter, defter-i kebir, yardımcı defterler | ≥ **10 yıl**, mali yıl sonundan | Kanun 06/L-032 md. 20.3 (madde no. ikincil) | İkincil, 3 kaynak uyumlu |
| Defter kayıtlarının dayanağı belgeler (fatura, fiş, banka ekstresi) | **ÇELİŞKİ: 5 mi, 6 mı, 10 mu** | Aynı kanun | İkincil, çelişkili |
| Satış ve ödeme belgeleri | ≥ 3 yıl (tek kaynak) | Aynı kanun | Zayıf |
| Yıllık mali tablolar | Süresiz | Aynı kanun | İkincil |
| Bordro | Süresiz | KPMG, Corpenza | İkincil |
| Vergi usul genel kayıt süresi | **Bulunamadı** | Vergi Usul Kanunu (28.01.2024) | — |
| KDV faturaları/beyanları | **Bulunamadı** | KDV Kanunu md. 50 | — |
| Fiskal fiş/cihaz verisi, MF 01/2026 | **Bulunamadı** | — | — |
| Taranmış/fotoğraflanmış kopya = asıl belge mi | **Bulunamadı** | — | — |
| Kişisel veri: silme/saklama sınırı, yurt dışı aktarım | Kanun 06/L-082 (metin okunmadı) | AIP denetler | — |
| Mükellef/büro değişiminde devir | **Bulunamadı** | — | — |

Kaynaklar: [06/L-032 PDF](https://cps.rks-gov.net/wp-content/uploads/2020/09/LAW_NO._06_L-032___ON_ACCOUNTING_FINANCIAL_REPORTING_AND_AUDITING-2.pdf), [KPMG](https://assets.kpmg.com/content/dam/kpmg/al/pdf/Kosovo-news-2018.pdf), [Corpenza](https://corpenza.com/en/annual-reporting-process-of-your-company-in-kosovo), [PwC vergi usul özeti](https://www.pwc.com/al/en/Tax_Alert_Kosovo_The_Law_on_the_Administration_of_Tax_Procedures.pdf), [06/L-082](https://www.dataguidance.com/sites/default/files/law_no._06_l_-082_on_protection_of_personal_data_0.pdf).

**Sonuç:** Bu tabloya yasal dayanak olarak güvenilmez. Yılbaşı öncesi **Kosova'da bir muhasebe uzmanı/avukata** şu üç maddenin resmî metnini (06/L-032 md. 20, Vergi Usul Kanunu saklama maddesi, KDV Kanunu md. 50) teyit ettirmek ve taranmış kopyanın geçerliliğini sormak şart.

### 2.1 Ürün kuralları (belirsizlik altında güvenli taraf)
1. Saklama süresi **kodda sabit değil, yapılandırma politikası**; belge türü başına, başlangıç = mali yıl sonu. **Varsayılan: en uzun iddia (10 yıl; bordro/mali tablo süresiz).**
2. **Otomatik silme yok.** Süre dolunca yalnız "silinebilir" bildirimi; silme muhasebeci + müşteri onayı + kayıt.
3. Saklama süresi dolmadan silme/üzerine yazma **teknik olarak engellenir** (WORM/sürümleme). Silme talebi (kişisel veri) çakışırsa hukuki inceleme kuyruğu.
4. **Taranmış kopya için hukuki iddia yok.** Arayüzde "asıl belge saklanmalıdır" uyarısı (müşteri tarafı). Hash, zaman damgası, değişiklik kaydı tutulur.
5. Veri konumu: bölge ayarlanabilir; yurt dışı kısıtı netleşene kadar sunucu bölgesi sözleşmede açıkça yazılır; **[DOĞRULA]**.
6. Büro ayrılması/mükellef değişimi: tam dışa aktarım paketi (belgeler + meta + denetim izi), ayrı onaylı işlem.
7. Defter elektronik tutulacaksa e-imza gereği (md. 20 iddiası) F4'te ele alınır.

## 3. Mevcut müşteri aktarımı (içe aktarma) — algoritma
Girdi: büronun müşteri listesi (Excel/CSV): ünvan, NUI/vergi no, KDV durumu, adres, iletişim, (varsa) kullandığı program/dönem.
1. **Dosya al + sürümle** (ham dosya saklanır). Hata: format tanınmazsa şablon indir ekranı.
2. **Sütun eşleme** (kullanıcı sütunları alanlara bağlar, önizleme). Hata: zorunlu alan eşlenmemişse ilerleme.
3. **Satır doğrulama** (boşluk, biçim, kimlik no biçimi, tekrar). Hata: satır başına hata raporu; **geçerli satırlar bile onaysız içeri alınmaz.**
4. **Mükerrer cari tespiti** (kimlik no + ünvan benzerliği, normalize). Hata: şüpheli → birleştirme/ayrı tutma kararı kullanıcıda.
5. **Kuru çalıştırma (dry-run)**: kaç yeni/güncel/atlanan, farklar. Onaysız yazma yok.
6. **Atomik içe aktarım** (hepsi ya da hiçbiri, parti kimliğiyle). Hata: ortada kesilirse geri sarılır.
7. **Geri alma** (parti kimliğiyle toplu geri). 8. **Davet kodu üretimi** (müşteri başına, toplu, tek kullanımlık).
Aktarım hata kataloğu: karakter kodlaması (ş/ë/ç/Kiril), Excel'de baştaki sıfır kaybı ve bilimsel gösterim (NUI), tarih biçimi, birleşik hücre, çok sayfa, ondalık ayraç, aynı dosya iki kez, binlerce satır (bellek), kısmi başarısızlık, yanlış büro/firma altına aktarma (hedef kiracı onay ekranı). Her biri için örnek dosya testi yazılır.


## 3A. Eski programdan veri alma yöntemleri (araştırma: hangi program bilinmiyor)
Kosova muhasebecilerinin yaygın programını **araştırmada bulamadım** (pazar payı verisi yok); program adı ve dışa aktarım yetenekleri **muhasebecilerden öğrenilecek (F0)**. Yöntemler güvenilirlik sırasıyla:
| # | Yöntem | Güvenilirlik | Not |
|---|---|---|---|
| 1 | **Dışa aktarılan Excel/CSV raporlar** (mizan, cari listesi, kebir/yevmiye, stok listesi) | Yüksek, çoğu programda var | Evrensel yol; sütun eşleme + dry-run (§3) |
| 2 | Programın yapılandırılmış dışa aktarımı (XML/TXT/özel biçim) | Yüksek, program bağımlı | Program öğrenilince biçim bağlayıcısı |
| 3 | Veritabanı yedeği/ODBC doğrudan okuma | Orta; yetki, lisans ve şema belgesi gerekir | Satıcı izni olmadan yapılmaz; bozulma riski |
| 4 | Programın API'si | Çoğu yerel programda yok olabilir | Var mı: F0'da sor |
| 5 | **PDF/foto rapor + OCR** (mizan, kebir) | Düşük | Son çare; her satır insan onayı |
| 6 | Elle giriş (açılış bakiyeleri) | Kesin ama yavaş | Dry-run + denetim izi |
**Aktarım doğrulaması (zorunlu):** içeri alınan mizan **Σborç=Σalacak**; eski programın mizan toplamı ile bizim açılış toplamı **birebir eşleşmeli** (eşleşmezse aktarım onaylanmaz); cari bakiyeleri toplamı = ilgili hesap bakiyesi; hesap planı eşleme tablosu (eski kod → bizim kod) kullanıcı onaylı; tarih kesim noktası (açılış tarihi) açık seçilir.
**Yetki sorunu varsa:** (1) ve (6) yeterli (rapor almak için ek yetki gerekmez). Programın dışa aktarımı kapalıysa muhasebeciden **mizan/kebir PDF'i veya basılı raporu** istenir (5).
**F0 görevi:** her pilot büro için: program adı/sürümü, hangi raporları Excel'e aktarabiliyor, örnek dosya (anonim), hesap planı.

## 4. Görselden tabloya hattı (OCR hariç) — teknoloji
Seçim ilkesi: tek dil (TypeScript), minimum altyapı (yılbaşı hedefi), OCR **arayüz arkasında değiştirilebilir**.
| Parça | Seçim | Not |
|---|---|---|
| Mobil | React Native (Expo) + yerel belge tarayıcı modülü | iOS/Android ML Kit/VisionKit tabanlı |
| Sunucu API | Node.js (TypeScript) + Fastify | Şema doğrulama (Zod/JSON Schema) |
| Veritabanı | PostgreSQL | Benzersiz kısıt, transaction, satır-düzeyi kiracı güvenliği |
| İş kuyruğu | PostgreSQL tabanlı kuyruk (ör. pg-boss) | Ek altyapı yok; idempotent işler |
| Belge deposu | S3 uyumlu nesne depolama, sunucu tarafı şifreleme | Orijinal değişmez |
| Masaüstü/inceleme | İlk sürümde **web arayüzü** (React), Tauri sarmalı sonra | Yılbaşı için en hızlı yol |
| OCR | Arayüz: `extract(image) → alanlar+güven+kutu` | Motor kıyas testiyle seçilir |
Kesin kütüphane/sürümler: kod başlarken bağımlılık denetimi (bakım, lisans, güvenlik).

## 5. Yılbaşı alfa için risk ve ölçüt
| Risk | Önlem | Ölçüt |
|---|---|---|
| Takvim yetmez | Kapsam kilidi (§1), her gün çalışan dikey dilim | 5. gün: foto→tablo uçtan uca |
| Yasal belirsizlik | İddia yok, uzman teyidi, silme kilidi | Hukuk onayı olmadan ücretli sürüm yok |
| Gerçek fatura yok → OCR test edilemez | Pilot büro belgeleri (anonim, izinli) | ≥50 belge, altın set |
| Gerçek müşteri verisiyle prod hatası | Test/canlı ayrımı, canlıda ek onay, yedek | Geri yükleme testi |
| İçe aktarma verisi bozulur | Dry-run + geri alma | Örnek dosya testleri |
| Tek kişi/küçük ekip tükenmişliği | Kapsam kesme hakkı (önce yakalama, sonra dışa aktarım) | Günlük kapsam gözden geçirme |

## 6. Gün gün plan taslağı (15.12 → 31.12)
1. **15–17.12:** kararlar (§7), hukuk teyidi başlat, pilot büro ve örnek belgeler, depo/CI iskeleti, DB şeması (kiracı, kullanıcı, müşteri, belge, alan, denetim izi).
2. **18–22.12:** kimlik+davet kodu, mobil çekim+yükleme, sunucu kuyruk+depolama, OCR bağlayıcısı, doğrulama kuralları.
3. **23–27.12:** inceleme tablosu, mükerrer L1/L3, müşteri içe aktarma, dışa aktarım CSV.
4. **28–30.12:** güvenlik/yedek/kaos testleri, pilot kurulumu, eğitim.
5. **31.12–:** pilot canlı (paralel çalışma), günlük geri bildirim.
Gecikme olursa kesilecek sıra: dışa aktarım → L3 inceleme gelişmişliği → mobil rehber ayrıntısı. **Çekirdek:** foto→OCR→inceleme→onaylı kayıt.

## 7. Başlamadan önce gereken kararlar
1. Yılbaşı hedefi **iç pilot (alfa)** olarak kabul mü? Ücretli lansman/ATK dahilse takvim gerçekçi değil.
2. Pilot büro ve 3–5 müşteri hazır mı? İzin verdikleri **gerçek anonim faturalar** var mı?
3. Hangi OCR sağlayıcıya erişiminiz/bütçeniz var (Azure/Google/kendi sunucu)? Faturaların bulutta işlenmesine pilot büro izin verir mi?
4. Müşteri listesi hangi biçimde (Excel/CSV/başka programdan dışa aktarım)? Örnek dosya paylaşılabilir mi?
5. Hukuk teyidi için bir Kosovalı muhasebe uzmanı/avukata ulaşabilir misiniz?
6. Kodlamaya başlamamı onaylıyor musunuz? Kod, bu belgelere göre yazılır; değişiklikte belge ve testler birlikte güncellenir.
