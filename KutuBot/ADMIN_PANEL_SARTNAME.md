# KutuBot: Bot ve Yönetim Paneli, Sıfırdan Yazım Şartnamesi

Bu belge iki parçadan oluşur: **(A) Yönetim paneli** (bölüm 1 ile 9) ve **(B) Botun kendisinin eksiksiz tarifi** (bölüm 10). Botu ve paneli sıfırdan yazacaksın. Bölüm 10, botun tek doğruluk kaynağıdır.

## 1. Amaç

KutuBot, Binance Futures'ta mum formasyonlarına dayalı sinyal üreten ve isteğe bağlı emir veren bir bottur. Elimde Python ile yazılmış çalışan bir çekirdek var (tarama, sinyal, Telegram bildirimi, Binance emir istemcisi). Senden istediğim, bu çekirdeğin üstüne bir **yönetim paneli (admin panel)** yapman. Panelden şunları yönetebileceğim:

- Binance hesabı (cüzdan) bağlama
- Telegram ayarları
- Aboneler ve abonelik süreleri
- Bot ayarları ve çalıştırma
- Sinyaller, işlemler, raporlar ve kayıtlar

Panel web tabanlı olacak ve telefondan da rahat kullanılacak. Mevcut Python çekirdeğini bozmadan, onunla bir API üzerinden konuşacak.

## 2. Mevcut çekirdek (sadece referans)

Bot sıfırdan yazılacak; aşağıdaki mevcut Python kodu yalnızca **referanstır** (davranışı bölüm 10'daki tarifle aynı olmalı). Yeni botun ayar adları ve varsayılanları bölüm 10.14'teki tabloyla birebir uyumlu olsun.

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
- Bölüm 10'daki kural ve filtre mantığını kendi kafana göre değiştirme. Belirsiz bir nokta olursa varsayım yapıp işaretle ve bana sor.

---

## 10. BOT TARİFİ (sıfırdan yazılacak, tek doğruluk kaynağı)

### 10.1 Genel akış

Bot Binance USDT-M Futures piyasasında, hacme göre ilk N coini tarar. Her coin ve her "kutu zaman dilimi" için:

1. Kutu zaman diliminde (örn. 1h) 4 mumluk **Dürbün** veya **At nalı** formasyonu bulunur.
2. Formasyonun gövdelerinden bir **kutu** çizilir.
3. Fiyatın kutuya **testi** beklenir (orta mumların gövdesine girmesi).
4. Test başladıktan sonra, **onay zaman diliminde** (örn. 15m) formasyon yönünde **CHoCH** (karakter değişimi) aranır.
5. CHoCH mumunun **hacmi** ve diğer filtreler geçerse, hareketin **Fib 0,618** seviyesinde bir **limit giriş** hesaplanır, stop belirlenir, risk ve kaldıraç hesaplanır.
6. Sonuç, moda göre: sadece Telegram sinyali / sanal işlem / gerçek emir.

Her tarama aynı kodla geriye dönük (geri test) ve canlı çalışır. Aynı fonksiyonlar iki yerde kullanılır, **canlı ile geri test arasında kural farkı olamaz**.

### 10.2 Veri

- Kaynak: Binance Futures `/fapi/v1/klines` (yedek: spot `/api/v3/klines`). Mum alanları: açılış zamanı, açılış, yüksek, düşük, kapanış, hacim, kapanış zamanı, taker alış hacmi.
- **Sadece kapanmış mumlar kullanılır.** Kapanış zamanı şu andan büyük olan mum asla işlenmez.
- Mum önbelleği: ilk seferde 200 (kutu TF), 1000 (onay TF), 300 (coin 4h), 500 (BTC 4h) mum çekilir; sonraki taramalarda sadece yeni mumlar çekilip eklenir.
- Futures erişilemezse spot veriye düş; spot modunda gerçek emir verilmez (sinyal serbest).

### 10.3 Zaman dilimi eşlemesi

| Kutu TF | Onay (CHoCH) TF | Test geçerlilik penceresi |
|---|---|---|
| 15m | 5m | 12 saat |
| 1h | 15m | 48 saat |
| 4h | 1h | 168 saat |
| 1d | 1h | 504 saat |
| 1w | 1d | 2160 saat |

Pencere, formasyonun kapandığı andan itibaren sayılır. Süre dolarsa kurulum **EXPIRED**, bir daha açılmaz.

### 10.4 Mum tanımları

- Yeşil: kapanış > açılış. Kırmızı: kapanış < açılış. Gövde: |kapanış − açılış|. Gövde üstü = max(açılış, kapanış), gövde altı = min.
- **Doji yasağı** (varsayılan açık): gövde / (yüksek − düşük) < 0,15 olan mum geçersiz sayılır. Ayardan kapatılabilir.
- Mum boyu (uzunluk) formasyon için **önemsizdir**; sadece renk ve gövde ilişkisi önemlidir. İğneler gövde kurallarında yok sayılır.

### 10.5 Dürbün formasyonu (4 ardışık kapanmış mum: 1, 2, 3, 4)

- **Yükseliş (sadece long):** 1 kırmızı, 2 kırmızı, 3 yeşil, 4 yeşil.
- **Düşüş (sadece short):** 1 yeşil, 2 yeşil, 3 kırmızı, 4 kırmızı.
- **Gövde ihlali kuralı:**
  - Dış gövde aralığı: üst = max(gövde_üst(1), gövde_üst(4)), alt = min(gövde_alt(1), gövde_alt(4)).
  - İç gövde aralığı: üst = max(gövde_üst(2), gövde_üst(3)), alt = min(gövde_alt(2), gövde_alt(3)).
  - **Yükselişte** iç üst ≤ dış üst × (1 + tol): 2. ve 3. mum yukarı doğru ihlal edemez. Aşağı doğru taşma serbesttir.
  - **Düşüşte** iç alt ≥ dış alt × (1 − tol): aşağı doğru ihlal edemez. Yukarı doğru taşma serbesttir.
  - tol = 0,0005 (%0,05). İsteğe bağlı mod: iki yönde de ihlal yasağı.
- İtki kalitesi (opsiyonel, varsayılan kapalı): dönüş tarafındaki iki mumun gövde toplamı ≥ k × ilk iki mumun gövde toplamı.

### 10.6 At nalı formasyonu (4 ardışık kapanmış mum)

- **Yükseliş (long):** kırmızı, yeşil, kırmızı, yeşil. **Düşüş (short):** yeşil, kırmızı, yeşil, kırmızı. Mumlar birbirine zıt renkte olmalı. 3 veya 5 mumlu yapı At nalı değildir.
- **Kural:** 4. mumun gövdesi 3. mumun gövdesini yutar (gövde_üst(4) ≥ gövde_üst(3) ve gövde_alt(4) ≤ gövde_alt(3)). Ayarla kapatılabilir.
- **Kalite unsurları (kural değil, varsayılan kapalı):** (a) 1. ve 4. mumun gövdesi 2. ve 3.'ten büyük, (b) 4. mumun gövdesi 1.'den büyük. Açılırsa filtre olarak çalışır.
- İğneler yok sayılır. 2. ve 3. mumun boyu önemsizdir.

### 10.7 Kutu

- Kutu 4 mumun **gövdelerinden** kurulur: üst = en yüksek gövde ucu, alt = en düşük gövde ucu (opsiyon: iğnelerden).
- Kutu yüksekliği (üst − alt) / alt, **%0,3 ile %12** arasında olmalı. Dışındakiler elenir.
- Yön kilidi: yükseliş formasyonunun kutusunda sadece long, düşüş kutusunda sadece short aranır. Kutu kırılınca ters yöne dönüş (flip) yoktur.
- **İptal:** Fiyat kutunun uzak kenarının ötesinde **kapanırsa** (long'da kutu altı, short'ta kutu üstü) kurulum iptal olur, bir daha açılmaz.
- Stop referansı için formasyonun 4 mumunun en uç iğneleri (en düşük low / en yüksek high) saklanır.

### 10.8 Test (kutuya geri dönüş)

Formasyon kapandıktan sonraki **onay TF mumları** sırayla taranır:

- **Test modu `middle` (varsayılan):** Bir mumun [düşük, yüksek] aralığı, **2. veya 3. mumun gövde aralığı** ([gövde_alt, gövde_üst]) ile kesişirse test gerçekleşmiş sayılır (hangisi olduğu önemsiz).
- **Test modu `box`:** Mum kutuyla kesişirse test sayılır.
- Test olmadan geçen süre pencereyi (10.3) aşarsa veya fiyat uzak kenarda kapanırsa kurulum biter.
- Test mumuyla birlikte **"kutu içi" faz** başlar; bu mumdan itibaren onay TF mumları `seen` listesine eklenir.

### 10.9 CHoCH (karakter değişimi)

Kutu içi fazda, her yeni onay mumu için:

1. **Aşırı uç (extreme)** güncellenir: long'da `seen` içindeki en düşük low (ve indeksi), short'ta en yüksek high.
2. **Swing noktası:** `swing_lookback = 2` ile, `seen` içinde aşırı uçtan **önceki** son swing bulunur. Swing high: high değeri, soldaki ve sağdaki 2'şer mumun high'ından **kesinlikle** büyük olan mum. Swing low: simetrik. Long için aranan: aşırı uçtan önceki son **swing high**. Short için son **swing low**.
3. **CHoCH:** Long'da bu mumun **kapanışı > swing high**, short'ta **kapanışı < swing low**. Sadece kapanış sayılır, iğne ile geçmek yetmez.
4. Swing bulunamazsa CHoCH yoktur.
5. CHoCH gelmeden fiyat uzak kenarda kapanırsa kurulum iptaldir.
6. **Canlı tarama:** Sadece son taramadan beri kapanan mumlarda oluşan CHoCH sinyal sayılır (iki taramanın arası kadar geriye bak). Daha eski CHoCH "eski sinyal" sayılıp atılır. Her kurulum için sinyal bir kez gider; kimlik: `sembol-kutuTF-CHoCH mumunun açılış zamanı`.

### 10.10 Giriş (Fib 0,618)

- **Long:** hareket düşüğü = aşırı uç low, hareket yükseği = CHoCH mumunun high'ı. Giriş = yüksek − 0,618 × (yüksek − düşük).
- **Short:** hareket yükseği = aşırı uç high, hareket düşüğü = CHoCH mumunun low'u. Giriş = düşük + 0,618 × (yüksek − düşük).
- Giriş **limit emirdir**; fiyat girişe geri gelince dolar (long'da bir mumun low'u ≤ giriş, short'ta high ≥ giriş).
- **Emir ömrü (TTL):** max(6 saat, 24 × onay TF süresi). Dolmazsa iptal.
- **1R iptali:** Dolmadan fiyat lehe yönde 1R uzaklaşırsa (long'da high ≥ giriş + R) emir iptal edilir.

### 10.11 Filtreler (hepsi ayarla açılıp kapanır; biri geçmezse işlem yok)

1. **BTC rejimi:** BTC 4h kapanışı > EMA200 ise sadece long, değilse sadece short.
2. **BTC çöküşü:** (EMA200 − BTC kapanış) / EMA200 > %15 ise işlem yok.
3. **Coin EMA50 (4h):** Long için fiyat > EMA50 ve EMA50 yükseliyor (5 bar önceye göre). Short için tersi.
4. **Hacim (kırılım hacmi):** CHoCH mumunun hacmi ≥ 1,5 × önceki 96 onay mumunun ortalama hacmi.
5. **Taker dengesi:** Son 24 saatte taker alış hacmi / toplam hacim; long için > 0,5, short için < 0,5. Veri yoksa politika: reddet.
6. **Funding (varsayılan kapalı):** |funding| > %0,15 ve kalabalık taraf bizim yönümüzse reddet.
Sadece **CHoCH anında bilinen** veri kullanılır (gelecek verisi sızdırılmaz).

### 10.12 Stop, boyut, kaldıraç

- **Ham stop:** long'da formasyonun en düşük low'unun %0,1 altı; short'ta en yüksek high'ın %0,1 üstü.
- **Mesafe** d = |giriş − ham stop|. d = max(d, 1,2 × ATR(14, onay TF)). d = max(d, giriş × %1). d / giriş > %6 ise **işlem atlanır**. Stop = giriş ∓ d. **R = d**.
- **Miktar** = (bakiye × risk yüzdesi) / R. Risk yüzdesi varsayılan %1, sert tavan %2.
- **Kaldıraç** = min(max(nominal / bakiye, 1), 10). **Likidasyon güvenliği:** likidasyon mesafesi = 1/kaldıraç − 0,005; stop mesafesi (R/giriş) × 2 bu değerden küçük olmalı, değilse işlem atlanır.
- Borsa filtreleri: miktar adım (LOT_SIZE) ve fiyat tik (PRICE_FILTER) değerine aşağı yuvarlanır; min miktar ve min notional altındaysa emir verilmez.

### 10.13 Çıkış (canlı ve geri test aynı sınıfı kullanır)

Her kapanmış onay mumunda şu sırayla işlenir (kötümser sıra):
1. **Stop vuruldu mu:** long'da mum low ≤ stop (short'ta high ≥ stop) ise stop fiyatından kapat. Sebep: başlangıç stopuysa `stop`, taşınmışsa `iz_suren_stop`.
2. **Kademeli TP (varsayılan kapalı):** TP1 = 1,5R (%40 kapat), TP2 = 3R (%30 kapat), kalan koşucu. TP sonrası stop girişe + 0,05R çekilir.
3. **Zaman stopu:** 10 günden uzun süren işlem piyasadan kapanır (`zaman_asimi`).
4. **İz süren stop (hibrit):** Tetik, mum kapanışı. `max_r` = görülen en iyi kapanışın R cinsinden değeri.
   - **R adımı:** kilit = floor(max_r / 1) − 1; kilit ≥ 0 ise stop adayı = giriş ± kilit × R.
   - **Chandelier:** max_r ≥ 1 ise aday = kapanış ∓ 3 × ATR.
   - Hibrit: iki adaydan **sıkı olanı** seçilir. Stop sadece **lehe** yönde hareket eder (long'da yukarı, short'ta aşağı).
5. **Gerçekleşen R:** her kapanış payı × (çıkış − giriş) / R toplamı (short'ta ters), eksi maliyet: (2 × komisyon 5 bps + kayma 3 bps) / 10000 × giriş / R, eksi funding (8 saatte 1 bps) × tutulan 8 saatlik dilim sayısı.

### 10.14 Varsayılan ayarlar (anahtar = varsayılan)

| Ayar | Varsayılan |
|---|---|
| KUTU_TF listesi | 15m, 1h, 4h, 1d, 1w |
| Tarama aralığı | 5 dk |
| Coin sayısı (hacme göre) | 150 |
| Mod | sadece sinyal |
| Test modu | middle |
| Giriş Fib | 0,618 |
| Hacim çarpanı / bakış | 1,5 / 96 mum |
| Doji oranı | 0,15 |
| Gövde toleransı | 0,0005 |
| Swing bakışı | 2 |
| Kutu yüksekliği | %0,3 ile %12 |
| Stop tabanı / tavanı | %1 / %6 |
| ATR dönemi / çarpanı | 14 / 1,2 |
| Stop iğne tamponu | %0,1 |
| İz süren stop modu | hibrit |
| R adımı / chandelier çarpanı | 1,0 / 3,0 |
| Maks. tutma | 10 gün |
| İşlem başı risk | %1 (tavan %2) |
| En çok açık işlem / bekleyen emir / aynı yön | 5 / 10 / 4 |
| Günlük zarar freni | −3R (yeni işlem durur) |
| Drawdown kısıcı | −6R'de risk × 0,5 |
| Maks. kaldıraç / likidasyon tamponu | 10x / 2,0 |
| Komisyon / kayma / funding | 5 / 3 / 1 bps |

### 10.15 Çalışma modları ve bildirimler

- **Sadece sinyal:** İşlem açılmaz. CHoCH ve filtreler geçince Telegram'a sinyal gider: coin, yön, formasyon ve kutu TF → CHoCH TF, giriş (Fib 0,618), stop, 1R yüzdesi, 1,5R ve 3R hedefleri, hacim oranı, taker, uyarı ("limit emir, yatırım tavsiyesi değildir").
- **Sanal işlem:** Emirler ve pozisyonlar veritabanında simüle edilir (doluş mum verisiyle), Telegram'a emir, açılış, stop taşıma, kapanış ve günlük özet gider.
- **Gerçek işlem:** Binance Futures'a imzalı (HMAC-SHA256) emir. Akış: izole marj ve kaldıraç ayarla, LIMIT giriş emri, dolunca `STOP_MARKET` (closePosition, mark price) koy; **stop konamazsa pozisyonu hemen piyasadan kapat ve uyar**. Stop taşırken önce yeni stopu koy, sonra eskisini iptal et. Çıkış koşulunda stopu iptal edip piyasadan kapat. Borsada stop vurduysa kaydı kapat. Varsayılan Testnet.
- Bot başlayınca ve durunca tüm alıcılara mesaj gider. Aynı hata saatte bir kez bildirilir. Her gün 21:00'de (TR saati) günlük özet gider.

### 10.16 Geri test ve eşitlik

- Geriye dönük çalışma, canlı koddaki fonksiyonları kullanır. Her formasyon için kurulum baştan oynatılır, filtreler o anki bilgiyle hesaplanır.
- Rapor: işlem sayısı, kazanç oranı, ortalama R, toplam R, profit factor, en büyük düşüş (R), en uzun kayıp serisi; yıl, çeyrek, yön, kutu TF, onay TF, formasyon, coin ve çıkış nedenine göre döküm.
- Geri test, **gelecek verisi sızdırmamalı** (lookahead yok): bir mumda karar verirken sadece o mumun kapanışına kadar olan veri kullanılır.

### 10.17 Zorunlu birim testleri

1. Geçerli Dürbün (K,K,Y,Y) kabul edilir; yükselişte iç gövde yukarı taşarsa reddedilir; aşağı taşma kabul edilir.
2. Düşüş Dürbün'de aşağı taşma reddedilir; yukarı taşma kabul edilir.
3. At nalı: K,Y,K,Y ve Y,K,Y,K kabul; 4. mum 3.'yü yutmuyorsa reddedilir; 2. ve 3. mum 1. ve 4.'ten uzun olsa da (yutma varsa) kabul edilir.
4. Test modu `middle`: fiyat sadece kutu kenarına dokunup orta mum gövdesine girmezse test sayılmaz.
5. CHoCH: iğne swing'i aşar ama kapanış aşmazsa CHoCH yok; kapanış aşarsa var.
6. Fib girişi: long ve short için elle hesaplanmış örnekle eşleşir.
7. Hacim filtresi: ortalamanın 1,4 katı reddedilir, 1,6 katı kabul edilir.
8. Stop mesafesi %6'yı aşarsa işlem atlanır; likidasyon güvenliği sağlanmazsa atlanır.
9. Çıkış: aynı mumda hem stop hem hedef görülürse **stop** kazanır; stop asla gevşemez.
10. Tarama iki kez çalışırsa aynı sinyal iki kez gönderilmez.
11. Kapanmamış mum hiçbir zaman işlenmez.
12. Gerçek emir akışı için taklit borsa testi: giriş, dolum, stop, stop taşıma, kapatma, stop konamazsa kapatma.

### 10.18 Sık yapılan hatalar (kaçın)

- Kapanmamış mumu işlemek ve gelecek verisi sızdırmak.
- Swing tespitinde eşit high/low değerlerini swing saymak (karşılaştırma **kesin** büyük/küçük olmalı).
- Onay TF süresine göre değişmesi gereken sürelerde (taker 24 saat, emir ömrü) sabit mum sayısı kullanmak.
- Tarama süresi aralığı aştığında aradaki mumları kaçırmak.
- API anahtarını, token'ı veya secret'ı kayıtlara yazmak.
