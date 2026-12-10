# KutuBot — Tam Proje Tarifi (başka bir yapay zekaya verilmek üzere)

> Bu belge, projeyi **sıfırdan** yazdırmak için yeterli olacak şekilde tüm kuralları, sayıları ve akışları içerir.
> Her kural için "NEDEN" kısa not edilmiştir. Belirsiz/kanıtlanmamış yerler **[BELİRSİZ]** ile işaretlidir —
> bunları kendiliğinden icat etme, ayar (config) olarak bırak ve raporla.
> Referans uygulama (Python): `kiliseavcisi/bakal-m` deposu, `KutuBot/` klasörü. Ayrıca bkz. `ADMIN_PANEL_SARTNAME.md`.

---

## 1. Amaç

Binance **USDT-M Vadeli (Futures)** coinlerinde mum formasyonu tabanlı bir **sinyal + (isteğe bağlı) işlem botu**:

1. Yüksek zaman diliminde (kutu TF) bir **formasyon** bulunur (Dürbün, At nalı, deneysel: Bobin).
2. Formasyonun gövdelerinden bir **kutu** çizilir.
3. Fiyat kutuya **döner ve test eder**.
4. Düşük zaman diliminde (onay TF) **CHoCH** (karakter değişimi) aranır.
5. **Hacimli** kırılım şartı (sahte/fake kırılımları elemek için) + piyasa filtreleri.
6. Giriş **Fib 0.618** seviyesine limit emirle yapılır; stop/çıkış kuralları sabittir.
7. Sonuç **Telegram**'a bildirilir (birden fazla alıcı). İsteğe bağlı: sanal işlem veya gerçek Binance işlemi.

Varsayılan mod: **sadece Telegram sinyali** (işlem yok). Gerçek işlem varsayılan **kapalı**, Binance **Testnet** varsayılan **açık**.

Ürün biçimi: Windows masaüstü uygulaması (exe) — tek pencere, kurulum gerektirmeden. Python 3.12/3.13, tkinter/ttk,
SQLite, httpx, pydantic-settings, PyInstaller (Windows'ta derlenir).

---

## 2. Zaman dilimi eşleşmesi (kutu → onay)

| Kutu TF (formasyon) | Onay TF (CHoCH aranan) |
|---|---|
| 1w | 1d |
| 1d | 1h |
| 4h | 1h |
| 1h | 15m |
| 15m | 5m |

Varsayılan taranan kutu TF'leri: `15m,1h,4h,1d,1w` (ayarlanabilir).

---

## 3. Formasyon kuralları (mum = OHLCV; **sadece KAPANMIŞ mumlar**)

Tanımlar: yeşil = kapanış > açılış, kırmızı = kapanış < açılış. Gövde = |kapanış − açılış|, gövde üstü/altı = max/min(açılış, kapanış).
**İğneler (fitiller) formasyon tespitinde yok sayılır. Mum uzunluğu önemsizdir.**

### 3.1 Sağlam mum şartı (tüm formasyonlar)
Mumun gövdesi / (high−low) ≥ `MIN_BODY_RATIO` (0.15). Doji'ye izin ayarı: `ALLOW_DOJI_IN_PATTERN=false` (true ise gövde > 0 yeterli).

### 3.2 Dürbün (tam 4 mum)
- **Yükseliş (long):** 1.mum kırmızı, 2.mum kırmızı, 3.mum yeşil, 4.mum yeşil (K‑K‑Y‑Y).
- **Düşüş (short):** Y‑Y‑K‑K (yeşil, yeşil, kırmızı, kırmızı).
- **Gövde (kırmızı çizgi) kuralı:** İç mumların (2. ve 3.) gövdeleri, dış mumların (1. ve 4.) gövde aralığını **yönsel** ihlal edemez:
  - Yükselişte: iç gövdelerin en yükseği, dış gövdelerin referans üst ucunu aşamaz (tolerans `DURBUN_BODY_TOL = 0.0005` = %0.05). Aşağı taşma serbesttir.
  - Düşüşte: iç gövdelerin en düşüğü, dış gövdelerin referans alt ucunun altına inemez. Yukarı taşma serbesttir.
  - `DURBUN_BODY_MODE = directional` (varsayılan) | `both` (iki yönde de ihlal yasak).
  - Referans ucu: `DURBUN_BODY_REF = max` (varsayılan: dış gövdelerin **yüksek** ucu / alt için düşük ucu) | `min` (daha sıkı: düşük uç). **[BELİRSİZ]** Kullanıcı hangisini istediğine karar vermedi.
- İsteğe bağlı itki şartı `DURBUN_THRUST` (varsayılan 0 = kapalı): (3.+4. gövde) ≥ x·(1.+2. gövde).

### 3.3 At nalı (Horseshoe, tam 4 mum, iki yön)
- **Yükseliş:** K‑Y‑K‑Y (kırmızı, yeşil, kırmızı, yeşil). **Düşüş:** Y‑K‑Y‑K. Renkler sırayla **zıt**.
- **Zorunlu kural:** 4. mumun gövdesi 3. mumun gövdesini **yutar** (engulf): 4.gövde üstü ≥ 3.gövde üstü VE 4.gövde altı ≤ 3.gövde altı (`HORSESHOE_ENGULF=true`).
- **Kalite bayrakları (varsayılan KAPALI, kural değil):** `HORSESHOE_STRICT` (1. ve 4. gövde, 2. ve 3.'ten büyük), `HORSESHOE_4GT1` (4. gövde > 1. gövde).
- Kaynak: TradingView "HorseShoe At Nalı" betiği + Studocu "At nalı konsepti" özeti. **[BELİRSİZ]** Mustafa (strateji sahibi) ile birebir teyit edilmedi.

### 3.4 Bobin (küme) — DENEYSEL, varsayılan KAPALI (`BOBIN_ENABLED=false`)
Kaynak (Price Action TR / TradingView "Bobbin Detector"): fiyat aynı bölgede bir yukarı bir aşağı giderek kümelenir ("yan yana dizilmiş bobinler"), karar bölgesidir; iğneler önemsizdir; çoğu zaman **hacimli güçlü bir mumla çözülür**. Kaynakta **sayısal kural yoktur**; aşağıdakiler test edilmiş varsayımlardır:
- Küme: K ardışık mum, `BOBIN_MIN=5` … `BOBIN_MAX=10` (en geniş geçerli K seçilir).
- Renk değişimi: komşu mum çiftlerinin en az `BOBIN_ALT=0.6` oranında rengi değişmeli.
- Dar bölge: küme gövde yüksekliği ≤ `BOBIN_MAX_ATR=4` × ATR(14) (küme öncesi mumlarla).
- Çıkış mumu (küme sonrası ilk mum): gövdesi ≥ `BOBIN_THRUST=1.5`× küme ortalama gövdesi; hacmi ≥ `BOBIN_VOL=1.5`× küme ortalama hacmi; kümenin gövde aralığı **dışında** ve kendi yönünde kapanış. Yön = çıkış yönü (yukarı=long, aşağı=short).
- Kutu = küme gövdeleri; `formed_at` = çıkış mumunun kapanışı; "test" tüm küme gövdelerine temas ile yapılır. Sonrası Dürbün ile aynı akış.
- 10 coin, 4h kutu, 2022→bugün spot verisiyle test: varsayılan ayar iki dönemde de artı (PF≈1.4, ort +0.18R, 66 işlem) ama komşu ayarlar tutarsız → **kanıt zayıf, kapalı**. Ayrıntı: `BOBIN_TEST.md`.

---

## 4. Kutu (box)

- Kutu = formasyondaki 4 mumun **gövde** aralığı: üst = max(gövde üstleri), alt = min(gövde altları) (`BOX_USE_WICKS=false`; true ise high/low).
- Kutu yüksekliği (üst−alt)/alt **%0.3 – %12** arasında olmalı (`BOX_MIN_HEIGHT_PCT=0.003`, `BOX_MAX_HEIGHT_PCT=0.12`); dışındaysa kutu geçersiz.
- Yön = formasyon yönü (long/short). `formed_at` = 4. mumun kapanış zamanı.
- Kutu **iptal** olur: (a) uzak kenar kapanışla kırılırsa (long için kapanış < kutu altı; short için kapanış > kutu üstü); (b) geri dönüş penceresi dolarsa.
- **Geri dönüş pencereleri:** 15m→12 saat, 1h→48 saat, 4h→168 saat, 1d→504 saat, 1w→2160 saat (`RETURN_WINDOW_*`).

---

## 5. Test (fiyat kutuya dönüş)

Kutu oluştuktan sonra, **onay TF** mumlarında:
- `TEST_MODE = middle` (varsayılan): fiyat, **2. veya 3. mumun gövdesine** (açılış–kapanış aralığı) girer (mumun high/low'u o aralıkla kesişir) — ikisinden biri yeterli.
- `TEST_MODE = box`: kutuya (üst–alt) temas yeterli.
- Test gerçekleşmeden önce uzak kenar kapanışla kırılırsa kutu iptal.

---

## 6. CHoCH (karakter değişimi) — onay TF

- Test başladıktan sonra "extreme" izlenir: long için testten sonraki **en düşük low**, short için **en yüksek high** (sürekli güncellenir).
- **Swing:** `SWING_LOOKBACK=2`: bir mumun high'ı, soluna ve sağına 2'şer mumun high'ından **kesin büyükse** swing high (swing low için tersi).
- long için referans = extreme mumundan **önceki son swing high**; short için son swing low.
- **CHoCH oluştu** = onay mumunun **kapanışı** bu seviyeyi long için **yukarı**, short için **aşağı** geçti (kapanış, fitil değil).
- Swing henüz yoksa CHoCH aranmaz.

---

## 7. Hacimli kırılım ve piyasa filtreleri (hepsi ayardan kapatılabilir)

CHoCH mumu için hepsi geçmeli; biri kalırsa kurulum **atlanır**:
1. **Hacim:** CHoCH mumunun hacmi ≥ `VOLUME_MULT=1.5` × önceki `VOLUME_LOOKBACK=96` mumun ortalama hacmi. (Sahte kırılım filtresi.)
2. **Taker dengesi:** son **24 saat** (onay TF mumlarıyla) taker alış hacmi / toplam hacim: long için > 0.5, short için < 0.5. Veri yoksa `TAKER_MISSING_POLICY=fail` (varsayılan: atla).
3. **BTC rejimi:** BTC 4h kapanışı EMA200 üstündeyse yalnız long, altındaysa yalnız short.
4. **BTC çöküşü:** BTC, EMA200'ün `BTC_CRASH_PCT=0.15` (%15)'den fazla altındaysa işlem yok.
5. **Coin EMA50 (4h):** long için fiyat > EMA50 ve EMA50 yükseliyor (`EMA_SLOPE_BARS=5` bar önceye göre); short için tersi.
6. **Funding (varsayılan kapalı):** |funding| > `FUNDING_MAX_ABS=0.0015` ve yön kalabalık tarafsa atla.

---

## 8. Giriş, stop, kaldıraç, boyut

- **Giriş (altın giriş):** Fib `FIB_ENTRY=0.618`. long için: `high − 0.618·(high − low)` ; burada low = extreme, high = CHoCH mumunun high'ı. short için: `low + 0.618·(high − low)` ; high = extreme, low = CHoCH mumunun low'u. **Limit emir**, GTC.
- **Stop:** ham = long için kutu **fitil** dibi × (1−0.001) (short için fitil tepesi × 1.001, `STOP_WICK_BUFFER=0.001`). Mesafe = max(ham mesafe, `ATR_STOP_MULT=1.2`×ATR(14), giriş×`MIN_STOP_PCT=0.01`). Mesafe/giriş > `MAX_STOP_PCT=0.06` ise **kurulum atlanır**.
- **Pozisyon boyutu:** qty = (bakiye × risk%) / |giriş − stop|. `RISK_PCT_PER_TRADE=0.01` (**sert tavan %2**; arayüz 0.02 üstünü reddeder). 50+ işlem varsa Kelly tavanı (`KELLY_CAP=0.5`, alt sınır 0.002); günlük R ≤ `DD_THROTTLE_R=-6` ise risk ×0.5.
- **Kaldıraç:** notional/bakiye, 1 ile `MAX_LEVERAGE=10` arası. **Likidasyon güvenliği:** (1/kaldıraç − `MAINT_MARGIN_RATE=0.005`) > stop% × `LIQ_BUFFER_MULT=2` değilse atla.
- **Emir ömrü (TTL):** `ENTRY_ORDER_TTL_HOURS=6`; `ENTRY_TTL_SCALE=true` iken en az 24 onay-mumu kadar. Süre dolarsa emir iptal.
- **1R uzaklaşma iptali:** emir dolmadan fiyat giriş yönünde 1R uzaklaşırsa iptal (`CANCEL_ON_1R_AWAY=true`).
- **Doluş:** long için onay mumunun low'u ≤ giriş; short için high ≥ giriş.

---

## 9. Çıkış yönetimi (aynı sınıf hem canlıda hem geri testte)

Her kapanan onay mumunda sırayla (kötümser: **önce stop**):
1. **Stop vuruldu mu** (long: low ≤ stop; short: high ≥ stop) → kapat. Sebep "stop" (ilk stop) veya "iz_süren_stop".
2. **Kademeli kâr (varsayılan kapalı, `PARTIAL_TP_ENABLED`)**: TP1=`1.5R` (%40), TP2=`3R` (%30); TP sonrası stop giriş+`BE_BUFFER_R=0.05`R'a çekilir.
3. **Zaman stopu:** `MAX_HOLD_DAYS=10` gün sonra kapanıştan kapat.
4. **Takip eden stop (`TRAIL_MODE=hybrid`):** (a) R-adımı: en çok lehe R'nin `TRAIL_STEP_R=1`'lik tam adımının bir eksiği kilitlenir; (b) Chandelier: max_R ≥ 1 olunca fiyat ∓ `CHANDELIER_MULT=3`×ATR. İkisinden **daha sıkısı** alınır; stop **sadece lehe** hareket eder. Tetik fiyatı `TRAIL_TRIGGER_MODE=close`.
5. **Maliyet (R'den düşülür):** komisyon `FEE_BPS=5` (giriş+çıkış), kayma `SLIPPAGE_BPS=3`, funding `FUNDING_BPS_PER_8H=1` × süre/8 saat.

---

## 10. Risk freni ve limitler

- Günlük zarar freni: gün içi toplam R ≤ `DAILY_LOSS_STOP_R=-3` → yeni işlem yok. **Gün sınırı Türkiye saati (UTC+3) gece yarısı.**
- `MAX_OPEN_TRADES=5`, `MAX_PENDING_ORDERS=10`, `MAX_SAME_DIRECTION=4`.
- Aynı coinde açık işlem varken yeni emir yok.
- Aynı kurulum tekrar işlenmez: `setup_id = SEMBOL-kutuTF-CHoCH_mumu_açılış_zamanı`.

---

## 11. Canlı tarama mimarisi (Binance'in bizi ENGELLEMEMESİ için)

- **Evren:** hacme göre ilk `UNIVERSE_SIZE=150` USDT perpetual (durum=TRADING). Kara liste: `NVDAB,SOXLB,SPCXB,SNDKB,MSTRB,CRCLB,MUB,KORUB,ANTB,GOOGLB,USD1,RLUSD`; opsiyonel beyaz liste (boş=hepsi). Evren saatte bir yenilenir.
- **Tarama aralığı:** `SCAN_INTERVAL_MIN=5`.
- **Artımlı mum önbelleği:** her (coin, TF) için ilk seferde ~1000 mum; sonra **yeni mum kapanana kadar HİÇ istek yok**, kapanınca sadece eksik mumlar çekilir ve birleştirilir.
- **Kademeli veri:** önce kutu TF mumları (200 mum) → aktif (süresi dolmamış) kutu **yoksa** onay TF verisi **çekilmez**. Varsa onay TF (1000 mum) çekilir; coin 4h (300 mum) yalnız gerektiğinde.
- **CHoCH'i kaçırmama:** her (coin, kutuTF) için "son başarılı değerlendirme zamanı" tutulur; bir sonraki taramada geriye bakış = o zamandan bu yana geçen süre (en az tarama aralığı, **en çok 1 saat**). Böylece iki tarama arasında oluşup geçen CHoCH yakalanır.
- **Hız bütçesi:** dakikada en çok 900 ağırlık (Binance limiti çok üstünde); 418/429 alınırsa `Retry-After` kadar **hiç istek atma**, durum "binance_engeli"; Telegram'a/arayüze bildir.
- **Spot yedeği:** fapi ulaşılamazsa `data-api.binance.vision` (spot) ile veri; bu modda **yeni işlem açılmaz** (sadece sinyal).
- Her taramada ilerleme (`17/150 SOLUSDT`), son tarama / sonraki tarama zamanı gösterilir.

---

## 12. Çalışma modları

1. **Sadece sinyal (varsayılan):** Telegram'a sinyal; işlem yok. Sinyal DB'ye "sinyal" olarak yazılır.
2. **Sanal işlem:** emir/doluş/çıkış simüle edilir, Telegram bildirimli, net USDT = R × risk × bakiye.
3. **Gerçek işlem (Binance USDT‑M Futures):** `LIVE_TRADING=true` VE (`BINANCE_TESTNET=false` ise canlı hesap). Başlatırken onay penceresi.

### 12.1 Binance Futures API ayrıntıları (ÖNEMLİ)
- İmza: HMAC‑SHA256 (query string), başlık `X-MBX-APIKEY`, `recvWindow=10000`, sunucu saatiyle senkron (`-1021` hatasında `/fapi/v1/time` ile ofset hesapla ve bir kez yeniden dene).
- Taban adresler: canlı `https://fapi.binance.com`, testnet `https://testnet.binancefuture.com`.
- Sayılar **düz ondalık** gönderilmeli (`1e-05` gibi bilimsel gösterim REDDEDİLİR).
- Giriş: `POST /fapi/v1/marginType` (ISOLATED; `-4046` hatasını yok say), `POST /fapi/v1/leverage` (`-4028` ise kaldıracı yarıla ve tekrar dene), `POST /fapi/v1/order` LIMIT GTC. `LOT_SIZE`, `PRICE_FILTER`, `MIN_NOTIONAL` filtrelerine göre miktar/fiyat aşağı yuvarlanır; çok küçükse işlem açılmaz.
- **Koruyucu stop:** Binance koşullu emirleri (STOP_MARKET, TAKE_PROFIT…) artık **Algo Order** ucundan alır: `POST /fapi/v1/algoOrder` (`algoType=CONDITIONAL`, `type=STOP_MARKET`, `triggerPrice`, `closePosition=true`, `workingType=MARK_PRICE`); yanıttaki `algoId` saklanır. İptal: `DELETE /fapi/v1/algoOrder` (`algoId`). Açık algo emirleri: `GET /fapi/v1/openAlgoOrders`. Eski `/fapi/v1/order` ucu bu tipler için `-4120` döner. **[DOĞRULANMADI]** Parametre ayrıntıları resmi belgeden birebir teyit edilemedi; testnet'te ilk emirde kontrol et.
- Akış: giriş limit → **dolunca** stop koy (stop konamazsa pozisyonu **hemen piyasadan kapat**, korumasız bırakma) → izleyen stopta önce yenisini koy sonra eskisini iptal et → kapatırken stop iptal + `reduceOnly` MARKET.
- Kısmi dolum: süre dolunca kısmi doluyu işlem say, kalan emri iptal et.
- Hesap: `GET /fapi/v2/account`, `/fapi/v2/positionRisk`, `/fapi/v1/openOrders`, `/fapi/v1/positionSide/dual` (**hedge modu açıksa botu başlatma**: "One‑way Mode'a geçin").
- Gerçek net sonuç: `/fapi/v1/userTrades` (realizedPnl − commission) + `/fapi/v1/income` (FUNDING_FEE); **7 günden uzun aralıklar parçalanır**.
- Açılışta **uzlaştırma**: DB'deki açık işlemleri borsayla eşitle (çökme/kapanma sonrası).
- **Acil durdur:** botu durdur, bekleyen emirleri iptal et, pozisyonları kapat, Telegram uyarısı.
- Güvenlik: API anahtarında **para çekme izni OLMAMALI**; sadece Futures. Anahtarlar Windows'ta DPAPI ile şifreli saklanır; asla sohbete/loga yazılmaz.

---

## 13. Telegram

- Token: BotFather'dan. **Birden fazla alıcı** (virgülle chat id; kişi veya grup). Chat id **otomatik bulunur** (`getUpdates`, bota Start'a basanlar; bulunan sohbetler `chats.json`'a kaydedilir). "Bağlandı / bağlanmadı" durumu açıkça gösterilir, test mesajı atılır.
- Mesajlar: bot başladı/durdu, **sinyal** (coin, yön, kutu TF→onay TF, giriş, stop, R, formasyon, filtre sonuçları), emir verildi, doldu, stop taşındı, kısmi kâr, kapandı (R), günlük özet, hata/uyarı.
- **Alıcı başına tür seçimi:** sinyal / işlem / hata / özet / sistem (`TG_ROUTES` JSON).
- **Komutlar (sadece alıcı listesindekiler):** `/durum`, `/pozisyonlar`, `/rapor` (7 gün), `/dur`, `/baslat`, `/yardim`.

---

## 14. Masaüstü arayüzü (koyu tema, yeniden boyutlanır, 8 sekme)

Alt çubuk: Telegram / Binance / Veri bağlantı rozetleri, son & sonraki tarama zamanı. Sürüm etiketi.
1. **Panel:** Toplam net USDT, toplam R, kazanç %, max düşüş, bakiye kartları; kâr eğrisi (R/USDT); Başlat/Durdur, **ACİL DURDUR**, mod seçimi (sinyal/sanal/gerçek).
2. **Cüzdan:** API key/secret (göster/gizle), Testnet kutusu, "Kaydet ve test et" (hedge modu kontrolü dahil), toplam bakiye / gerçekleşmemiş K/Z / kullanılan marjin / kullanılabilir, açık pozisyonlar ve açık emirler tabloları, seçili işlemi kapat.
3. **Sinyaller:** zaman, coin, yön, TF, formasyon, giriş, stop, durum.
4. **İşlemler:** açık ve kapanan işlemler (R, net USDT, çıkış sebebi), CSV dışa aktarma.
5. **Raporlar:** Bugün/7g/30g/Tümü; özet (işlem, kazanç %, toplam R, net USDT, profit factor, max düşüş, en uzun kayıp serisi, ort. süre); coin / kutu TF / formasyon / yön kırılımları; günlük sonuçlar; **Geri test penceresi** (coinler, kutu TF, başlangıç tarihi).
6. **Ayarlar:** gruplu ve kaydırmalı (tarama, formasyon, kutu/giriş, filtreler, risk, çıkış); "Kaydet ve uygula" çalışan bota **yeniden başlatmadan** işlenir; risk %2 tavanı.
7. **Telegram:** token (gizli), alıcılar, bağlan/alıcıları bul, test mesajı, alıcı başına mesaj türleri.
8. **Kayıtlar:** renkli, seviye filtresi + arama, log dosyası yolu (`%APPDATA%\KutuBot\kutubot.log`, 1MB×3 dönüşümlü).
Beklenmeyen hatalar iletişim kutusuyla gösterilir ve log'lanır. Yeni sinyalde sesli uyarı.

Veri/ayar yeri: `%APPDATA%\KutuBot\` (`.env`, `kutubot.db`, `chats.json`, log). Güncellemede silinmez.

---

## 15. Veritabanı (SQLite)

- `orders` (setup_id benzersiz, symbol, direction, entry, stop, box_tf, created_at, expires_at, status: bekliyor/doldu/iptal/iptal_1r/suresi_doldu/sinyal, pattern, meta JSON)
- `trades` (setup_id, symbol, box_tf, confirm_tf, direction, pattern, entry, stop, stop0, qty, leverage, status acik/kapali, opened_at, closed_at, exit_price, exit_reason, r_result, net_usdt, meta)
- `real_orders` (setup_id, symbol, side, order_id, stop_id, qty, status giris/acik/kapali/iptal/hata)
- `wallet` (ts, wallet, unrealized, available) — canlı modda 5 dk'da bir
- `logs` (ts, level, msg)

---

## 16. Geri test

Canlı ile **aynı** çekirdek fonksiyonlar kullanılır (kural farkı olmamalı). Parametre: coinler, kutu TF, tarih aralığı. Çıktı: işlem sayısı, kazanç %, ort. R, toplam R, profit factor, max düşüş, en uzun kayıp serisi; kırılımlar (yıl, çeyrek, yön, kutu TF, formasyon, coin, çıkış sebebi). Öğrenme/doğrulama dönemlerini **ayır** (aşırı uyumu önlemek için).

Bilinen sonuçlar (10 coin, spot veri, 2022→bugün — **kanıt zayıf**): 4h kutuda Dürbün+At nalı 2022‑23: 19 işlem, PF 3.77; 2024+: 27 işlem, PF 1.05 (+0.7R). 1d kutuda çok az işlem. 1h/15m yeterince test edilmedi.

---

## 17. Test beklentileri (kabul ölçütleri)

- Geçerli long/short Dürbün kabul; yönsel ihlalde ret; aşağı taşma (long) serbest.
- At nalı K‑Y‑K‑Y ve Y‑K‑Y‑K kabul; yutma yoksa ret.
- Bobin: sahte veriyle (küme + hacimli çıkış) long kabul, hacim düşükse ret.
- `last_swing_before` rastgele verilerle eski tam‑tarama sürümüyle birebir aynı.
- İstatistik: toplam R, kazanç %, profit factor, max düşüş, en uzun kayıp serisi doğru.
- Sahte borsa ile gerçek‑işlem akışı: giriş → doluş → stop → stop taşı → kapat; hedge modu hata verir; acil durdur emirleri iptal eder; net K/Z kaydı.
- HMAC imzası Binance belgesindeki örnek vektörle eşleşir.
- Telegram yetkisiz sohbete komut cevabı vermez; alıcı bazlı tür süzgeci çalışır.

---

## 18. Bilinen eksikler / dürüst notlar

- Gerçek Binance'te (testnet dahil) uçtan uca **hiç denenmedi**; yeni Algo Order ucu belgeden birebir doğrulanamadı.
- Exe Windows'ta **derlenmedi/çalıştırılmadı** (DPAPI şifreleme, tepsi simgesi test edilemedi; tepsi yok).
- Strateji kârlılığı **kanıtlanmadı**; küçük örneklem, spot veriyle geri test.
- [BELİRSİZ] kırmızı çizgi referansı (`max`/`min`), At nalı kuralı teyidi, Bobin sayısal kuralları.
- Çift çalışma kilidi (iki kopya aynı anda), "bot yanıt vermiyor" uyarısı, otomatik güncelleme/yedek yok.
- Çok kullanıcılı admin panel / abone yönetimi ayrı şartnamede (`ADMIN_PANEL_SARTNAME.md`), yazılmadı.

---

## 19. Varsayılan ayar özeti (hepsi .env / arayüzden değişir)

```
BOX_TFS=15m,1h,4h,1d,1w        UNIVERSE_SIZE=150          SCAN_INTERVAL_MIN=5
SIGNAL_ONLY=true               LIVE_TRADING=false         BINANCE_TESTNET=true
RISK_PCT_PER_TRADE=0.01 (max 0.02)   MAX_OPEN_TRADES=5    MAX_LEVERAGE=10   DAILY_LOSS_STOP_R=-3
FIB_ENTRY=0.618    TEST_MODE=middle    SWING_LOOKBACK=2    ENTRY_ORDER_TTL_HOURS=6
MIN_BODY_RATIO=0.15  DURBUN_BODY_MODE=directional  DURBUN_BODY_TOL=0.0005  DURBUN_BODY_REF=max
HORSESHOE_ENGULF=true  HORSESHOE_STRICT=false  HORSESHOE_4GT1=false  BOBIN_ENABLED=false
BOX_MIN_HEIGHT_PCT=0.003  BOX_MAX_HEIGHT_PCT=0.12
FILTER_VOLUME=true VOLUME_MULT=1.5 VOLUME_LOOKBACK=96  FILTER_TAKER_BALANCE=true
FILTER_BTC_REGIME=true  FILTER_BTC_CRASH=true BTC_CRASH_PCT=0.15  FILTER_COIN_EMA50=true  FILTER_FUNDING=false
MIN_STOP_PCT=0.01 MAX_STOP_PCT=0.06 ATR_STOP_MULT=1.2 STOP_WICK_BUFFER=0.001
TRAIL_MODE=hybrid TRAIL_STEP_R=1 CHANDELIER_MULT=3 PARTIAL_TP_ENABLED=false MAX_HOLD_DAYS=10
FEE_BPS=5 SLIPPAGE_BPS=3 FUNDING_BPS_PER_8H=1
```
