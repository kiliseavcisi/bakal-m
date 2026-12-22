# Dürbün Bot

Binance USDT vadeli coinlerinde tek bir kurguyu arar, Telegram'a yazar ve kâğıt üstünde takip eder:

1. **Üst zaman diliminde formasyon** (4h, 6h, 12h, 1d, 1w): dürbün, at nalı ya da doji. Formasyon bir kutu verir.
2. **Kutu içi kırılım:** fiyat kutuya döner, alt zaman diliminde (4h için 15m, 6h/12h/1d için 1h, 1w için 4h) kutunun içindeki son tepe/dip kapanışla kırılır.
3. **Emir:** içerideki son iğneden kırılım hareketinin ucuna çekilen fib'in 0.5'ine limit. Seviye kutunun içinde değilse emir yok.
4. **Stop:** kutunun içindeki son iğnenin ötesi, biraz nefes payıyla; en az %1, en çok %12.
5. **TP:** 1R, 2R, 3R. Her birinde pozisyonun üçte biri kapanır.

**Büyük kutu baz:** fiyat daha büyük zaman diliminin kutusundaysa en büyük kutu yön verene kadar işlem yok, sonra yalnız onun yönünde işlem var.

Ayrıntı ve hata kataloğu: [SADE_ALGORITMA.md](SADE_ALGORITMA.md)

## ⭐ ne demek?

Bot varsayılan olarak bu kurguya uyan her kurulumu alır. Elemeden de geçenleri ⭐ ile işaretler: coin ve BTC işlem yönünde trendde, hareket güçlü ama kaçmamış, kutu ve kırılım hacimli.

Bu girişin geçmiş testi ⭐ ile birlikte henüz yapılmadı, sonuç kâğıtta görülecek. Önceki giriş (kutudan çıkınca kenara limit) ⭐ ile 2020-2026'da artıydı, elemesiz biraz eksiydi; ayrıntı `SADE_ALGORITMA.md`.

Borsaya sadece ⭐ işlemler gider. Panelde ⭐ ve diğerleri ayrı sayılır; diğerlerini istemiyorsan Ayarlar → Alınacak işlemler → "Sadece ⭐".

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
