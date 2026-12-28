# Dürbün Bot

Binance USDT vadeli coinlerinde hacimli kutu kurulumlarını arar, Telegram'a yazar ve kâğıt üstünde takip eder. Yol hep aynıdır: hacimli kutu, kutuya dönüş, ChoCh, BoS, giriş. Bu yoldan iki kurgu çalışır ve ayrı ayrı sayılır.

**Kutu (ikisinde de):** 45 dakikadan 2 haftaya 24 zaman diliminden birinde (45m, 90m, 1h, 2h, 3h, 4h, 5h, 6h, 8h, 9h, 10h, 12h, 16h, 18h, 1d, 36h, 2d, 3d, 4d, 5d, 6d, 1w, 10d, 2w) dürbün ya da at nalı; 1d ve üstünde engulf ve doji+engulf de olur. Kutunun son mumları önceki 20 mumun ortalamasından en az 1,5 kat hacimli olmalı. Tek doji kutu sayılmaz.

| | 8R kurgusu | Geniş stop kurgusu |
|---|---|---|
| ChoCh ve BoS | 45m kutuda 45m, 90m-2d kutuda 1h, 3d-6d kutuda 4h, 1w-2w kutuda 1d mumda | 15m mumda |
| Coin | 4h EMA200'e göre işlem yönünde ve taranan coinlerin sakin yarısında | coin, BTC ve coinlerin %60'ı işlem yönünde; trend yürüyor ama kaçmamış, piyasa aşırı ısınmamış |
| Giriş | BoS'ta, alıcı-satıcı dengesi işlem yönündeyse; değilse dengeyi bekler | BoS mumu kapanınca |
| Stop | ChoCh yapan mumun dibinin 1 ATR altı (short'ta tepesinin üstü) | girişin %12 ötesi |
| Hedef | stop mesafesinin 8 katı | %6 (0,5R) |
| Risk (kasa 1000 USDT, risk %1) | iyi işlemde 5, diğerinde 2,5 USDT | 8 USDT |

İyi işlem: coin en sakin çeyrekte ve BTC'nin 1h yapısı işlem yönünde. Aynı anda en çok 10 tane 8R, 5 tane geniş stop işlemi açık olur, bir coinde tek işlem. Stop taşınmaz, hedef tek parçadır, 14 günde ikisi de gelmezse o anki fiyattan kapanır. Risk yazdığın kasadan hesaplanır, kazandıkça büyümez.

Girişe yaklaşan kutular paneldeki **Bekleyen kutular** sekmesinde, elenenler nedeniyle **Neden almadık?** sekmesinde durur (son 7 gün). Açılan işlemin nedeni Telegram mesajında ve panelde (satıra çift tık) yazar.

Kurallar, geçmiş test, yol haritası ve hata kataloğu: [SADE_ALGORITMA.md](SADE_ALGORITMA.md). **Kâr garantisi yok.** Geçmiş testte (2020-2026, 1000 USDT kasa, risk %1) yılda ortalama 700 USDT kaldı; en derin düşüş 373, en kötü ay −148 USDT oldu, 8R kurgusunda art arda 24 kayıp görüldü. Canlı sonuç büyük olasılıkla daha düşük olur.

## Kurulum (Windows)

1. python.org'dan Python kur ("Add Python to PATH" işaretli).
2. `EXE_OLUSTUR.bat`'a çift tıkla. `DurbunBot.exe` bu klasöre gelir.
3. Telegram token'ı al: Telegram'da **@BotFather**'ı aç → `/newbot` yaz → bota bir ad, sonra `bot` ile biten bir kullanıcı adı ver → verdiği `123456:ABC...` satırını kopyala. Bu token şifre gibidir, kimseye gönderme.
4. `DurbunBot.exe`'yi aç → Ayarlar: token'ı yapıştır, Telegram'da kendi botunu açıp bir mesaj at, **Chat ID'mi bul**, **Kaydet** → ▶ Başlat.

Exe yapmadan da çalışır: `PANEL.bat` (pencereli) ya da `KURULUM.bat` + `BASLAT.bat`.

**Bilmen gerekenler**

- Bilgisayar açık, internete bağlı ve uyanık olmalı. Bot çalışırken Windows'un kendiliğinden uyumasını engeller; laptop kapağını kapatırsan yine uyur. Bot kapalıyken doğan kurulum kaçar, 10 dakikadan uzun aradan sonra bot bunu sana yazar.
- Bir iki gün işlem çıkmaması normaldir. Geçmişte günde ortalama 2 işlem çıktı.
- Veri Binance vadeliden gelir. Vadeliye ulaşılamazsa bot işlem açmaz ve haber verir.

**Güncelleme:** önce programı kapat. Yeni dosyaları eskilerin üstüne kopyala, `EXE_OLUSTUR.bat`'ı yeniden çalıştır. `.env` ve `canli_*` dosyaların zip'te yoktur, silinmez.

## Cüzdan

Varsayılan kapalı, bot sadece kâğıt üstünde çalışır. Önce **Demo** ile dene. Açılan her işlem borsaya o anki fiyata yakın limit emir olarak gider, 15 dakikada dolmazsa silinir. Varsayılan risk %1 (gerçek hesapta en çok %0,5), işleme göre bunun 0,25-0,8'i kullanılır; hepsi Ayarlar'daki kasadan hesaplanır. Günlük zarar sınırı kasanın %5'i; sınıra açık işlemlerin zararı da girer. İşlem kapanınca borsadaki gerçek giriş, çıkış ve net sonuç `canli_dolum_sade.csv` dosyasına yazılır, panelde kâğıtla yan yana görünür. Stop emirle birlikte borsaya konur; borsa stopu kabul etmezse emir geri çekilir. Kaldıraç, tasfiye stoptan önce gelmeyecek kadar düşürülür. Gerçek hesap, en az 100 kapanan kâğıt işlem (kurgu başına en az 50) ve şansla açıklanamayacak bir kazanç olmadan açılmaz; 100 işlem geçmişteki hızla 10 hafta sürer, şartın tutması daha uzun sürebilir. Telegram'dan `/acil` botun borsadaki her şeyini kapatır, `/devam` yeniden açar.

## Dosyalar

| Dosya | İş |
|---|---|
| `sade.py` | Motor |
| `panel.py` | Pencereli program |
| `sade_grafik.py` | İşlem grafiği |
| `cuzdan.py` | Binance bağlantısı |
| `gecmis_test.py` | Geçmiş test: `indir`, ölç, `esit` (bot koduyla karşılaştır) |
| `canli_islemler_sade.csv` | Kapanan işlemler (kâğıt) |
| `canli_dolum_sade.csv` | Borsadaki gerçek dolumlar |
| `eski/` | Önceki modeller ve araştırma; bot kullanmaz |

Testler: `python -m pytest tests`

Yatırım tavsiyesi değildir.
