# Eski modeller ve araştırma

> Bot artık tek kurguyla çalışıyor: [README.md](../README.md). Buradaki modeller repoda durur, panelde yoktur.
> Ayar örnekleri: `eski_modeller.env.example`. Çalıştırma: `MODEL=... python canli_test.py`.

Binance'teki kripto paritelerini tarar. Üst zaman diliminde **dürbün mum** formasyonu bulunca alt zaman diliminde **ChoCh** onayı bekler. Onay gelince Telegram'a bildirim yollar.

## Akış

1. **Dürbün:** Üst zaman diliminde (ör. 4h) formasyon aranır. Tarama her yeni mum kapanışında bir kez yapılır.
2. **Bekleme:** Bulunan dürbün kaydedilir ve alt zaman dilimi (ör. 15m) her dakika kontrol edilir.
3. **Onay:** Dürbün tamamlandıktan sonra alt zaman diliminde aynı yönde ChoCh olursa ✅ **ONAYLI** bildirimi gider.
   - Yükseliş dürbünü için yukarı ChoCh: alt zaman dilimi önce aşağı dönmüş olmalı, sonra son tepe kapanışla kırılmalı.
4. **İptal:** Şu iki durumda bildirim gitmez:
   - `SETUP_EXPIRE_BARS` üst zaman dilimi mumu içinde ChoCh gelmezse.
   - Fiyat dürbünün dibinin altında (düşüşte tepesinin üstünde) kapanırsa.

ChoCh mantığı TradingView'daki **BoS/ChoCh (Nephew_Sam_)** göstergesinin ekrandaki ayarlarıyla aynı:
- Pivot lb = 5, Pivot rb = 5.
- Kırılım kapanışla onaylanır.
- Trend aşağıyken son pivot tepenin üstünde kapanış = yukarı ChoCh. Trend zaten yukarıysa = BOS.

| Üst TF | Alt TF (varsayılan) |
|---|---|
| 1d | 1h |
| 4h | 15m |
| 1h | 5m |
| 15m | 1m |

Bunları `.env` dosyasındaki `LTF_MAP` ile değiştirebilirsin.

## Formasyon kuralları

| | Yükseliş (dipte) | Düşüş (tepede) |
|---|---|---|
| Renk sırası | 🟥 🟥 🟩 🟩 | 🟩 🟩 🟥 🟥 |
| Çizgi | 1. ve 4. mumun gövde **üstlerinden** alçak olanı | 1. ve 4. mumun gövde **altlarından** yüksek olanı |
| Şart | 2. ve 3. mumun gövdesi çizginin **üstüne çıkamaz** | 2. ve 3. mumun gövdesi çizginin **altına inemez** |
| İğneler | Aşağı taşabilir | Yukarı taşabilir |

- Mumların boyuna bakılmaz. Sadece renk sırası ve gövde ihlali önemlidir.
- `STRICT_WICKS=1` yaparsan ortadaki mumların iğneleri de çizgiyi geçemez.
- Sadece **kapanmış** mumlara bakılır. Aynı sinyal iki kez gönderilmez (`state.json`).
- `BINANCE_SYMBOLS=ALL` yaparsan hacme göre ilk `TOP_N` USDT paritesi taranır. Stabil coinler ve kaldıraçlı tokenler hariç tutulur.
- Dürbün bulunduğu an da haber almak istersen `NOTIFY_PENDING=1` yap.

## Kurulum

1. Telegram'da **@BotFather**'a `/newbot` yaz. Sana verdiği token'ı al.
2. Kurulumu yap:
   ```bash
   cd durbun-bot
   pip install -r requirements.txt        # BIST için ayrıca: pip install yfinance
   cp .env.example .env                    # token'ı ve sembolleri yaz
   ```
3. Kendi botuna Telegram'dan `/start` yaz. Sonra şunu çalıştır:
   ```bash
   python bot.py --chat-id
   ```
   Çıkan `TELEGRAM_CHAT_ID=...` satırını `.env` dosyasına ekle. Grup ya da kanal da kullanabilirsin: botu ekle, bir mesaj at ve aynı komutu çalıştır.
4. Bağlantıyı dene, sonra botu başlat:
   ```bash
   python bot.py --test
   python bot.py
   ```

`python bot.py --once` tek tur tarayıp kapanır. cron ile kullanmak için uygundur.

## Sürekli çalıştırma

Botun 7/24 çalışması için sürekli açık duran bir bilgisayar gerekir. Bu bir VPS, Raspberry Pi ya da kapanmayan bir PC olabilir. Örnek:
```bash
nohup python bot.py > bot.log 2>&1 &
```

> Not: Binance bazı ülkelerden ve bulut sunucularından API erişimine izin vermiyor. Hata alırsan başka bir sunucu dene.

## Testler
```bash
pip install pytest && pytest -q tests
```

*Bu bot sadece formasyonu tespit eder. Yatırım tavsiyesi değildir.*

## Geçmiş veri testi (backtest.py)

Dürbün → alt TF ChoCh → ChoCh seviyesine geri test → giriş stratejisini geçmiş veride dener.
- **Stop:** ChoCh hareketini başlatan dip/tepe.
- **Hedef:** 2R.

Veri klasöründe `15m/COIN.parquet` ve `4h/COIN.parquet` olmalı. Örnek kaynak: Hugging Face `rogerdehe/klines-binance` (futures/15m, futures/4h).

```bash
pip install pandas pyarrow
python backtest.py VERI_KLASORU --last 100 --csv sonuc.csv
python backtest.py VERI_KLASORU --entry limit --tp 1.5
```

`backtest_son100.csv`: 20 büyük coinde (2026-11 itibarıyla) son 100 işlemin dökümü.

## Canlı kâğıt üstünde test (canli_test.py)

Şu anda oluşan fiyatlarla stratejiyi gerçek para kullanmadan dener. Kurallar `backtest.py` ile birebir aynıdır, ikisi de `strategy.py`'yi kullanır. Bu yüzden sonuçlar doğrudan karşılaştırılabilir.

Telegram'a gelen mesajlar:
- ⏳ **ChoCh geldi:** Geri test seviyesi, stop ve planlanan hedef.
- 🎯 **GİRİŞ:** Giriş, stop ve hedef.
- ✅ **HEDEF** / ❌ **STOP:** Sonuç (R) ve o ana kadarki toplam başarı istatistiği.

```bash
pip install requests
python canli_test.py            # PC açık kaldıkça çalışır
python canli_test.py --rapor    # sonuç özeti
```

- Kapanan işlemler `canli_islemler.csv` dosyasına yazılır. Bot kapatılıp açılırsa kaldığı yerden devam eder (`canli_state.json`).
- İlk çalıştırmada son 24 saatte oluşmuş ve süresi dolmamış dürbünler de takibe alınır. Ancak bot başlamadan önce gerçekleşmiş girişler sayılmaz.
- Dürbün varsayılan olarak **1h, 2h, 4h, 6h, 12h ve 1d** zaman dilimlerinin hepsinde aranır (`HTFS`). Tarama **15 dakikada bir** tekrarlanır (`SCAN_EVERY_MINUTES`). Takipteki kurulumlar (ChoCh, geri test, açık pozisyon) her dakika kontrol edilir.
- Her zaman diliminin kendi alt zaman dilimi var: 1h→5m, 2h→15m, 4h→15m, 6h→30m, 12h→1h, 1d→1h.
- `RAPOR.bat` sonuçları zaman dilimine göre de ayırır.

## DurbunBot.exe: Mehmet modeli uygulaması (önerilen)

Komut penceresi yerine pencereli program. Sadece **Mehmet modeli** (eski adıyla Mustafa modeli:
formasyon kutularının çakışması + kırılım + pullback limit emir) çalışır.

- **Exe'yi almak:** GitHub → Actions → "DurbunBot exe" → son başarılı çalışma → Artifacts → `DurbunBot-exe`
  (ya da bilgisayarında `EXE_OLUSTUR.bat`). `DurbunBot.exe`'yi bu klasöre koy: `.env`, ML model dosyaları ve
  kayıtlar burada. Python'la açmak için `PANEL.bat`.
- **Sekmeler:** İşlemler (açık / bekleyen / kapanan) · Kayıt · Telegram (aboneler, kontrol) · Ayarlar (.env) ·
  🤖 Makine Öğrenmesi · 🏦 Cüzdan.
- **Makine öğrenmesi:** ML'nin elediği kurulumlar mesaj ve emir göndermeden *gölge* olarak izlenir
  (`canli_golge_mustafa.csv`). Böylece "ML'nin aldıkları" ile "eledikleri" canlıda karşılaştırılır ve 300 kapanan
  kurulum birikince model canlı sonuçlarla güncellenebilir. Yeni model, eğitimde görmediği son %30 veride eskisinden
  kötü seçim yaparsa kaydedilmez (eski model `mustafa_ml_model_yedek.txt`).
- **Cüzdan (Binance USDⓈ-M vadeli):** `Kapalı` (varsayılan) · `Demo` (Binance Demo Trading, sahte para) ·
  `Gerçek`. Bot 📝 limit emir verince aynı emir borsaya gider; dolunca STOP_MARKET (algo emri) + TP1/2/3 reduceOnly
  limit (1/3'er), TP1 dolunca stop girişe. Kâğıt bot emri silerse borsadaki de silinir. İzole marj, coin başına tek
  pozisyon, en fazla `CUZDAN_MAX_POZ` pozisyon, günlük zarar sınırı. Anahtar Windows DPAPI ile şifreli
  `cuzdan_anahtar.dat` içinde (asla commit'lenmez). Gerçek mod: çekim izni açık anahtar reddedilir; kâğıt test
  şartları (100 işlem, ≥ +0.10R/işlem) sağlanmadıysa yalnızca yazılı onayla açılır. **Önce Demo'da dene.**
  Hesap mesajları sadece `.env`'deki sahibe gider, abonelere gitmez.
- **Cüzdanın hata korumaları (2026-12-12c):** emir isteği zaman aşımına uğrarsa emir kimliğiyle borsaya sorulur
  (gittiyse takibe alınır, çift emir olmaz) · coin için kaldıraç çok yüksekse yarıya düşürülerek denenir · istek
  sınırı (429/418) aşılırsa beklenir · stop konurken zaman aşımı olursa borsadaki stop bulunup kullanılır · pozisyondaki
  stop 10 dakikada bir kontrol edilir, elle silinmişse yeniden konur · açılışta botun açmadığı pozisyonlar sahibe
  bildirilir (dokunulmaz) · BTC ters trenddeyse risk `CUZDAN_BTC_TERS_RISK` (0.5) ile çarpılır (geri testte toplam
  159R → 153R, en büyük düşüş 41R → 35R). **Telegram'dan acil durdurma:** sahip `/acil` yazarsa botun açtığı tüm
  borsa emir ve pozisyonları kapatılır ve `/devam` yazılana kadar yeni emir verilmez. Algoritmanın tamamı: `FORMUL.md`.

## Web sayfası (Netlify)

İşlemler şifreli bir web sayfasında da görünür (`durbun-bot/web`). Telegram bildirimleri aynen devam eder.
Bakiye/cüzdan bilgisi siteye gönderilmez.

1. app.netlify.com → **Add new site → Import an existing project → GitHub** → `kiliseavcisi/bakal-m`.
   Branch: `ccr-d745af46-qu42aj` · **Base directory: `durbun-bot/web`** · Build command: boş bırak.
2. Site açılınca **Site configuration → Environment variables**:
   `BOT_ANAHTAR` = uzun rastgele bir metin (botun siteye yazma anahtarı), `SITE_SIFRE` = sayfanın giriş şifresi
   (arkadaşlarına bunu verirsin). Sonra **Deploys → Trigger deploy**.
3. DurbunBot → Ayarlar: **Web sayfası adresi** = `https://SITEN.netlify.app`, **Web bot anahtarı** = `BOT_ANAHTAR`
   ile aynı. Kaydet → Durdur → Başlat. Bot dakikada bir günceller.

Kota: bot ayda ~43 bin istek atar, açık duran her sayfa dakikada 1 (arka planda durursa 0). Netlify ücretsiz
planı bu kullanım için yeterli olmalı; aşılırsa Netlify e-posta ile uyarır.

## Mesajları arkadaşlarla paylaşma

Arkadaşın Telegram'da botu açıp **BAŞLAT**'a basar (ya da `/start` yazar) ve abone olur; o andan sonra bütün mesajları alır. `/dur` ile durdurur, `/yardim` mesajların anlamını gösterir. Botun açılış ekranındaki açıklama ve komut menüsü bot çalışınca otomatik ayarlanır. Herkesin abone olmasını istemiyorsan `.env` içine `ABONE_SIFRE=...` yaz; o zaman `/start ŞİFRE` gerekir. Aboneler `aboneler.json` dosyasında tutulur.

## Oracle Cloud'da 7/24 çalıştırma (ücretsiz sunucu)

Bilgisayarın kapalıyken de çalışsın diye bot Oracle Cloud'un ücretsiz sunucusuna kurulabilir. Ayrıntılı adımlar: [sunucu/ORACLE.md](sunucu/ORACLE.md). Sunucuda tek komut:

```bash
bash <(curl -fsSL https://raw.githubusercontent.com/kiliseavcisi/bakal-m/ccr-d745af46-qu42aj/durbun-bot/sunucu/kurulum.sh)
```

## Windows'ta en kolay kurulum (komut yazmadan)

1. python.org'dan Python'u kur. Kurarken **"Add Python to PATH"** kutusunu işaretle.
2. Bu klasörde **KURULUM.bat** dosyasına çift tıkla. Token'ı yapıştır, Telegram'da botuna Başlat'a bas, Enter'a bas.
3. **BASLAT.bat** dosyasına çift tıkla. Açılan siyah pencere açık kaldıkça bot çalışır.
4. Sonuç özeti için **RAPOR.bat** dosyasına çift tıkla.
   Üç modeli birden açmak için **HEPSINI_BASLAT.bat** (kalite, kutu ve MTF ayrı pencerelerde).
5. Kutu modelini de denemek için **BASLAT_KUTU.bat** dosyasına çift tıkla. İkinci bir pencere açılır; iki model aynı anda çalışabilir. Kutu modeli kendi dosyalarını kullanır (`canli_state_kutu.json`, `canli_islemler_kutu.csv`).

## At nalı

TradingView'daki "HorseShoe - At Nalı" (coinsspor) göstergesinin açıklamasındaki tanım kullanılır:
- **Mumlar:** Yükselişte kırmızı-yeşil-kırmızı-yeşil, düşüşte yeşil-kırmızı-yeşil-kırmızı.
- **Gövde boyları:** 1. ve 4. mumun gövdesi ortadaki iki mumdan uzun. 4. mum 1. mumdan uzun.
- **Kutu:** Yükselişte 4 mumun en düşük iğnesinden ortadaki mumların gövde üstüne kadar. Düşüşte tam tersi.
- **Giriş:** Fiyat `NAL_GUN` gün içinde kutuya ilk kez geri dönerse, alt zaman diliminde ChoCh → geri test → giriş. Stop ChoCh mumunda.

Geri test: `python backtest.py VERI --formasyon nal`. Canlı testte `FORMASYONLAR=durbun,nal` ile ikisi birlikte taranır.

## Formasyon ve strateji taraması (strateji_tarama.py)

19 formasyon ve stratejiyi aynı koşullarda test eder:
- **Mum formasyonları:** Yutan, Çekiç/Asılı Adam, Ters Çekiç/Kayan Yıldız, Hamile, Delen/Kara Bulut, Sabah/Akşam Yıldızı, Üç Asker/Karga, Değen Mumlar.
- **Grubun formasyonları:** Dürbün, At Nalı.
- **SMC:** ChoCh, BOS, FVG geri testi.
- **Trend ve gösterge stratejileri:** EMA 20/50, Donchian 20, SuperTrend, RSI(2)+EMA200, Bollinger, MACD.

Her strateji için kurallar aynı:
- Giriş bir sonraki mumun açılışından, stop 1,5 ATR.
- İki çıkış ayrı ölçülür: 2R hedef ve 3 ATR izleyen stop.
- İşlem başına %0,1 komisyon.
- Her işlemin karşısına aynı coinde, aynı yönde 3 rastgele işlem konur. `t` sütunu stratejinin rastgeleden farkının anlamlılığını gösterir (|t| > 2 anlamlı).

```bash
python strateji_tarama.py VERI_KLASORU --tf 4h
python strateji_tarama.py VERI_KLASORU --tf 1d --csv sonuc.csv
```

## Alıcı/satıcı dengesi ve koşucu pozisyon

- **Denge (`DENGE`):** Chaikin Money Flow (CMF, son 20 mum). Kapanış mumun tepesine yakınsa hacim alıcıya, dibine yakınsa satıcıya yazılır. Long sadece CMF > 0 iken, short sadece CMF < 0 iken açılır. Geri testte: `--denge 0`.
- **Koşucu (`KOSU`):** TP1-TP3'te pozisyonun 1/4'ü kapanır, son 1/4 TP4'te kapanmaz. Kaydırmalı stopla taşınır: TP2'de stop girişe çekilir, sonra her +1R'de 1R kaydırılır. Geri testte: `--kosu`.
- **Trend (`TREND`):** EMA filtresi, varsayılan olarak kapalı. Geri testte: `--trend 200`.

## Mustafa modeli (`MODEL=mustafa`)

Gruptaki mesajlardan çıkarılan tarif:
1. **Onay:** Formasyon/kutu sonrasında alt zaman diliminde onay (confirme), yani son tepenin üstünde kapanış (ChoCh).
2. **Giriş:** "İlk çekilmede entry": onay hareketinin Fibonacci 0,618 geri çekilmesine limit emir (`FIB`). Fiyat yeni tepe yaparsa seviye güncellenir ve "🔁 EMİR GÜNCELLE" mesajı gelir.
3. **Stop:** "Alıcıların altına", yani onay hareketinin dibinin altı.
4. **Yönetim:** "1R verdiği zaman entry atacağım": TP1'de (1R) stop girişe çekilir. Hedefler 1R/2R/3R (`HEDEFLER`), her birinde 1/3 kapanır.

Geri test: `python backtest.py VERI --fib 0.618 --exit mustafa`

## Canlı çalışma ayrıntıları

- **Veri:** mumlar Binance **vadeli** (USDT süresiz) piyasasından alınır, mesajlardaki `.P` paritelerle aynı fiyat. Vadeli API'ye ulaşılamazsa bot kendiliğinden spot veriye geçer (`BINANCE_PIYASA=spot` ile baştan spot).
- **Zamanlama:** bot her dakika başının 3 saniye sonrasında çalışır; sadece kapanmış mumlara bakar. Formasyon/ChoCh kararı mum kapanışından en geç ~1 dakika sonra gelir.
- **TP/stop takibi:** açık işlemler 1 dakikalık mumlarla izlenir; TP/stop mesajı en geç ~1 dakika gecikir (kayıtlar yine iğneye göre doğru).
- **Geç kalan sinyal:** bilgisayar uykudaysa ya da internet yoksa ve sinyal 20 dakikadan geç fark edilirse işleme alınmaz (bayat fiyattan giriş yok).
- **Mesajlar:** tarama özeti sadece açılışta ve veri alınamazsa gelir (`SCAN_NOTIFY=hata`; eski `.env`lerdeki `SCAN_NOTIFY=1` otomatik `hata` yapılır, 15 dk özetler işlem mesajlarını yukarıda bırakmasın; her taramada özet için `SCAN_NOTIFY=her`); kutu modelinin 📦 ara mesajları kapalı (`NOTIFY_KUTU=1` ile açılır); her gece 🗓 günlük özet gelir.
- **Sınırlar:** model başına en fazla 20 açık işlem, coin başına bir.
- **Durum dosyası** güvenli yazılır (elektrik kesilse de bozulmaz). Telegram sınırına takılan mesajlar bekleyip tekrar gönderilir.

## Mustafa'nın yönetimi (varsayılan çıkış)

İki modelde de (kalite ve kutu) pozisyon Mustafa'nın yönetimiyle izlenir: TP1 1R, TP2 2R, TP3 3R; her TP'de üçte bir kapatılır, TP1 gelince stop girişe çekilir (`HEDEFLER=1,2,3`). Geri test (kalite, 100 coin 2020-2026): başarı %53, işlem başı +0,08R. Eski hedef için `KALITE_CIKIS=boy` (başarı %34, +0,22R) ya da kutu modelinde `KUTU_CIKIS=boy`.

## Mustafa modeli (`MODEL=mustafa`, BASLAT_MUSTAFA.bat): çakışma + kırılım

**Draco modu (2026-12-22e, `MUSTAFA_DRACO=1`, varsayılan kapalı, sadece kâğıt):** az stop / yüksek isabet için ayrı bir
kâğıt işlem kolu. Kutu içi kırılım + güçlü trend (coin ve BTC 4h EMA200, coinlerin en az %60'ı aynı yönde). Fiyat kaçmışsa ya da
piyasa ısınmışsa işlem alınmaz (4h EMA50'den en az %4, günlük EMA50'den en çok %20 uzakta; piyasa ısısı < 0.22). Stop en az %12,
hedef 0.25R, en fazla 25 açık işlem, coin ve yön başına 2, long-short farkı en fazla 7. Uzun test (200 coin): 2020-23 isabet
%85.9, stop %11, +0.087R; 2024-26 isabet %86.9, stop %12, +0.082R (yılda ~65 işlem, başabaş ~%81). Canlıda henüz
doğrulanmadı. Sonuçlar `canli_draco_mustafa.csv` dosyasında, ana modelden ayrı. Ayrıntı: `ALGORITMA.md` D1-D8.

> **2026-12-22 güncel kural:** çakışma kaldırıldı. Kurulum = tek hacimli dürbün/at nalı kutusu (`MUSTAFA_KUTU_HACIM=1.5`),
> kırılım ve fib 0.5 girişi kutunun içinde. 2020-2026 testinde zararda (−0.10R/işlem): sadece kâğıt üstünde. Güncel akış
> `ALGORITMA.md` H1–H7; aşağıdaki çakışma anlatımı eski kuralın kaydıdır.

Mustafa'nın paylaştığı kurulumlardan (ör. BCH 15mmeq): üst zaman dilimlerindeki formasyonların üst üste bindiği bölgeden dönüş ve aralık kırılımında pullback.

1. 30m, 1h, 2h, 4h, 6h, 12h, 1d ve 1w'de dürbün / at nalı (`MUSTAFA_TFS`; 45m isteğe bağlı eklenebilir, 15 dakikalık mumlardan üretilir; son sistemde 45m 21 işlem +0.05R olduğu için varsayılandan çıkarıldı). Farklı iki zaman diliminde, 72 saat içinde oluşmuş aynı yönlü iki formasyonun kutuları kesişirse bölge kurulur.
2. Fiyat 48 saat içinde bölgeye döner (short: aşağıdan bölgenin alt kenarına).
3. Aralık seviyesi: dokunuştan önceki 24 saatin en düşük iğnesi (short). 15m'de bu seviyenin altında kapanış = tetik (önce bölgenin üstünde kapanış olursa iptal).
4. Kırılan seviyeye pullback'te limit emir (6 saat içinde dolmalı, 1R kaçarsa iptal). Stop bölgenin üstü. TP 1/2/3R, TP1'de stop girişe.

**Giriş seçimi (`MUSTAFA_GIRIS`, panelde Ayarlar):**
- `ic` (varsayılan; ChoCh kutunun içinde, kutunun dışında yapılan kırılım sayılmaz): fiyat bölgeye girer, bölgedeki uç (short: tepe) izlenir. Uçtan önceki son pivot dip (2+2 mum, bölgenin içinde) 15m kapanışla kırılınca (ChoCh) o seviyeye pullback limiti konur. Stop uç iğnenin %0,1 ötesindedir. Uzak kenar kapanışla kırılırsa iptal.
- `kenar`: bölgenin yakın kenarının dışında kapanış, kenara limit, stop bölge içi uç.
- `aralik` (varsayılan): yukarıdaki 3. ve 4. adımlar. 3-4 Aralık'ta JTO, STX ve BONK shortlarını bu girişle alıyordu; `ic` bu coinlerde 2,5 günde hiç emir vermedi.

`ic` ve `kenar` girişlerinde ML filtresi kapalıdır (model eski girişlerle eğitildi; `MUSTAFA_ML_KENAR=1` ile açılır).

Geri test (`GIRIS=... python cakisma.py`, ilk 100 coin, 2020-2026, TP 1/2/3R, işlem başı, stop = bölge içi uç):

| Giriş | Sonuç | Aynı riskle rastgele | Ortanca stop |
|---|---|---|---|
| ic (kutu içi kırılım) | −0,09R | −0,09R | %1,5 |
| ic2 (pivot bölge dışında da olabilir) | 0,00R | −0,06R | %1,7 |
| kenar | −0,19R | −0,19R | %0,6 |
| aralik (eski, stop bölgenin öbür ucu) | +0,05R | −0,03R | %4,2 |

Geri test (`cakisma.py`, ilk 100 coin + kuralları görmemiş 100 coin daha, 2020-2026; aynı yönde rastgele girişle karşılaştırma):

| | İlk 100 coin | Yeni 100 coin |
|---|---|---|
| SHORT (3R hedef) | +0,12R (rastgele short +0,00) | +0,16R (rastgele short +0,04) |
| SHORT (TP 1/2/3R) | +0,09R | +0,11R |
| LONG (3R hedef) | +0,02R (rastgele long -0,07) | 0,00R (rastgele long -0,09) |

İki dönemde de (2020-23 / 2024-26) tutarlı. Yön formasyondan gelir: yukarı formasyon long, aşağı formasyon short. Long'lar ancak BTC de yükselişteyken (4h kapanış EMA200 üstünde) kazandırıyor; varsayılan olarak yön sadece formasyondan alınır; istenirse long için BTC şartı açılabilir (`MUSTAFA_BTC_LONG=1`).

**Grubun seçimine yaklaştıran üç filtre (2026-12-05c, varsayılan açık):** `MUSTAFA_TREND=1` sadece BTC (4h EMA200) ve
coinin kendi 4h trendi (EMA50) yönünde işlem; `MUSTAFA_MIN_RISK=0.01` stop en az %1; `HISSE_HARIC=1` hisse/endeks
token'ları taranmaz. 2-5 Aralık tekrarı (146 coin): filtresiz 154 işlem −42R, filtreli 13 işlem +2.3R. `MUSTAFA_STOP_GENISLET=1` (2026-12-05d): %1'den dar stop atlanmaz, %1'e genişletilir (JTO 04.12 örneği); aynı tekrarda 44 işlem +10.8R, 100 coin geri testte genişletilen işlemler ~0R (rastgele −0.11R). 100 coin geri
test (2020-2026, stop ≥ %1 + trend): tek kutu +0.01R, çakışma +0.04R işlem başı (rastgele giriş −0.06/−0.11R).

**Formasyona göre trend + stop dersi (2026-12-06a):** `MUSTAFA_TREND=coin` (varsayılan) BTC'nin yönünü şart koşmaz,
sadece coinin kendi 4h trendine bakar (BTC düşerken ETH vb. yükselebilir). BTC 4h EMA200'ün ters tarafındaysa emir
mesajına "⚠️ BTC düşen/yükselen trendde" uyarısı eklenir. Geri testte sadece coin trendi ≈ BTC+coin (tek −0.003 /
+0.002R, çakışma −0.003 / +0.009R); hiç trend şartı olmadan −0.05/−0.06R. Eski davranış `MUSTAFA_TREND=ikisi`.
2-6 Aralık tekrarı (146 coin, BTC düşüşte): `coin` 150 işlem −7.2R (BTC tersi 61 long −21.8R), `ikisi` 89 işlem +14.6R.
Bu yüzden 2026-12-07a'da varsayılan tekrar `ikisi`.

**Alıcı/satıcı dengesi (2026-12-07a, `MUSTAFA_DENGE=0`):** tetik mumu dahil son 24 saatin (97 adet 15m mum) taker
alış hacmi − satış hacmi, toplam hacme bölünür ve işlem yönünde (long: alıcılar, short: satıcılar) 0'dan büyük olmalı (`kapali` = şart yok).
Geri test (69 coin, spot taker verisi 2024-06..2026-11, stop C, TP 1/2/3R üçte bir):

| Grup | denge > 0.02 | değil |
|---|---|---|
| tek kutu, coin trendi yönünde | +0.023R (n=12497) | −0.019R |
| çakışma, coin trendi yönünde | +0.052R (n=4111) | −0.013R |
| tek kutu, BTC+coin | +0.036R | −0.011R |
| çakışma, BTC+coin | +0.063R | +0.015R |
| çakışma, BTC ters (denge > 0.04) | +0.064R | −0.072R |

Her yılda (2024/2025/2026) ve 46/69 coinde aynı yönde. Kutunun içindeki denge (dokunuştan tetiğe) ve tetik mumunun
kendi dengesi ise sonucu ayırmadı; önemli olan önceki 24 saat. BTC ters işlemler güçlü dengeyle 2024-25'te kârlı
ama 2026'da yine zararda (~−0.04R), bu yüzden `MUSTAFA_TREND=coin` (BTC tersse denge ≥ 0.04) seçenek olarak duruyor.
Geri testte eşik 0 da işe yarıyor (BTC+coin tek +0.027 / değil −0.016R; çakışma +0.052 / +0.012R). 2-6 Aralık
tekrarı (146 coin, BTC+coin): denge şartı yok 89 işlem +14.6R; > 0 ise 44 işlem +14.8R; > 0.02 ise 33 işlem +9.1R;
`coin` modu + denge 51 işlem −1.6R. Varsayılan eşik 0.

**Mustafa'nın mesajlarından eksik kurallar (2026-12-07b):** grubun tüm mesajları taranıp ölçülebilen kurallar
100 coin 2020-26 geri testinde denendi (BTC+coin trendi yönündeki işlemler, işlem başı R):

| Kural | Sonuç | Bota |
|---|---|---|
| Kazananı koşturmak: iz süren stop (1R'de giriş, her +1R'de stop 1R kayar, hedef yok, 10 gün) | tek −0.005 → +0.040, çakışma +0.014 → +0.087; 7 yılın hepsinde daha iyi | `MUSTAFA_CIKIS=iz` (varsayılan) |
| Kırılım = fiyatı kutuya iten son tepe/dip kırılır (kutu kenarı değil) | iz ile tek +0.040 → +0.064, çakışma +0.087 → +0.127; işlem sayısı ~yarı | `MUSTAFA_GIRIS=ic2` (2026-12-12'ye kadar varsayılan) |
| ChoCh kutunun içinde: kırılan dip/tepe bölgenin içinde olmalı (80 coin, bias + filtreler) | ic2 682 işlem +0.234R (yeni coinler +0.165) → ic 301 işlem +0.259R (yeni coinler +0.281); toplam R 159 → 78 | `MUSTAFA_GIRIS=ic` (varsayılan) |
| Altın oran "perfect entry": kırılımdan sonra limit, onay hareketinin (bölgedeki uç → kırılıma kadarki karşı uç) 0.618 geri çekilmesinde | tek +0.064 → +0.089, çakışma +0.127 → +0.080; kurulumların %19'unda dolar, toplam R ~4'te 1 | `MUSTAFA_FIB=0.618` (varsayılan, kullanıcı isteği); `0` = kırılan seviye |
| Fib 0.5 girişi | tek +0.066, çakışma +0.109; %39 dolar | `MUSTAFA_FIB=0.5` |
| Yarısı kırılımda, yarısı fib 0.618'de | tek +0.041, çakışma +0.082 | eklenmedi |
| Stop onay hareketinin 0.5 seviyesinin altında | tek +0.031, çakışma +0.061 | `MUSTAFA_FIB_STOP=0.5` (kapalı) |
| Tek başına fib 0.5–0.75 kutusu (kutu/kırılım olmadan) | rastgele girişten farksız | eklenmedi |
| Hafta sonu işlem yok | tersi: hafta sonu daha iyi | eklenmedi |
| Stop %2'den genişse girme | fark yok | eklenmedi |

**KutuBot ile karşılaştırma (2026-12-11):** iki botun her parçası tek tek değiştirilerek 40 coin, 5m veri 2025–2026
geri testinde denendi (bot filtreleri açık, coin başına 24 saatte tek işlem; temel: 296 işlem, +0.267R, toplam 78.9R, PF 1.54):

| Parça | KutuBot'unki ile | Bota |
|---|---|---|
| Formasyon (dürbün/at nalı tespiti) | +0.145R | bizimki kaldı |
| Kutu sınırları | +0.168R | bizimki kaldı |
| Bölgeye dokunma (kenar yerine orta) | +0.183R | bizimki kaldı |
| Giriş yeri (fib bacağı) | +0.264R (aynı) | bizimki kaldı |
| Stop | +0.141R | bizimki kaldı |
| Çıkış (KutuBot TP) | +0.228R | bizimki kaldı (iz) |
| Kutu → onay zaman dilimi eşlemesi | +0.044R | bizimki kaldı |
| Kırılım için bekleme süresi 24 → 96 saat | **+0.361R, toplam 98.3R, PF 1.78, 8 çeyreğin 7'si artı** | `MUSTAFA_TETIK_SAAT=96` (varsayılan) |
| 30m tek kutular | 153 işlem +0.40R | `MUSTAFA_TEK_TFS` içinde (varsayılan) |
| Tamamen KutuBot | −0.036R | — |

**Mustafa'nın ilk tarifiyle karşılaştırma (aynı test, 96 saat bekleme ile; temel 272 işlem +0.361R, 98.3R):**

| İlk tariften | Sonuç | Bota |
|---|---|---|
| Dürbün çizgisi: 2. ve 3. mum gövdesi 1. ve 4. mumun gövdesini ihlal etmez (ikisi birden) | botun tanımı zaten bu; KutuBot'un gevşek çizgisi +0.145R | aynen |
| Kutu = 4 mumun tamamı (iğneler dahil) | 387 işlem +0.275R, 106.4R | bizimki kaldı (iğne → dürbün çizgisi) |
| ChoCh pivotu 5/5 (TradingView BoS/ChoCh ayarı) | 186 işlem +0.143R | 2/2 kaldı (3/3: +0.291R) |
| Sadece dürbün (at nalı yok) | 265 işlem +0.347R, 92.0R, PF 1.74 (at nalı açıkken 98.3R); at nalı işlemleri tek başına 26 işlem +0.056R | `MUSTAFA_FORMASYON=durbun` varsayılan oldu (aşağıda: görülmemiş coin testi) |
| At nalı 4. mum 3. mumu yutar (KutuBot tanımı) | 303 işlem +0.351R, 106.4R, PF 1.72; 2025 +0.30 / 2026 +0.40 (eski tanım 98.3R; Mustafa tarifiyle 43R → 70R) | `NAL_TANIM=kb` (varsayılan) |

**Test ve onay tarifi (1h dürbün → 5m ChoCh, test = ortadaki mumun gövdesine giriş, BoS/ChoCh göstergesi 5/5 pivot),
aynı test, bot filtreleri açık:**

| Varyant (1h kutular) | İşlem | Ort. R | Toplam R | PF |
|---|---|---|---|---|
| Bot şu an: kenara dokunuş, 15m onay, 2/2 pivot | 90 | +0.382 | 34.4 | 1.73 |
| Tarif birebir: işlem renginde orta mum gövdesi, 5m onay, 5/5 pivot | 143 | +0.208 | 29.7 | 1.41 |
| Tarif, orta mumlardan herhangi biri, 5m, 5/5 | 175 | +0.232 | 40.5 | 1.45 |
| 5m onay, kenar, 2/2 | 310 | +0.271 | 84.1 | 1.59 |
| İşlem renginde orta mum, 15m onay, 2/2 | 64 | +0.513 | 32.8 | 2.04 |
| Tüm sistemde orta mum testi (30m–1d) | 195 | +0.265 | 51.6 | 1.53 (bot: 272 işlem +0.361R, 98.3R) |

Filtresiz hepsi eksi (−0.04..−0.09R). Tarifin kendisi filtrelerle artı, ama botun mevcut ayarları daha iyi; değişiklik yapılmadı.

**Stop en az %2 (2026-12-22):** `MUSTAFA_MIN_RISK` 0.01 → 0.02. 200 coin 2020-26: stop oranı %68 → %57, −0.100R → −0.076R; canlı
filtrelerle 80 coin 2025-26: %70 → %56, −0.125R → +0.018R (sıfırdan ayırt edilemez, kâr kanıtı değil). Ayrıntı: `ALGORITMA.md` H8.

**Kurulum grafiği (2026-12-22):** Her limit emirde ve her kapanışta Telegram'a resim gelir: kutuyu yapan formasyon mumları ve
hacmi, kutuda test edilmemiş diğer formasyonlar, dönüş mumu, ChoCh/BOS, fib, giriş, stop, hedefler, stopun izi. Altında "neden girdi"
yazısı. `GRAFIK=0` kapatır. matplotlib gerekir (`KURULUM.bat` kurar; exe için `EXE_OLUSTUR.bat` yeniden çalıştırılır), yoksa yazı gider.

**Taze doji şartı (2026-12-11):** Formasyon kutuları doji kutularıyla birlikte değerlendirilir
(dürbün+doji, doji+at nalı). Doji = gövdesi menzilin en fazla %10'u olan mum; kutu = iğneden iğneye; yön = dojiden sonraki
ilk kapanışın kutuyu kırdığı taraf (yukarı kırdıysa geri dönüşte long bölgesi). Şart: bölgeye dokunulduğunda bölgeyle
kesişen, aynı yönlü, oluştuğundan beri hiç test edilmemiş bir doji kutusu (5m–1d) olmalı. Aynı test (40 coin, 2025–26):

| | İşlem | Ort. R | Toplam R | PF | 2025 / 2026 | Çeyrek |
|---|---|---|---|---|---|---|
| Şartsız (önceki bot) | 303 | +0.351 | 106.4 | 1.72 | +0.30 / +0.40 | 7/8 |
| **Taze doji var** | 245 | **+0.444** | **108.8** | **1.94** | +0.40 / +0.48 | **8/8** |
| Taze doji yok (elenenler) | 80 | +0.070 | 5.6 | 1.14 | −0.01 / +0.13 | 3/8 |
| Dürbün + taze doji | 193 | +0.501 | 96.7 | 2.11 | +0.45 / +0.54 | 8/8 |
| At nalı + taze doji | 72 | +0.267 | 19.2 | 1.55 | | 5/8 |

Doji oranı %5 / %20, eski at nalı tanımı, 24 saat bekleme ve Mustafa'nın tarifiyle de (−0.03R → +0.19R) aynı yönde.
Doji zaman dilimi: 5m +0.36R, 15m +0.56R, 30m ve üstü +0.28R. Tek başına doji kutusu formasyon olarak +0.25R (eklenmedi).
`MUSTAFA_DOJI=0.1` (varsayılan), `0` = kapalı.

**Likidite + 5m doji (2026-12-13, varsayılan):** bölgede en az 2 taze eşit tepe (short) / eşit dip (long) olmalı
(stop havuzu: iki pivot arasındaki fark ≤ %0,1, oluştuktan sonra fiyat dokunmamış) ve taze dojilerden biri 5m olmalı.
Geri test (80 coin 2025-26, ChoCh kutuda + bias + hacim + denge):

| | İşlem | Ort. R | Stop oranı | Yeni 40 coin | Artı çeyrek | Toplam R |
|---|---|---|---|---|---|---|
| Şartsız | 301 | +0.26 | %46 | +0.28 | 5/8 | 78 |
| Eşit tepe/dip ≥ 2 | 151 | +0.59 | %42 | +0.66 | 6/8 | 88 |
| 5m doji | 224 | +0.43 | %42 | +0.49 | 5/8 | 96 |
| **İkisi birlikte** | 106 | **+0.83** | **%38** | **+1.04** | **8/8** | 88 |

| + uç mum hacmi ≥ 1× (`MUSTAFA_UC_HACIM=1.0`, varsayılan kapalı) | 73 | +1.01 | %33 | +1.19 | 8/8 | 74 |

`MUSTAFA_ESIT=0`, `MUSTAFA_DOJI_ZORUNLU=` (boş) ve `MUSTAFA_UC_HACIM=0` ile kapatılır.

**Görülmemiş 40 coinle sağlama (2026-12-11):** Yukarıdaki ayarların hepsi aynı 40 coinde seçildi. Hiç kullanılmamış
40 yeni coinle (TON, PENDLE, ORDI, GALA, RUNE, WIF, CAKE, …, aynı tarih aralığı, aynı filtreler) tekrarlandı:

| | Eski 40 coin | Yeni 40 coin | 80 coin birlikte |
|---|---|---|---|
| Dürbün + at nalı (önceki varsayılan) | 303 işlem +0.351R | 249 işlem **+0.027R** | 573 işlem +0.201R |
| Dürbün + at nalı + taze doji | 245 +0.444R | 201 +0.005R | 458 +0.235R |
| Sadece dürbün | 242 +0.385R | 199 +0.092R | 456 +0.253R |
| **Sadece dürbün + taze doji (yeni varsayılan)** | 193 +0.501R | 159 +0.094R | 360 **+0.305R**, PF 1.62, 8/8 çeyrek |
| Eski bot (24 saat bekleme, eski at nalı) | — | 238 −0.005R | |

Sonuç: yeni coinlerde kazanç çok daha küçük (+0.09R civarı). Eski 40 coindeki sonuçların bir kısmı o coinlere uyum.
At nalı iki sette de ortalamayı düşürdüğü için kapatıldı (`MUSTAFA_FORMASYON=durbun,nal` ile açılır).
Taze doji yeni coinlerde ne katkı ne zarar. 80 coinde en iyi birleşim olduğu için kaldı.
Gerçek para öncesi kâğıt üzerinde uzun takip şart.

**At nalı seviyesi (2026-12-12):** At nalı burada bir kutu değil, bölgenin içindeki bir seviye: renkleri sırayla
değişen 4 mumun (K-Y-K-Y / Y-K-Y-K) üst üste binen gövdeleri, iğneler sayılmaz. Bot, kırılım anında bölgede test edilmemiş
at nalı seviyesi (5m-1h) olup olmadığına bakar. Geri test (80 coin, 2025-26, dürbün + taze doji, filtreler açık):

| | İşlem | Ort. R | 2025 / 2026 | PF | Çeyrek |
|---|---|---|---|---|---|
| Bölgede taze at nalı seviyesi var | 287 | **+0.26** | +0.24 / +0.28 | 1.52 | 7/8 |
| Yok | 295 | +0.09 | −0.07 / +0.21 | 1.17 | 5/8 |

Eski 40 coin +0.37 / +0.07, yeni 40 coin +0.14 / +0.10. En çok 30m (+0.59) ve 1h (+0.37) kutularda fark ediyor.
`MUSTAFA_NAL_SEVIYE=isaret` (varsayılan, mesajda gösterilir), `sart` (yoksa emir verilmez; toplam R 104 → 74), `0` kapalı.
4 mumluk at nalı formasyon kutusu tanımları (KutuBot, TradingView, kenarlar uzun) hiçbir zaman diliminde artı vermedi.

**Bias / yol:** `MUSTAFA_BIAS=bosyapi` (varsayılan; tüm şartlarla 106 işlem +0.83R, toplam 88R). `bos` = sadece günlük boşaltılmış bölge: 31 işlem +1.23R, toplam 38R. İşlem coinin büyük zaman dilimindeki yolunda olmalı:
1. *Günlük boşaltılmış bölge:* gövdesi 14 günlük ortalama mum boyunun 1.25 katından büyük günlük mumun çıktığı bölge
   (önceki günün iğneden iğneye aralığı + güçlü mumun açılışı). Fiyat 60 gün içinde bu bölgeye dönerse bias o hareketin
   yönüdür: aşağı boşaltılan bölgeye yükselen fiyat → short, yukarı boşaltılan bölgeye düşen fiyat → long.
2. Bölge yoksa *4h piyasa yapısı:* son kapanışla kırılan pivot (3+3 mum) tepe ise yukarı, dip ise aşağı.

Geri test (80 coin, 2025-26, dürbün + taze doji + hacim + denge; yeni 40 coin dışarıda bırakılmış test):

| Bias | İşlem | Ort. R | Eski 40 / yeni 40 coin | PF | Çeyrek |
|---|---|---|---|---|---|
| Yok | 1361 | +0.08 | +0.12 / +0.04 | 1.15 | 7/8 |
| 4h EMA50 (eski) | 622 | +0.18 | +0.23 / +0.11 | 1.33 | 6/8 |
| 4h piyasa yapısı | 713 | +0.21 | +0.27 / +0.14 | 1.39 | 7/8 |
| **Boşaltılmış bölge, yoksa 4h yapı** | 673 | **+0.24** | +0.29 / +0.19 | 1.45 | 7/8 |
| Sadece boşaltılmış bölge yönünde (`bos`) | 306 | +0.39 | +0.44 / +0.32 | – | – |
| Boşaltılmış bölgeye ters | ~300 | ≈0 | | | |

Parametre taraması (k 1.0–2.0, hafıza 30–120 gün): 1.25–1.5 / 30–60 gün aralığında sonuç benzer, k=2'de bölge çok
azalıyor. Pahalı/ucuz bölge (aralığın üst/alt yarısı), haftalık yapı ve günlük EMA'lar bias olarak işe yaramadı.
Emir mesajında "🧭 Bias (yol)" satırı görünür. Eski davranış `MUSTAFA_BIAS=ema`.

**BTC'den bağımsız yön (2026-12-11):** `MUSTAFA_TREND=serbest` (varsayılan). BTC'nin yönü işlemi engellemez: formasyon,
ChoCh ve coinin kendi 4h trendi varsa BTC düşerken long, yükselirken short alınır. BTC ters ise emir mesajına uyarı eklenir.
Geri test (80 coin, dürbün + taze doji): BTC+coin şartıyla 360 işlem +0.31R; serbestte 523 işlem +0.18R, toplam 93R.
BTC'ye ters longlar 43 işlem +0.07R, ters shortlar 117 işlem −0.15R. Eski davranış `MUSTAFA_TREND=ikisi`.
Panelin `.env`'e yazdığı `ikisi` ve `durbun,nal` değerleri ilk açılışta bir kez `serbest` ve `durbun` yapılır.
| Önce likidite alınsın (24 saatlik dip/tepe süpürülsün) | daha kötü | eklenmedi |
| Fiyat kutunun derinine girsin | tutarsız | eklenmedi |
| BTC sıkışmış / aralığın ortasında iken girme | tutarsız | eklenmedi |
| İlerlemeyen işlemi 12 saatte kapat | fark yok | eklenmedi |
| Onay 30m kapanışla (15m yerine) | aynı | eklenmedi |
| Kutu flip (kırılan kutudan ters yönde işlem) | tek kutuda her yıl zararda (−0.055R); çakışmada +0.072R ama normal kurulumlardan zayıf | eklenmedi |

2-6 Aralık tekrarı (146 coin): eski (kenar, TP 1/2/3R) 44 işlem +14.8R; kenar + iz 44 işlem +20.0R; ic2 + iz 22 işlem
+35.7R (açık pozisyonlar son fiyatla). İz süren stopta işlemler daha uzun açık kalır; cüzdan borsadaki stopu kâğıt
botla birlikte taşır (TP emri konmaz).
`DERS=1`: stop olan her işleme `DERS_SAAT` (24) saat sonra bakılır; sahibine "📚 Ders" mesajı gider: stoptan önce
lehe ne kadar gitti, TP1/TP2'ye ulaştı mı ve ulaştıysa kaç R'lik stop gerekirdi, giriş hangi seviyede olsaydı
stop yemezdi; sonuç dört sınıftan biri (yarı yolda döndü / stop dar / giriş erken / yön yanlış). Günlük özette
birikmiş sınıf sayıları, "stop 1.5R/2R olsaydı kaç stop TP1'e ulaşırdı" ve BTC ters/aynı işlemlerin toplam R'si
gelir. Bu sadece stoplara bakar; ayarları otomatik değiştirmez, öneriler geri testle doğrulanmalı.

| 30m/45m/1h, TP 1/2/3R | İlk 100 coin | Yeni 100 coin |
|---|---|---|
| LONG, BTC yükselişte | +0,08R (2020-23 +0,06 / 2024-26 +0,09) | +0,04R (+0,04 / +0,05) |
| LONG, BTC düşüşte (alınmaz) | -0,05R | -0,06R |
| SHORT (hepsi) | +0,11R | +0,12R |
| Aynı yönde rastgele long / short | -0,06 / 0,00R | -0,09 / +0,02R |

Confirme zaman dilimi formasyona göre (`MUSTAFA_CONF=orantili`): 30m-4h çakışmaları 15m'de, 6h/12h/1d çakışmaları 1h'de, 1w 4h'de confirme edilir. 6h-1d çakışmaları 1h confirme ile +0,07R (her iki coin grubunda), 15m confirme ile yalnızca +0,01..+0,03R. Tüm zaman dilimleri birlikte (30m..1d) en iyisi: SHORT ilk 100 coin +0,13R, yeni 100 coin +0,13R; LONG +0,03 / +0,01R; toplam R sadece 30m/45m/1h'ye göre ~%37 daha fazla. Sadece 30m/45m/1h (gruptaki kripto botunun sinyal zaman dilimleri) ile SHORT: ilk 100 coin TP 1/2/3R +0,11R, 3R hedef +0,15R; yeni 100 coin +0,12R / +0,17R (aynı yönde rastgele +0,01..+0,04R). Tek TP 0,5R (`MUSTAFA_CIKIS=bot`, gruptaki botun yönetimi) başarı ~%71 ama işlem başı yalnızca +0,03R.

## MTF modeli (`MODEL=mtf`, BASLAT_MTF.bat)

Gruptaki altın botlarının (LEO 5dk / ORION 15dk) mantığı kriptoya uyarlandı: yön günlük trendden (coin ve BTC aynı yönde), giriş 15m dürbünden (sonraki mumun açılışı), stop son 6 adet 4h mumunun tepesi/dibi ötesi, TP 0,5/1/1,5/2R (her birinde 1/4), TP2'de stop girişe. En fazla 10 açık pozisyon, coin başına bir. Mesajlar botların biçiminde (`MTF #N – SEMBOL – SELL – 15DK`).

Geri test (100 coin 2020-26, `mtf_test.py`): TP1'e ulaşma ~%67 (grubun oranı) ama işlem başı ~-0,03R; aynı kurallarla rastgele giriş de aynı sonucu veriyor. Altında (2025-12 → 2026-11) +0,03R. Karşılaştırma için çalıştırılır.

## Kutu modeli (`MODEL=kutu`): Mustafa'nın yöntemi

Video ve grup mesajlarındaki kurallar:

1. 4h ve 1d'de dürbün veya at nalı (gövde ihlali yok) → kutu: yükselişte en düşük iğne → gövde çizgisi, düşüşte tersi. 4h'de ayrıca trend + BTC aynı yönde + ılımlı geri çekilme.
2. Fiyat kutuya geri döner (4h: 12 mum, 1d: 10 gün içinde).
3. **Confirme kutunun içinde:** 15m'de formasyon yönünde ChoCh; kırılan seviye kutunun içinde ve ChoCh mumu kutunun içinde kapanmalı. İlk ChoCh kutunun dışında gelirse kurulum iptal.
4. Giriş ChoCh mumunun kapanışı. Safe stop: kutunun dibi ya da dokunuştan sonraki en dip iğne (manipülasyon iğnesi) hangisi aşağıdaysa.
5. Hedef grubun kuralı: **girişten 2× formasyon boyu** (`KUTU_CIKIS=boyyarim` ile TP1 1× boyda %50 + stop girişe, TP2 2× boy).

Geri test (100 coin, 2020-2026, `kutu_arastirma.py`):

| | İşlem | Tamamı 2× boyda | TP1 1× / TP2 2× boy | Mustafa 1/2/3R | Rastgele |
|---|---|---|---|---|---|
| 4h + filtre + kutu içi confirme | 529 | +0,19R (2020-23 +0,22 / 2024-26 +0,17) | +0,12R | +0,03R | +0,02R |
| 1d + kutu içi confirme | 925 | +0,19R (+0,32 / +0,12) | +0,11R | -0,01R | +0,08R |
| Kutu içi şartı olmadan (4h + filtre) | 2.363 | +0,06R | | -0,02R | |
| 1h / 2h / 6h kutu içi | | -0,07 / -0,07 / -0,18R | | | |

Ek kural taraması (2. ve 3. dönüşler, ChoCh süresi, kutu içi toleransı, stop yeri, 1d filtresi, çıkış türleri, 8h/12h/3d, pivot 3/3 ve 8/8; ~260 kombinasyon, seçim 2020-23, sınama 2024-26): 2024-26'da da tutan iyileştirme çıkmadı, kurallar aynı kaldı. Çıkışta tamamı 2× boyda (b2) iki dönemde de en iyisi.

**Portföy testi** (canlı kodun kendisiyle, 100 coin 2020-2026, en fazla 20 açık, coin başına bir): 1.333 işlem, işlem başı +0,18R; yıllık toplam R: 2020 +8, 2021 +81, 2022 +26, 2023 +14, 2024 -14, 2025 +78, 2026 +47. İşlem başı risk %0,5'te en büyük düşüş ~%19, %1'de ~%35, %2'de ~%59. Önerilen risk %0,5-1 (`KASA` ve `RISK_YUZDE` ile mesajda pozisyon büyüklüğü yazılır).

**Yeni coinlerde sınama** (kuralların hiç görmediği 100 coin daha, 2020-2026): kutu modeli canlı ayarla işlem başı +0,02R (4h +0,06R, 1d -0,01R); 4h + filtre + kutu içi +0,07R (2020-23 +0,11 / 2024-26 +0,04; rastgele -0,11). 1h, 2h, 6h, 12h, 1d yeni coinlerde de sıfır civarı ya da ekside. Kalite modeli yeni coinlerde de +0,13R (2020-23 +0,14 / 2024-26 +0,12): en sağlam model.

Kutu içi confirme şartı 4h ve 1d'de sonucu belirgin iyileştiriyor; 1h-6h'de iyileştirmiyor. Fib 0.5 ve hacim onayı ek şart olarak denendi, işlem sayısını çok düşürüyor ve tutarlı fark yaratmıyor (eklenmedi).

## Kalite modeli (`MODEL=kalite`): araştırmayla bulunan model

**Sağlamlık sınaması:** aynı filtreler ve aynı geri test girişiyle dürbün yerine rastgele 4 mum kullanıldığında da sonuç artıda (2× boy hedef: rastgele +0,16R, dürbün +0,22R; 2024-26: +0,17R / +0,19R). Kârın çoğu trend + BTC + geri çekilme + hacim + gövde çizgisine geri test girişinden geliyor; dürbün üstüne ~0,05R ekliyor. `python backtest.py VERI --model test --entry kapanis --kalite --formasyon rastgele`

`arastirma.py` 2020'den beri 100 coinde oluşan her dürbün ve at nalının oluştuğu andaki özelliklerini ve sonucunu çıkarır. Kurallar sadece 2020–2023 verisine bakılarak seçildi, 2024–2026'da dokunulmadan sınandı.

**Giriş şartları (dördü birden):**
1. Coinin trendi işlem yönünde: kapanış EMA50'nin doğru tarafında ve EMA50'nin eğimi aynı yönde.
2. BTC aynı yönde: 4h kapanışı EMA200'e göre.
3. Ilımlı geri çekilme sonrası: formasyondan önceki 20 mumdaki hareket −1 ile +2 ATR arasında.
4. Hacim: formasyonun son mumunda hacim, önceki 20 mumun ortalamasına eşit ya da üstünde.

**İşlem:** Formasyon kapanınca piyasa girişi, stop 1,5 ATR. Hedef yok: +1R'de stop girişe çekilir, sonra her +1R'de 1R kaydırılır.

**Geri test** (100 coin, %0,1 komisyon dahil):

| | İşlem | İşlem başı | Yıllara göre toplam R |
|---|---|---|---|
| Dürbün, kaydırmalı stop | 1.547 | +0,19R | 20:+14 21:+15 22:+60 23:+44 24:+26 25:+81 26:+57 |
| Aynı giriş, filtresiz | 26.889 | −0,01R | |

Aynı koşullardaki rastgele mumlara göre dürbün işlem başına yaklaşık +0,06R daha iyi.

```bash
python backtest.py VERI --model hemen --kalite --exit kaydir
python arastirma.py VERI formasyonlar.csv
```
