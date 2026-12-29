# V2 NOTLARI — Demo V1'de eksik kalanlar

**29 Aralık 2026'da kapananlar** (ayrıntı: `GUVENLIK_YEDEK_KDV_V1.md`): KDV oranlarının mevzuat teyidi ve indirim kuralları, hesap ekleme/sınıflandırma, iki adımlı giriş, parola değiştirme/sıfırlama, oturum kapatma, genel istek sınırı, vekil IP'si ve HTTPS zorunluluğu, LAN'da yalnız telefon yolları, şifreli yedek + geri yükleme.

**V2 ile kapananlar** (ayrıntı: `GELISTIRME_V2.md`): satış ve günlük Z kaydı, iade/alacak dekontu, kısmi ödeme ve avans, ödeme/tahsilat ve yaşlandırma, elle fiş, iptal ve düzeltme arayüzü, KDV kararını sonradan değiştirme, aylık KDV özeti ve son gün, ay kapanış adımları, kâr/zarar, bilanço, hesap ekstresi, açılışta bütün firmalar, istek anahtarı, arka plan okuma, yerleşik OCR, metinli PDF, telefonda Arnavutça, firma düzenleme, toplu talep. **Açık kalan:** ATK'ya gönderim, banka bağlantısı, bordro, sabit kıymet, döviz, ithalat/yatırım kutuları, KDV alacağının devri (yalnız uyarı), panelin Arnavutçası, Arnavutça metinlerin anadil kontrolü.

**V4 ile kapananlar** (ayrıntı: `KALAN_KONULAR_V4.md`): banka ekstresi eşleme ve mutabakat, KDV alacağının devri ve iadesi, demirbaş ve amortisman, dövizli belge ve kur farkı, telefona bildirim.

Durum: Demo V1 (app/) çalışır. Aşağıdakiler bilinçli olarak V1 dışında bırakıldı.
Etiket: [K]=kritik (canlıdan önce şart), [O]=orta, [D]=düşük.

## 1. Güvenlik / altyapı
- [K] PostgreSQL + RLS (SET LOCAL, BYPASSRLS yok); demo SQLite (`node:sqlite`) tek-dosya.
- [K] İnternet yayınında şifreli nesne depolama (yerelde BitLocker; yedekler zaten şifreli).
- [O] Fastify'a geçiş; sürüm kilitleme; bağımlılık denetimi. `exceljs` geçişli bağımlılıkları (glob/fstream/uuid) eski → değiştir veya izole işlem.
- [O] Kripto-silme (I16) ve saklama-süresi motoru.
- [D] Çok ofisli kiracılık (multi-tenancy).

## 2. OCR / belge
- [K] Okuma motoru değişti (`OKUMA_MOTORU_V1.md`): Tesseract yerine bilgisayarda çalışan PP-OCRv6. **Eksik:** gerçek faturalarla doğruluk ölçümü, kalem satırları, el yazısı.
- [O] Fiş QR kodu okuma; HEIC desteği; fotoğraf kalite uyarısı (bulanık/eğik/kırpık).
- [O] Belge dönüşünde olası mükerrer (numarasız fatura) için daha akıllı eşleme.

## 3. Mobil
- [K] Yerel uygulama (React Native/Expo), çevrimdışı kuyruk, push bildirimi, cihaz bağlama.
- [O] sq/sr/tr/en dil seçenekleri (i18n).

## 4. Muhasebe kuralları
- [K] Uzman teyidi: başlangıç hesap planı, %50 araç matrahının ATK kutularına bölünmesi. (Oranlar mevzuattan doğrulandı.)
- [K] Alacak dekontu/iade, avans, kısmi ödeme, döviz, kalem düzeyinde KDV kuralı (şimdi fatura düzeyinde), ters yükleme, ithalat ve yatırım malı kutuları.
- [K] Saklama süreleri doğrulanmadı (5/6/10 çelişkisi) → hukuk doğrulaması.
- [O] Fatura iptali ↔ benzersiz anahtar yeniden kullanımı kuralı.
- [O] Açılış mizanı yalnız ilk fişten önce (şimdi uyarı+blok).
- [O] Ters kayıt (reversal) arayüzü (servis var, UI yok).
- [O] Banka mutabakatı, bordro, sabit kıymet, dönem kapanışı.

## 5. Devlet (ATK/TAK) entegrasyonu
- [K] Genel API bulunamadı (EDI). Dosya/aktarım protokolü, kanal-1 durum makinesi, muhasebeci onayı sonrası gönderim, hata/yeniden gönderim.
- [K] Aylık KDV beyanı (20'si) üretimi.
- [O] MF 01/2026 mali yazılım (SEF) durumu belirsiz → doğrula.

## 6. İçe aktarma
- [O] CSV kodlama seçimi kullanıcıya (şimdi: UTF-8 yoksa windows-1250 uyarısı).
- [O] Eski programın gerçek örnek çıktısı → eşleme şablonları (pilot muhasebeci programının adı bekleniyor).
- [D] Çoklu sayfa XLSX.

## 7. UI
- [D] Mobil başlık/“Çıkış” düğmesi kozmetik (`.small-btn` düzeltildi, yeniden ekran görüntüsü alınmadı).
- [O] `invoices/check` KDV hesabını arayüze döndürsün.

## 7B. Kullanıcı listesinden (docs/LISTE_INCELEMESI_YIGIT_2026-12-14.md)
- [YAPILDI V1.2] KDV indirilebilirliği (varsayılan şüpheli, 1820) ve numaralı faturada içerik mükerrer uyarısı. Kalan: sonradan indirilebilirliği değiştirme (ters kayıt + yeni fatura arayüzü), kalem bazlı indirilebilirlik.
- [O] Belge türü sınıflandırma, kalite eşiği, çok sayfalı/çoklu fatura, para birimi alanı, elle makbuz akışı ve anomali uyarıları, kalıcı OCR kuyruğu ("OCR bekliyor"), kota/429 testi, eşzamanlı düzenleme sürüm no, idempotency anahtarı, dönem kapanış raporu/20'si uyarısı, gün ışığı saati testleri.
- [K] Backtest (alan doğruluğu, KDV farkı, "emin ama yanlış"), K0 görüşme formu, anonim veri şablonu, hukuk kontrol listesi.

## 7C. Arşiv / ibraz (V1.4 yapıldı: arama, hash doğrulamalı belge açma, ZIP ibraz paketi, denetim kaydı)
- [K] Şifreli depo + saklama süresi doğrulanınca politika motoru; yasal bekletme (legal hold); yedekten geri yükleme sonrası hash taraması.
- [O] ZIP64 (>4 GB), imzalı paket (paket hash'inin zaman damgalı/dijital imzası), PDF'e arama damgası, müşteri/denetçi için süreli salt-okunur paylaşım bağlantısı, belge sürümleri (yeniden çekilen fotoğraf), toplu hash tarama işi (gece), ibraz erişim izinleri (rol bazlı).
- [O] Birden çok belgeli fatura (ek sayfalar), elle girilmiş faturaya sonradan belge ekleme (ek belge olayı), arşiv aramasında tam metin (OCR metni) ve sayfalama arayüzü.

## 7D. Saklama / silme (KARAR: şimdilik HİÇ silinmez)
- [K] V2'de netleştirilecek: yasal saklama süreleri (defter/belge/KDV; 5-6-10 çelişkisi), süre sonu imha prosedürü, kişisel veri silme talebi ↔ yasal saklama çatışması, kripto-silme (I16), yedeklerde silme, yasal bekletme (legal hold). Bunlar kapanana kadar `test/retention.test.ts` kilidi kalır; politika motoru eklenirken test bilinçli olarak güncellenir.

## 8. Açık sorular (kullanıcıdan)
1. Pilot muhasebecinin program adı + örnek dışa aktarım.
2. Gerçek fatura örnekleri (kişisel veri silinmiş).
3. Alfa kapsamı onayı (yıl sonu).
4. Hukuki doğrulama sorumlusu.

## 8. Masaüstü + mobil (V1 sonrası açık işler)
- Mobil: gerçek cihazda test; mağaza sürümü için HTTPS zorunlu (şu an yerel ağda HTTP); push bildirimi; HEIC dönüştürme; PDF yükleme.
- Masaüstü: kurulum paketi (installer) ve imzalama.
- Mobil kuyruk: yüklenen yerel kopya "Çıkar" ile silinir (sunucu kaydına dokunmaz); saklama kararı netleşince gözden geçirilecek.
