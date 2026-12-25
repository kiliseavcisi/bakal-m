# Dürbün Bot

Binance USDT vadeli coinlerinde tek bir yolu arar, Telegram'a yazar ve kâğıt üstünde takip eder:

1. **Kutu:** büyük zaman diliminde (1h, 4h, 6h, 12h, 1d, 1w) dürbün, at nalı ya da doji.
2. **Kırılım:** küçük zaman diliminde (1h/4h için 15m, 6h/12h/1d için 1h, 1w için 4h) mum kutunun dışında kapanır. Yön budur.
3. **Eleme:** coin ve BTC işlem yönünde trendde, kutu ve kırılım hacimli, hareket güçlü ama kaçmamış. Fiyat daha büyük bir kutunun içindeyse o kutu da aynı yönde kırılmış olmalı.
4. **Giriş:** fiyat kutuya geri dönünce, üç ayrı şekilde:
   - **Kutuya değince:** kutunun kenarına limit emir. Stop formasyonun ucunun ötesi.
   - **Mum kapanışı:** mum kutuya iğne atıp dışında kapanır, kapanışta girilir. Stop iğnenin ötesi. Yalnız kâğıtta.
   - **Grup kurgusu:** fiyat kutudan çıkıp geri döner, kutudayken küçük zaman dilimi yeniden kutunun yönüne kırılır, o mumun kapanışında girilir. Stop kutudaki iğnenin ötesi. 1h kutular yalnız burada kullanılır. Yalnız kâğıtta.
5. **TP:** 1R, 2R, 3R. Her birinde pozisyonun üçte biri kapanır.

Bir şart eksikse işlem açılmaz; nedeni paneldeki **Neden almadık?** sekmesinde coin adıyla aranır (son 7 gün). Açılan işlemin nedeni Telegram mesajında ve panelde (satıra çift tık) yazar.

Kurallar, geçmiş test ve hata kataloğu: [SADE_ALGORITMA.md](SADE_ALGORITMA.md). **Kâr garantisi yok:** geçmiş testte iki dönem de artı, ama 2024-2026 sonucu şanstan ayırt edilecek kadar güçlü değil; cüzdanın varsayılan 5 yeriyle o dönemde kazanç sıfıra yakın (+0.01R).

## Kurulum (Windows)

1. python.org'dan Python kur ("Add Python to PATH" işaretli).
2. `EXE_OLUSTUR.bat`'a çift tıkla. `DurbunBot.exe` bu klasöre gelir.
3. Telegram token'ı al: Telegram'da **@BotFather**'ı aç → `/newbot` yaz → bota bir ad, sonra `bot` ile biten bir kullanıcı adı ver → verdiği `123456:ABC...` satırını kopyala. Bu token şifre gibidir, kimseye gönderme.
4. `DurbunBot.exe`'yi aç → Ayarlar: token'ı yapıştır, Telegram'da kendi botunu açıp bir mesaj at, **Chat ID'mi bul**, **Kaydet** → ▶ Başlat.

Exe yapmadan da çalışır: `PANEL.bat` (pencereli) ya da `KURULUM.bat` + `BASLAT.bat`.

**Bilmen gerekenler**

- Bilgisayar açık, internete bağlı ve uyanık olmalı. Bot çalışırken Windows'un kendiliğinden uyumasını engeller; laptop kapağını kapatırsan yine uyur. Bot kapalıyken doğan kurulum kaçar, 10 dakikadan uzun aradan sonra bot bunu sana yazar.
- Günlerce işlem çıkmaması normaldir. Geçmişte "Kutuya değince" girişinde iki dolan işlem arasında 46 gün boşluk olmuştur.
- Veri Binance vadeliden gelir. Vadeliye ulaşılamazsa bot işlem açmaz ve haber verir.

**Güncelleme:** önce programı kapat. Yeni dosyaları eskilerin üstüne kopyala, `EXE_OLUSTUR.bat`'ı yeniden çalıştır. `.env` ve `canli_*` dosyaların zip'te yoktur, silinmez.

## Cüzdan

Varsayılan kapalı, bot sadece kâğıt üstünde çalışır. Önce **Demo** ile dene. Borsaya yalnız "Kutuya değince" girişi gider. Stop emirle birlikte borsaya konur; borsa stopu kabul etmezse emir geri çekilir. Kaldıraç, tasfiye stoptan önce gelmeyecek kadar düşürülür. Gerçek hesap, borsaya sığacak en az 100 kapanan kâğıt işlem ve şansla açıklanamayacak bir kazanç olmadan yalnız yazılı onayla açılır; 100 işlem geçmişte 3,5 ay ile 14 ay arasında sürdü. Telegram'dan `/acil` botun borsadaki her şeyini kapatır, `/devam` yeniden açar.

## Dosyalar

| Dosya | İş |
|---|---|
| `sade.py` | Motor |
| `panel.py` | Pencereli program |
| `sade_grafik.py` | Emir grafiği |
| `cuzdan.py` | Binance bağlantısı |
| `gecmis_test.py` | Geçmiş test: `indir`, ölç, `esit` (bot koduyla karşılaştır) |
| `canli_islemler_sade.csv` | Kapanan işlemler |
| `eski/` | Önceki modeller ve araştırma; bot kullanmaz |

Testler: `python -m pytest tests`

Yatırım tavsiyesi değildir.
