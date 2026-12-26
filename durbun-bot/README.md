# Dürbün Bot

Binance USDT vadeli coinlerinde hacimli kutu kurulumlarını arar, Telegram'a yazar ve kâğıt üstünde takip eder. Tek kural vardır:

1. **Kutu:** 45 dakikadan 2 haftaya 24 zaman diliminden birinde (45m, 90m, 1h, 2h, 3h, 4h, 5h, 6h, 8h, 9h, 10h, 12h, 16h, 18h, 1d, 36h, 2d, 3d, 4d, 5d, 6d, 1w, 10d, 2w) dürbün ya da at nalı; 1d ve üstünde engulf ve doji+engulf de olur. Kutunun son mumları önceki 20 mumun ortalamasından en az 1,5 kat hacimli olmalı. Tek doji kutu sayılmaz.
2. **Coin:** 4h EMA200'e göre işlem yönünde trendde ve taranan coinlerin sakin yarısında. BTC'ye bakılmaz.
3. **Kırılım (1h, 45m kutuda 45m):** fiyat kutudan yönünde çıkıp kapanır, kutuya geri döner, sonra ChoCh, sonra BoS gelir.
4. **Giriş:** BoS mumu kapanınca.
5. **Stop:** ChoCh yapan mumun dibinin 1 ATR altı (short'ta tepesinin üstü). Fiyat BoS'tan önce o dibi kırıp altında kaldıysa işlem yok.
6. **Hedef:** stop mesafesinin 8 katı, tek parça. Stop taşınmaz. 14 günde ikisi de gelmezse o anki fiyattan kapanır.
7. **En çok 5 açık işlem.** Yer azsa en hacimli kutu alınır.

Girişe yaklaşan kutular paneldeki **Bekleyen kutular** sekmesinde, elenenler nedeniyle **Neden almadık?** sekmesinde durur (son 7 gün). Açılan işlemin nedeni Telegram mesajında ve panelde (satıra çift tık) yazar.

Kurallar, geçmiş test, yol haritası ve hata kataloğu: [SADE_ALGORITMA.md](SADE_ALGORITMA.md). **Kâr garantisi yok.** Geçmiş testte 1700 işlemin %29'u kârla bitti, işlem başı ortalama +0,30R kaldı; art arda 22 kayıp ve 51R düşüş de oldu. İşlem başı risk %1 iken bu, kasanın %41'i kadar düşüş demektir.

## Kurulum (Windows)

1. python.org'dan Python kur ("Add Python to PATH" işaretli).
2. `EXE_OLUSTUR.bat`'a çift tıkla. `DurbunBot.exe` bu klasöre gelir.
3. Telegram token'ı al: Telegram'da **@BotFather**'ı aç → `/newbot` yaz → bota bir ad, sonra `bot` ile biten bir kullanıcı adı ver → verdiği `123456:ABC...` satırını kopyala. Bu token şifre gibidir, kimseye gönderme.
4. `DurbunBot.exe`'yi aç → Ayarlar: token'ı yapıştır, Telegram'da kendi botunu açıp bir mesaj at, **Chat ID'mi bul**, **Kaydet** → ▶ Başlat.

Exe yapmadan da çalışır: `PANEL.bat` (pencereli) ya da `KURULUM.bat` + `BASLAT.bat`.

**Bilmen gerekenler**

- Bilgisayar açık, internete bağlı ve uyanık olmalı. Bot çalışırken Windows'un kendiliğinden uyumasını engeller; laptop kapağını kapatırsan yine uyur. Bot kapalıyken doğan kurulum kaçar, 10 dakikadan uzun aradan sonra bot bunu sana yazar.
- Günlerce işlem çıkmaması normaldir. Geçmişte haftada ortalama 5 işlem çıktı.
- Veri Binance vadeliden gelir. Vadeliye ulaşılamazsa bot işlem açmaz ve haber verir.

**Güncelleme:** önce programı kapat. Yeni dosyaları eskilerin üstüne kopyala, `EXE_OLUSTUR.bat`'ı yeniden çalıştır. `.env` ve `canli_*` dosyaların zip'te yoktur, silinmez.

## Cüzdan

Varsayılan kapalı, bot sadece kâğıt üstünde çalışır. Önce **Demo** ile dene. Açılan her işlem borsaya o anki fiyata yakın limit emir olarak gider, 15 dakikada dolmazsa silinir. Varsayılan risk işlem başı kasanın %1'i (gerçek hesapta en çok %0,5), günlük zarar sınırı %5; sınıra açık işlemlerin zararı da girer. İşlem kapanınca borsadaki gerçek giriş, çıkış ve net sonuç `canli_dolum_sade.csv` dosyasına yazılır, panelde kâğıtla yan yana görünür. Stop emirle birlikte borsaya konur; borsa stopu kabul etmezse emir geri çekilir. Kaldıraç, tasfiye stoptan önce gelmeyecek kadar düşürülür. Gerçek hesap, en az 100 kapanan kâğıt işlem ve şansla açıklanamayacak bir kazanç olmadan açılmaz; 100 işlem geçmişteki hızla 5 ay sürer, şartın tutması daha uzun sürebilir. Telegram'dan `/acil` botun borsadaki her şeyini kapatır, `/devam` yeniden açar.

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
