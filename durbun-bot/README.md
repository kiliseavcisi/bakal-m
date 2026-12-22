# Dürbün Bot

Binance USDT vadeli coinlerinde tek bir kurguyu arar, Telegram'a yazar ve kâğıt üstünde takip eder:

1. **Üst zaman diliminde formasyon** (4h, 6h, 12h, 1d, 1w): dürbün, at nalı ya da doji. Formasyon bir kutu verir.
2. **Alt zaman diliminde kırılım:** 4h için 15m, 6h/12h/1d için 1h, 1w için 4h mumu kutunun dışında kapanır.
3. **Emir:** kırılan kutu kenarına limit.
4. **Stop:** formasyonun dibinin (short'ta tepesinin) %0.5 ötesi; en az %2, en çok %12.
5. **TP:** 1R, 2R, 3R. Her birinde pozisyonun üçte biri kapanır.

Ayrıntı ve hata kataloğu: [SADE_ALGORITMA.md](SADE_ALGORITMA.md)

## ⭐ ne demek?

Bot varsayılan olarak bu kurguya uyan her kurulumu alır. Elemeden de geçenleri ⭐ ile işaretler: coin ve BTC işlem yönünde trendde, hareket güçlü ama kaçmamış, kutu ve kırılım hacimli.

Geçmiş test (200 coin, 2020-2026, komisyon dahil):

| | 2020-23, işlem başı | 2024-26, işlem başı |
|---|---|---|
| ⭐ olmayanlar dahil hepsi | −0.03R | −0.03R |
| Sadece ⭐ | +0.14R (472 işlem) | +0.23R (605 işlem) |

Eleme olmadan kurgu biraz zarar ediyor. Bu yüzden borsaya sadece ⭐ işlemler gider. Panelde ⭐ ve diğerleri ayrı sayılır; ⭐ dışındakileri istemiyorsan Ayarlar → Alınacak işlemler → "Sadece ⭐".

## Kurulum (Windows)

1. python.org'dan Python kur ("Add Python to PATH" işaretli).
2. `EXE_OLUSTUR.bat`'a çift tıkla. `DurbunBot.exe` bu klasöre gelir.
3. `DurbunBot.exe`'yi aç → Ayarlar: Telegram token'ını yaz, botuna Telegram'dan bir mesaj at, **Chat ID'mi bul**, **Kaydet** → ▶ Başlat.

Exe yapmadan da çalışır: `PANEL.bat` (pencereli) ya da `KURULUM.bat` + `BASLAT.bat`.

**Güncelleme:** yeni dosyaları eskilerin üstüne kopyala, `EXE_OLUSTUR.bat`'ı yeniden çalıştır. `.env` ve `canli_*` dosyaların zip'te yoktur, silinmez.

## Cüzdan

Varsayılan kapalı, bot sadece kâğıt üstünde çalışır. Önce **Demo** ile dene. Gerçek hesap, en az 100 kapanan ⭐ kâğıt işlem ve işlem başı en az +0.10R olmadan yalnız yazılı onayla açılır. Telegram'dan `/acil` botun borsadaki her şeyini kapatır, `/devam` yeniden açar.

## Dosyalar

| Dosya | İş |
|---|---|
| `sade.py` | Motor |
| `panel.py` | Pencereli program |
| `sade_grafik.py` | Emir grafiği |
| `cuzdan.py` | Binance bağlantısı |
| `canli_islemler_sade.csv` | Kapanan işlemler |
| `ESKI_MODELLER.md`, `canli_test.py` | Önceki modeller ve araştırma; panelde yok |

Testler: `python -m pytest tests`

Yatırım tavsiyesi değildir.
