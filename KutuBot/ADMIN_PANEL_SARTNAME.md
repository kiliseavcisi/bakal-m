# KutuBot Yönetim Paneli: Ürün ve Teknik Şartname

## 1. Amaç

KutuBot, Binance Futures'ta mum formasyonlarına dayalı sinyal üreten ve isteğe bağlı emir veren bir bottur. Elimde Python ile yazılmış çalışan bir çekirdek var (tarama, sinyal, Telegram bildirimi, Binance emir istemcisi). Senden istediğim, bu çekirdeğin üstüne bir **yönetim paneli (admin panel)** yapman. Panelden şunları yönetebileceğim:

- Binance hesabı (cüzdan) bağlama
- Telegram ayarları
- Aboneler ve abonelik süreleri
- Bot ayarları ve çalıştırma
- Sinyaller, işlemler, raporlar ve kayıtlar

Panel web tabanlı olacak ve telefondan da rahat kullanılacak. Mevcut Python çekirdeğini bozmadan, onunla bir API üzerinden konuşacak.

## 2. Mevcut çekirdek (değiştirme, sadece bağlan)

- Dil ve yapı: Python 3.11+. Klasörler: `core/` (formasyon, kutu, CHoCH, giriş/stop, çıkış, risk), `data/binance.py` (veri), `live/` (tarayıcı, Telegram, durum, gerçek emir), `backtest/`, `ml/`.
- Ayarlar `.env` dosyasından okunuyor (pydantic-settings). Panel bu ayarları okuyup yazacak.
- Kalıcı veri: SQLite (`orders`, `trades`, `real_orders`, `logs`, `equity`). Çok kullanıcılı veri için PostgreSQL'e geçmeni öneririm.
- Çalışma modları: (1) sadece sinyal, (2) sanal işlem, (3) gerçek işlem (Binance Futures, varsayılan Testnet).

## 3. Strateji kuralları (panel bunları ayar olarak göstermeli)

**Dürbün formasyonu** (4 kapanmış mum):
- Yükseliş: Kırmızı, kırmızı, yeşil, yeşil. Sadece long.
- Düşüş: Yeşil, yeşil, kırmızı, kırmızı. Sadece short.
- 2. ve 3. mum, 1. ve 4. mumun gövdesini yükselişte yukarı, düşüşte aşağı ihlal edemez. İğneler sayılmaz.
- Mum boyu önemsiz. Doji yasağı opsiyonel.

**At nalı** (4 mum, iki hâli de var):
- Yükseliş: Kırmızı, yeşil, kırmızı, yeşil. Düşüş: Yeşil, kırmızı, yeşil, kırmızı.
- 4. mumun gövdesi 3. mumun gövdesini yutar (kural). İğneler yok sayılır.
- 1. ve 4. mumun 2. ve 3.'ten uzun olması ile 4. mumun 1.'den uzun olması kalite unsurudur, kural değildir (açılıp kapatılabilir).

**Kutu:** 4 mumun gövdelerinden oluşur. Yüksekliği %0,3 ile %12 arasında olmalı. Zıt yöne kırılırsa kurulum iptal olur.

**Zaman dilimi eşlemesi (formasyon → CHoCH):** 1w → 1d, 1d ve 4h → 1h, 1h → 15m, 15m → 5m.

**Test:** Fiyat, 2. veya 3. mumun gövdesine (açılış-kapanış aralığına) girer (`TEST_MODE=middle`). Alternatif: kutuya temas (`box`).

**Giriş:** Test sonrası onay zaman diliminde CHoCH (son swing seviyesinin kapanışla kırılması) ve hacimli kırılım (CHoCH mumunun hacmi son 96 mumun ortalamasının en az 1,5 katı). Giriş, CHoCH hareketinin Fib 0,618 seviyesinde limit emirdir. Sahte kırılımları elemek için BTC rejimi, EMA50, taker dengesi ve hacim filtreleri var.

**Stop:** 4 mumun en uç iğnesi ve ATR tabanı. %1 ile %6 arasında. **Çıkış:** kâr izleyen stop (R adımı, chandelier veya hibrit), isteğe bağlı kademeli TP.

## 4. Panel modülleri

### 4.1 Kimlik ve roller
- Giriş: e-posta ve şifre, **2 aşamalı doğrulama (TOTP) zorunlu**. Oturum süresi ve cihaz listesi.
- Roller: **Süper admin** (her şey), **Yönetici** (aboneler ve içerik, hassas ayarlar yok), **İzleyici** (sadece sinyal ve işlemleri görür).
- Her yönetici işlemi **denetim kaydına** yazılır (kim, ne zaman, neyi değiştirdi, IP).

### 4.2 Cüzdan / Borsa bağlama (Binance)
- API key ve secret girişi. **Secret şifrelenerek saklanır** (AES-GCM, anahtar ortam değişkeninde veya KMS'te). Ekranda bir daha tam gösterilmez, sadece son 4 hane.
- "Bağlantıyı test et": bakiye, izinler ve IP kısıtlama durumu. **Para çekme izni açıksa uyarı ver ve kaydı reddet.**
- Testnet ve canlı hesap için ayrı sekmeler. Canlıya geçmeden önce onay penceresi.
- Hesap görünümü: kullanılabilir bakiye, açık pozisyonlar, açık emirler, günlük ve toplam PnL, kaldıraç.
- **Acil durdurma (kill switch):** tek düğmeyle yeni emirleri durdurur, bekleyen emirleri iptal eder, isteğe bağlı açık pozisyonları piyasadan kapatır.
- Güvenlik sınırları: işlem başı risk tavanı (varsayılan en çok %2), günlük zarar freni (R), en çok açık işlem, tek yönde en çok işlem.

### 4.3 Telegram ayarları
- Bot token (şifreli saklanır). "Bağlan" ile token doğrulama ve bot adını gösterme.
- Alıcılar: sohbet, grup ve kanal listesi (chat id otomatik bulunur). Her alıcı için aç/kapat ve mesaj türü seçimi (sinyal, işlem, hata, günlük özet).
- Test mesajı gönderme ve bağlantı durumu göstergesi (bağlandı / bağlanmadı).
- Mesaj şablonları düzenlenebilir: sinyal, emir verildi, pozisyon açıldı, stop taşındı, kapandı, günlük özet, hata, bot başladı/durdu.
- "Bot başladı" ve "bot durdu" bildirimleri otomatik gider.
- Yetkili kullanıcılar için Telegram komutları: `/durum`, `/pozisyonlar`, `/rapor`, `/dur`, `/baslat`.
- Mesaj gönderim kuyruğu (saniyede en çok ~20-30 mesaj sınırı, 429 hatasında yeniden deneme) ve gönderim kayıtları.

### 4.4 Aboneler (abonelik yönetimi)
- Abone listesi: ad, Telegram kullanıcı adı ve chat id, e-posta, plan, başlangıç ve bitiş tarihi, durum (aktif / süresi doldu / askıda / iptal), notlar, kaynak.
- Planlar: örn. aylık, 3 aylık, yıllık. Fiyat, süre ve erişim kapsamı (sadece sinyal, sinyal + işlem raporu).
- Abone ekleme, çıkarma, uzatma, toplu işlem, CSV içe/dışa aktarma.
- **Davet akışı:** panel tek kullanımlık davet bağlantısı/kodu üretir. Abone botu açıp kodla kendini bağlar, chat id otomatik kaydedilir.
- **Süre dolunca otomatik erişim kesme:** sinyal gönderimi durur, gruptan çıkarma veya engelleme. Bitişe 3 gün ve 1 gün kala otomatik hatırlatma mesajı.
- Ödeme: ilk aşamada manuel onay (admin "ödeme geldi" der). İkinci aşamada ödeme sağlayıcı webhook'u (ör. Stripe, iyzico veya kripto ödeme) ile otomatik aktivasyon.
- Aboneye özel ayarlar: hangi zaman dilimi ve mesaj türlerini alsın, sessiz saatler.

### 4.5 Bot ayarları ve kontrolü
- Mod seçimi: sinyal / sanal / gerçek. Başlat, durdur, yeniden başlat. Durum göstergesi (çalışıyor, tarıyor 37/150, hata).
- Doğrulamalı ayar formu: kutu zaman dilimleri, coin sayısı ve kara/beyaz liste, tarama aralığı, işlem başı risk, en çok açık işlem, Fib seviyesi, hacim çarpanı, test modu, doji ve gövde toleransı, filtre aç/kapa (BTC rejimi, EMA50, taker, funding), stop ve çıkış modları, TP açık/kapalı.
- Ayar değişiklikleri **sürümlenir** (geri alınabilir) ve çalışan bota anında uygulanır ya da "yeniden başlat gerekir" uyarısı verilir.

### 4.6 Sinyal ve işlem ekranları
- **Canlı sinyal akışı:** coin, yön, formasyon, kutu ve onay zaman dilimi, giriş, stop, hedefler, hacim oranı, durum (bekliyor / doldu / iptal / süresi doldu).
- **İşlemler:** açık ve kapalı, R sonucu, çıkış nedeni, ücret ve funding dahil net PnL.
- **Grafik:** işlem detayında mum grafiği üstünde kutu, giriş, stop ve CHoCH işaretleri (TradingView Lightweight Charts).
- **Raporlar:** toplam R, kazanç oranı, profit factor, en büyük düşüş; yıl, çeyrek, coin, yön, zaman dilimi, formasyon ve çıkış nedenine göre döküm. Özel tarih aralığı, CSV/PDF dışa aktarma.
- **Geri test sayfası:** tarih aralığı, coin ve zaman dilimi seçip geri test çalıştırma ve sonucu kaydetme.

### 4.7 Kayıtlar ve uyarılar
- Sistem kayıtları (bilgi, hata, sinyal), filtrelenebilir.
- Uyarı kuralları: Binance bağlantısı koptu, tarama X dakikadır çalışmıyor, API anahtarı geçersiz, emir reddedildi, stop konamadı.
- Uyarılar panelde görünür ve admine Telegram'dan gider.

## 5. Verileri ne sıklıkla almalıyız?

| Veri | Yöntem | Sıklık |
|---|---|---|
| Mum verisi (tarama) | Binance klines, **önbellek + sadece yeni mumlar** | Tarama başına 5 dk (5 dk'lık CHoCH için); ilk çalıştırmada tam geçmiş (200 ile 1000 mum) |
| 15m/1h/4h/1d/1w mum verisi | Aynı önbellek | Mum kapanışında yeni mum, taramada kontrol |
| BTC 4h (rejim filtresi) | Önbellek | 15 dk |
| Coin evreni (hacme göre ilk N) | 24 saatlik ticker | Saatte 1 |
| Hesap bakiyesi ve pozisyonlar | REST veya **User Data Stream (WebSocket)** | Akış tercih edilir; REST ise 10 ile 15 sn |
| Açık emir durumu (dolum, iptal) | User Data Stream veya REST | Akış anlık; REST 10 sn |
| Pozisyon ve stop senkronu | REST, borsa ile bot karşılaştırması | 30 sn |
| Anlık fiyat (panel göstergesi) | WebSocket mark price veya REST | 1 ile 5 sn |
| Funding oranı | REST | 8 saatte 1 ve işlem öncesi |
| `exchangeInfo` (adım, tick, min miktar) | REST | Günde 1 |
| Telegram güncellemeleri | Webhook (tercih) veya uzun sorgu | Anlık / 1 sn |
| Abonelik süresi kontrolü | Zamanlanmış iş | Saatte 1; hatırlatma günde 1 |
| Günlük özet | Zamanlanmış iş | Her gün 21:00 (TR saati) |
| Sağlık kontrolü (heartbeat) | Bot panele nabız atar | 30 sn; 2 dk sessizlikte alarm |
| Panel ekran yenileme | WebSocket veya SSE | Canlı; yedek olarak 5 sn |
| Veritabanı yedeği | Zamanlanmış iş | Günde 1, 30 gün saklama |

**Binance istek sınırı:** İstek ağırlığı dakikada ~1200'ü geçmemeli. Önbellekli artımlı çekim (1 ile 3 mum) ağırlığı çok düşük tutar. 429 hatasında `Retry-After` süresi beklenir, gerekirse tarama yavaşlatılır. Mümkünse mum verisi için WebSocket kline akışı kullan, tarama mum kapanışında tetiklensin.

## 6. Mimari önerisi

- **Backend:** Python (FastAPI). Bot çekirdeği ayrı bir süreç (worker) olarak çalışır; panel API'si onunla veritabanı ve mesaj kuyruğu (Redis) üzerinden konuşur.
- **Veritabanı:** PostgreSQL (aboneler, planlar, ayarlar, sinyaller, işlemler, denetim kaydı, kayıtlar).
- **Frontend:** React veya Next.js, mobil uyumlu, koyu ve açık tema. Tablo, filtre, CSV dışa aktarma, grafikler.
- **Zamanlanmış işler:** abonelik kontrolü, günlük özet, yedek.
- **Dağıtım:** Docker Compose, HTTPS (Caddy veya Nginx), gizli anahtarlar ortam değişkenlerinde, ayrı test ve canlı ortam.

## 7. Güvenlik şartları (zorunlu)

- API anahtarı ve secret, Telegram token'ı ve ödeme anahtarları veritabanında **şifreli** saklanır, kayıtlara ve hata mesajlarına asla yazılmaz.
- Binance anahtarında **para çekme izni olmamalı**; panel bunu kontrol edip reddeder. Mümkünse Binance tarafında IP kısıtlaması önerilir.
- Tüm yönetici girişlerinde 2FA, giriş denemesi sınırı ve kilitleme.
- Rol bazlı yetki kontrolü hem arayüzde hem API'de uygulanır.
- Gerçek işlem varsayılan olarak **kapalı**, Testnet açık gelir. Canlıya geçiş ayrı bir onay ve uyarı ister.
- Denetim kaydı silinemez, yalnızca eklenir.
- CSRF, XSS, SQL enjeksiyonu ve hız sınırlama (rate limit) önlemleri. Hassas ekranlarda şifre yeniden isteme.
- Düzenli yedek ve geri yükleme testi.

## 8. Kabul ölçütleri

1. Admin 2FA ile giriş yapar; rollere göre sayfalar sınırlanır.
2. Binance anahtarı eklenir, "test et" bakiyeyi gösterir; para çekme izni açık bir anahtar reddedilir.
3. Telegram token girilir, chat id'ler otomatik bulunur, test mesajı gider, durum "bağlandı" görünür; bot başlayınca "çalışmaya başladı" mesajı tüm alıcılara düşer.
4. Abone eklenir, plan ve bitiş tarihi atanır; davet koduyla abone kendini bağlar; süre dolunca sinyal gelmez, bitişten önce hatırlatma gider.
5. Bot ayarları panelden değişir, sürüm geçmişinden geri alınır, çalışan bota uygulanır.
6. Sinyal ve işlem ekranları canlı güncellenir; rapor CSV olarak indirilir.
7. Kill switch bekleyen emirleri iptal eder ve (seçilirse) pozisyonları kapatır.
8. Bot 2 dakika sessiz kalırsa admine Telegram uyarısı gider.
9. Testnet'te en az bir tam işlem döngüsü (sinyal, limit emir, dolum, stop, kapanış) panelde ve Telegram'da doğru görünür.

## 9. Önemli notlar

- Çekirdek kodun **gerçek Binance hesabında canlı testi yapılmadı**. Önce Testnet'te günlerce izlenmeli.
- Yatırım tavsiyesi verilmediği, geçmiş sonuçların gelecek performans garantisi olmadığı açıkça yazılmalıdır (kayıt ve mesaj şablonlarında).
- Abonelik karşılığı sinyal paylaşmak, bulunulan ülkede lisans veya düzenleme gerektirebilir. Yayına almadan önce bir hukuk danışmanına sorulmalıdır.
- Mevcut çekirdekteki kural ve filtre mantığını değiştirme. Yeni ayarlar yalnızca mevcut `.env` anahtarları üzerinden yapılmalıdır.
