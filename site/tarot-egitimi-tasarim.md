# Tarot Eğitimi sayfası: Udemy tarzı yenileme (TASLAK)

Durum: mevcut site henüz incelenemedi (ortam ağı kapalı). Altyapı, içerik, fiyat ve ödeme yöntemi **bilinmiyor**; aşağıda varsayılan hiçbir değer yok.

## 1. Sayfa iskeleti
1. Hero: başlık, alt başlık (≤120 karakter), eğitmen, 2 dk'yı geçmeyen tanıtım videosu
2. Satın alma kartı: masaüstünde sağda sabit, mobilde altta sabit çubuk
3. "Ne öğreneceksin" (4–8 madde)
4. Müfredat akordeonu: bölüm, ders, süre; ücretsiz önizleme dersleri (toplam ≥10 dk)
5. Gereksinimler, kimler için
6. Eğitmen
7. Yorumlar: yalnız gerçek ve izinli
8. SSS, iade/cayma, KVKK, mesafeli satış sözleşmesi

Yasak: sahte sayaç, sahte öğrenci sayısı veya yorum, gelir/kehanet garantisi, resmi yeterlilik izlenimi veren "sertifika".

## 2. Algoritma
| # | Adım | Girdi | Çıktı | Başarısız olursa |
|---|------|-------|-------|------------------|
|1|Siteyi incele|URL|içerik envanteri, altyapı, ekran görüntüsü|dur, erişim veya dışa aktarım iste|
|2|Yedek al|sunucu/panel|dosya + veritabanı yedeği, geri yükleme denenmiş|canlıya dokunma|
|3|Veriyi ayır|envanter|`kurs.json` (başlık, fiyat, müfredat, yorum)|eksik alanın bölümü gizlenir, uydurulmaz|
|4|Tasarla|iskelet, marka|masaüstü + mobil taslak|onaysız ilerleme|
|5|Kodla|`kurs.json`, taslak|statik önizleme|test geçmezse yayınlanmaz|
|6|Test et|önizleme|test raporu|düzelt, tekrar test et|
|7|Taşı|onaylı sürüm|ayrı test sayfasında (noindex) canlı altyapı denemesi|eski sayfa kalır|
|8|Yayınla|onay|yeni sayfa, aynı URL|yedeğe dön|
|9|İzle|hata ve satış kayıtları|24–72 saat raporu|geri al|

## 3. Hata kataloğu
| Sınıf | Hata | Önlem | Test |
|---|---|---|---|
|Veri|fiyat/ders eksik veya yanlış|şema doğrulama; fiyat yoksa satın alma düğmesi kapalı|eksik alanlı `kurs.json`|
|Ağ|video/font/görsel yüklenmez|kapak görseli, sistem fontu yedeği; metin JS'siz okunur|kaynakları engelle, JS kapat|
|Limit/ban|video veya ödeme sağlayıcı sınırı|tıklayınca yükle; hata mesajı + iletişim kanalı|sağlayıcıyı engelle|
|Saat|kampanya bitişi yanlış saat diliminde|süre kararı sunucuda, Europe/Istanbul; süresi geçen indirim gösterilmez|sınır anı testi|
|Ayar|test adresi/anahtarı canlıda, noindex unutulur|yayın kontrol listesi|yayın sonrası otomatik tarama|
|Sırlar|API anahtarı koda girer|anahtar yalnız sunucuda|depoda gizli anahtar taraması|
|Yeniden başlatma|yarım yayın, önbellek eski sayfayı sunar|tek adımda değiştir, önbelleği temizle|gizli pencerede sürüm kontrolü|
|Eşzamanlılık|çift tıkla çift ödeme; panelden aynı anda düzenleme|düğmeyi kilitle, sunucuda tekil sipariş no; yayında tek düzenleyici|çift tık, çift bildirim|
|Sayısal|TL biçimi, kuruş yuvarlama, yanlış indirim yüzdesi|tutar kuruş (tamsayı); yüzde hesaplanır|0, büyük tutar, küsurat|
|Test-canlı farkı|tema/eklenti CSS'i tasarımı bozar|CSS sınıflarına önek; canlı altyapıda deneme (adım 7)|gerçek telefonda kontrol|
|Kullanıcı|yanlış e-posta, geri tuşu, mobilde yanlış dokunma|alan doğrulama, onay ekranı, ≥44px düğme|form ve klavye testi|
|SEO|URL değişir, sıralama düşer|URL sabit, başlık/açıklama korunur|öncesi-sonrası karşılaştırma|
|Hukuk|eksik sözleşme/KVKK; cayma istisnası onaysız uygulanır|ayrı onay kutuları (önceden işaretli değil); metinleri hukukçu onaylar|onaysız ödeme başlamaz|

Genel kural: emin olunamayan durumda satış düğmesi kapanır, "bize yazın" gösterilir; eski sayfa geri yüklenebilir kalır.

## 4. Kaynaklar
- Udemy kurs sayfası rehberi: https://support.udemy.com/hc/articles/229233007-Course-Landing-Page-Rules-and-Guidelines
- Udemy başlık kontrol listesi: https://teach.udemy.com/clp-checklist-1-titles-subtitles-and-overall-tips/
- Udemy tanıtım videosu: https://teach.udemy.com/publishing/promo-video/
- Mesafeli Sözleşmeler Yönetmeliği (md. 15, güncel metin kontrol edilmeli): https://www.lexpera.com.tr/mevzuat/yonetmelikler/mesafeli-sozlesmeler-yonetmeligi

Sabit satın alma kartı için arama kaynağı çıkmadı; yaygın kalıba dayanan tasarım tercihidir.
