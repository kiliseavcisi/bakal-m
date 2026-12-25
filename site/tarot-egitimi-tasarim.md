# Tarot Eğitimi sayfası: Udemy tarzı yenileme (TASLAK)

Durum: site incelendi (24.12.2026). Canlı siteye dokunulmadı; `tarot-egitimi/index.html` yalnız önizlemedir.

## 0. Mevcut durum (bulgular)
- Altyapı: WordPress, tema Prophet, Elementor, Tutor LMS, WooCommerce, LiteSpeed önbellek.
- `/tarot-egitimi/` kurs sayfasına bağlanmıyor; "SATIN AL" kitaba gidiyor; fiyat yok, kayıt telefonla.
- Kurs `/courses/profesyonel-klasik-tarot-egitimi-pirlanta-sinifi-2026/`: 5.500 ₺ (üstü çizili 7.500 ₺), 8 ders, 13 video.
- Kurs sayfasında yazar "admin" da görünüyor, eğitmen fotoğrafı kırık, yorum yok. `/courses/` fiyatı giriş arkasında saklıyor.
- Tutarsızlık: tanıtım sayfası "Astroloji Tabanlı", kurs "Klasik"; kursta 35 saat yazıyor, video toplamı daha az.

### Kullanıcıdan onay/bilgi bekleyenler
1. `/tarot-egitimi/` ile satılan kurs aynı mı (Klasik / Astroloji tabanlı)?
2. 7.500 ₺ son 30 günün gerçek en düşük fiyatı mı? Onaylanana kadar gösterilmez (Fiyat Etiketi Yönetmeliği; güncel metin kontrol edilmeli).
3. "Uluslararası geçerli", "%100 garanti", "dünyada ilk", "ISO 9001" ifadelerinin belgesi var mı? Belge yoksa kullanılmaz.
4. Tanıtım videosu ve izinli öğrenci yorumları.

### Önizleme kararları
- İçerik `tarot-egitimi/kurs.json` dosyasında; `build.py` sayfayı üretir, fiyat/bağlantı hatalıysa satın alma düğmesi kapanır.
- Satın alma düğmesi mevcut Tutor/WooCommerce kurs sayfasına gider; ödeme akışı değişmez.
- Testler: `python3 test_build.py`. Tarayıcı kontrolü (taşma, JS kapalı, düğme boyutu) elle çalıştırıldı.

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

## 5. Sürüm 2 tasarım tezi (ONAYLANDI; 1. bölümdeki iskeletin yerine geçer)
İlk sürüm için geri bildirim: "ruhu yok, sönük".
- Görsel: gece moru zemin, altın (eylem ve ders işareti), kâğıt kremi yazı; Alegreya SC / Alegreya Sans (yerel dosya); keskin köşeli düğme, kart köşeli görseller. 1909 Rider-Waite kartları (Wikimedia Commons, kamu malı; yayın öncesi lisans sayfası kontrol edilir). Logo korunur.
- İlk ekran: üç gerçek kart, Türkçe adı ve işlendiği ders.
- Hareket: kartlar açılışta bir kez sırayla döner (0,8 sn, 0,26 sn arayla); üzerine gelince yükselir; sürekli dönen animasyon yok; "hareketi azalt" ayarında kartlar açık ve sabit.
- Sayfanın devamı: her ders kendi kartlarıyla (Delinin yolculuğu), satın alma düğmesi mobilde altta sabit.

| Yeni hata | Önlem | Test |
|---|---|---|
|Kart görseli yüklenmez|alt metin ve kart adı görünür|görselleri engelle|
|JS kapalı / hareket azaltılmış|dönüş yalnız CSS; son durum açık kart|JS kapalı, reduced-motion|
|Görsel sunucusu sınırı (429, yaşandı)|görseller depoda tutulur, dış bağlantı yok|sayfada dış istek taraması|

Sayfa sırası: sabit üst çubuk (satın al) → kart vitrini → Delinin yolculuğu (8 ders, kartlarıyla) → kazanımlar → eğitmen ve sertifika → fiyat → SSS. Mobilde satın alma çubuğu altta.

Veri: `kurs.json` içinde `vitrin` ve `ders_kartlari`. Testler: görsel/font dosyaları depoda, dış kaynaktan yükleme yok, ders-kart sayısı uyumlu, hareket azaltma kuralı var.

## 6. Sürüm 3: menü ve alt sayfalar (`site/yeni-site/`)
Menü (canlı sitedeki yapı): Anasayfa · Eğitimler (Tarot, Astroloji) · Danışmanlık (6 sayfa) · Blog · Hakkımızda · İletişim · Giriş (canlı siteye).

### Algoritma
| # | Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|---|
|1|`cek.py`: içeriği çek|canlı sayfalar, son 12 blog yazısı|`icerik/*.json`, küçültülmüş görseller|429/ağ: bekle, tekrar dene; olmazsa dur, eski dosyalar kalır|
|2|Temizle|ham HTML|yalnız izinli etiketler; iddia içeren paragraf atılır|boş sayfa üretilmez, hata ver|
|3|`build.py`: sayfaları üret|json + şablon|HTML dosyaları|hata varsa dosya yazılmaz|
|4|Test|HTML|rapor|yayınlanmaz|

### Ek hata kataloğu
| Hata | Önlem | Test |
|---|---|---|
|Kırık iç bağlantı|menü tek listeden üretilir|tüm yerel `href` dosyaları var mı|
|Blog içeriğinde betik/bozuk HTML|etiket beyaz listesi|`script`, `on*`, `javascript:` taraması|
|Menü JS'siz açılmaz|`details` öğesi|JS kapalı tarayıcı|
|Eski blog tarihi güncel sanılır|her yazıda tarih|tarih alanı kontrolü|
|Bozuk iletişim formu (canlıda var)|form yok; telefon ve e-posta|sayfada `form` yok|
|Yayında URL değişir|canlıdaki adlar korunur|yayın öncesi yönlendirme listesi|

## 7. WordPress'siz yayın (KARAR BEKLİYOR)
Kullanıcı kararı: WordPress istenmiyor. WordPress, Tutor LMS ve WooCommerce'in yaptığı işler başka yere taşınmalı.

Öneri: statik sayfalar (mevcut `yeni-site/`) + Supabase (üyelik, kurs erişimi, sipariş) + ödeme sağlayıcısının barındırdığı ödeme sayfası + korumalı video servisi. Seçim yapılmadan kod yazılmaz.

### Algoritma (üyelikli satış seçilirse)
| # | Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|---|
|1|WordPress tam yedeği|dosya + veritabanı|doğrulanmış yedek|ilerlenmez|
|2|Dışa aktar|öğrenci, sipariş, yazı, video|tablolar|sayılar tutmazsa dur|
|3|Ödeme sağlayıcısı onayı|faaliyet: eğitim + danışmanlık|yazılı onay|satış "bizi arayın" kalır|
|4|Üyelik ve erişim|e-posta|hesap, satır düzeyi yetki|erişim kapalı|
|5|Ödeme bildirimi|imzalı bildirim|tek sipariş, erişim açılır|imza/tutar yanlışsa erişim yok|
|6|Taşıma testi|test ortamı|rapor|alan adı yönlendirilmez|
|7|Alan adını yönlendir|DNS + 301 listesi|yeni site|DNS eskiye döner; WordPress 30 gün saklanır|

### Ek hata kataloğu
| Sınıf | Hata | Önlem | Test |
|---|---|---|---|
|Veri|mevcut öğrenci erişimini kaybeder|sayı ve örnek karşılaştırma; parola sıfırlama daveti|taşınan hesapla giriş|
|Ağ/yeniden|ödeme bildirimi kaybolur veya iki kez gelir|sipariş no tekil, sağlayıcıdan durum sorgusu|aynı bildirimi iki kez gönder|
|Sırlar|ödeme/veritabanı anahtarı sayfaya girer|yalnız sunucu fonksiyonunda|paket taraması|
|Yetki|ödemeyen videoyu izler|satır düzeyi güvenlik, süreli video bağlantısı|yetkisiz istek|
|Saat|1 yıllık erişim yanlış biter|bitiş sunucu saatiyle (UTC)|sınır anı|
|Limit/ban|sağlayıcı tarot/astrolojiyi reddeder veya hesabı durdurur|başvuruda faaliyeti açık yaz, yazılı onay|onaysız canlıya geçme|
|SEO|eski adresler 404|301 listesi (165 yazı)|tüm eski URL taraması|
|Kullanıcı|e-posta yanlış, erişim gelmez|doğrulama, elle erişim açma yolu|yanlış e-posta senaryosu|

## 8. Sürüm 4 anasayfa: "Üç kart çek"
Geri bildirim: anasayfa merak uyandırmıyor. Anasayfa etkileşimli olur; fal/kehanet iddiası yok, her kart bir düşünme sorusu verir (metinler eğitmen onayı bekler).

| # | Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|---|
|1|Sayfa açılır|22 kart verisi|kapalı deste, "bir soru tut"|JS yoksa: eğitim ve danışmanlık bağlantıları|
|2|Kart seçilir (3 kez)|dokunma/klavye|rastgele, tekrarsız kart; ad + soru|GSAP yoksa hareketsiz açılır|
|3|Üçü açılır|-|eğitim ve danışmanlık çağrısı, "yeniden karıştır"|-|

| Hata | Önlem | Test |
|---|---|---|
|Çift dokunma aynı yuvayı iki kez doldurur|kart hemen devre dışı|hızlı çift tık|
|Aynı kart iki kez çıkar|desteden çıkarılır|tekrarlı tarayıcı denemesi|
|Kart görseli yüklenmez|ad ve soru metin olarak kalır|görsel engelle|
|Hareket azaltma|süre 0|reduced-motion|
|Ziyaretçi bunu kehanet sanır|açık not: "Bu bir kehanet değil"|metin testi|
|Kitaplık dış sunucudan gelmez|GSAP depoda|dış istek taraması|

## 9. Yayına hazır sürüm (WordPress kapanacak varsayımıyla)
| # | Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|---|
|1|`cek.py`: tüm yazılar + KVKK + gizlilik|WP API|json, görseller|görsel inmezse yazı görselsiz; sayı tutmazsa hata ver|
|2|`build.py` (önizleme)|json|kök klasör, noindex|yazma yok|
|3|`build.py --yayin`|json|`dist/`: canonical, sitemap, robots, 404, `_redirects`|yazma yok|
|4|Test + erişilebilirlik (axe)|HTML|rapor|yayınlanmaz|
|5|Bağımsız eleştiri, düzeltme, yeniden test|ekran + kod|liste|-|

| Hata | Önlem | Test |
|---|---|---|
|WordPress kapanınca satış, giriş, KVKK bağlantıları kırılır|yayın modunda WP bağlantısı yok; kayıt telefonla; KVKK/gizlilik kendi sayfamız|`dist/` içinde wp-login ve /courses/ taraması|
|Eski adresler 404 (SEO)|her yazı ve sayfa için 301|her eski yol `_redirects` içinde|
|Yazı adresinde beklenmeyen karakter|dosya adı temizlenir, çakışma hata|tekillik testi|
|Önizleme arama motoruna girer / yayın noindex kalır|mod ayrımı|iki modda da test|
|Erişilebilirlik ihlali|axe-core taraması|ciddi ihlal sıfır|

### 9.1 Bağımsız eleştiri sonrası eklenen hatalar
| Hata | Önlem | Test |
|---|---|---|
|Görselde kişi adı okunuyor|opak maske|göz kontrolü (otomatik test yok)|
|Riskli öngörü/sağlık yazısı yayınlanır|`icerik/beklet.json`: yayında yok, eski adres bloga; listede olmayan ad hata|`test_bekletilen...`|
|Olmayan form/hesaplayıcı vaadi|cümle çıkarılır|`test_uyari_ve_olmayan_vaat`|
|İçerik kesin öngörü/tavsiye sanılır|her yazı ve danışmanlıkta uyarı|aynı|
|Tekrarlanan paragraf, aynı meta açıklaması, başlık seviyesi atlaması|ayıklama|3 test|
|Mobilde yana kayma|`overflow-x:clip`|tarayıcı: 320/360/390|

Sahibinden beklenenler: ücretler; WhatsApp; portre; KVKK/çerez metninin siteyle uyumu (sitede izleme yok); iade-cayma metni; sertifika üzerindeki "International/ISO" ifadesi; bekletilen 6 yazı; 22 kart sorusu.
