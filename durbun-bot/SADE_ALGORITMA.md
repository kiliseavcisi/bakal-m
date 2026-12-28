# Dürbün Bot — algoritma ve hata kataloğu

Motor: `sade.py`. Ölçüm: `gecmis_test.py` (aynı kuralın bağımsız ikinci kodu). Önceki modeller `eski/` klasöründedir, bot onları kullanmaz.

**Yol:** hacimli kutu → çıkış → kutuya dönüş → ChoCh → BoS → giriş. Aynı kutulardan iki kurgu çalışır, ayrı ayrı sayılır. Bir adım eksikse işlem yok.

| | 8R kurgusu (`ana`) | Geniş stop kurgusu (`genis`) |
|---|---|---|
| ChoCh + BoS | 45m kutuda 45m, 1h-2d kutuda 1h, 3d-6d kutuda 4h, 1w-2w kutuda 1d mumda | 15 dakikalık mumda |
| Ek şart | alıcı-satıcı dengesi, coin trendi, sakin coin | güçlü trend (G2-G4) |
| Stop | ChoCh mumunun dibi − 1 ATR | girişten %12 |
| Hedef | 8R | 0,5R (fiyatta %6) |
| Yer (aynı anda açık işlem) | 10 | 5 |
| Risk (1000 USDT kasa) | iyi işlem 5, diğeri 2,5 USDT | 8 USDT |

## Adımlar

| # | Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|---|
| A1 | Coin listesi: hacme göre ilk TOP_N vadeli coin (dolara sabitler ve hisseler hariç), 6 saatte bir yenilenir | Binance | liste | Eski liste kullanılır; hiç yoksa tur atlanır, sahibine haber. Vadeli veri yoksa spota GEÇİLMEZ |
| A2 | Kutu: 45m, 90m, 1h, 2h, 3h, 4h, 5h, 6h, 8h, 9h, 10h, 12h, 16h, 18h, 1d, 36h, 2d, 3d, 4d, 5d, 6d, 1w, 10d, 2w kapanmış mumlarda. Binance'ten yalnız 15m, 1h, 4h ve 1d istenir, 24 dilim bot içinde 15m, 1h ve 1d'den toplanır (3d Binance'inkiyle aynı gün, 1w ve 2w pazartesi başlar). Dürbün (K-K-Y-Y) ve at nalı (K-Y-K-Y, 4. mum 3.'yü yutar) hepsinde; engulf (2. mum 1.'yi yutar) ve doji+engulf (dojinin tepesini kapanışla geçen dolu mum) 1d ve üstünde. Short'ta aynası. Tek doji kutu değildir | üst mumlar | kutu (alt, üst), yön | Coin atlanır, sayılır |
| A3 | Hacim: formasyonun son iki mumundan büyüğü > 1,5 × önceki 20 mumun ortalaması (en az 8 mum) | üst mumlar | hacim oranı | Az mum → kutu sayılmaz |
| A4 | Kırılım mumlarında (45m kutu → 45m; 1h-2d kutu → 1h; 3d-6d kutu → 4h; 1w, 10d, 2w kutu → 1d) sırayla: (1) kutudan yönünde çıkış **kapanışı**, (2) fiyat kutudan en çok 3 kutu boyu uzaklaşmışken kutuya **dönüş**, (3) **ChoCh:** son belirgin tepenin üstünde kapanış, (4) **BoS:** ChoCh'tan sonra oluşan yeni belirgin tepenin üstünde kapanış. Belirgin tepe: iki yanında 9 mum (4h ve 1d'de 3 mum). Kutu 16 üst mum yaşar | kırılım mumları | BoS mumu, ChoCh mumunun dibi | Uzak kenarın ötesinde kapanış, çok uzaklaşma ya da süre → kutu biter |
| A4b | Denge: son 4 kapanmış saatteki alıcı payı (2 × alıcı hacmi ÷ hacim − 1) eksi coinin son 720 saatteki payı, işlem yönünde. 0,06'yı geçiyorsa giriş BoS mumunda; geçmiyorsa her kırılım mumu kapanışında yeniden bakılır, geçtiği mumda girilir | 1h mumların alıcı hacmi | giriş mumu | Alıcı hacmi yok → işlem yok, yeniden denenir. Beklerken kutu biterse giriş yok |
| A5 | Stop: ChoCh yapan mumun dibi − 1 × ATR14 (kırılım diliminde, giriş mumunda ölçülür). Short'ta mumun tepesinin üstü | A4, A4b | stop | Giriş mumu ChoCh mumunun dibinden aşağıda kapandıysa, stop %0,3'ten yakın ya da %15'ten uzaksa → işlem yok |
| A6 | Coinin trendi: 4h EMA200 işlem yönünde | 4h mumlar | geçti / neden | Veri yok ya da bayat → işlem yok, yeniden denenir |
| A7 | Sakin coin: son 168 saatin ortalama mum boyu (tepe − dip, %) taranan coinler arasında alt yarıda | bütün coinlerin 1h mumları | sıra | Coinlerin yarısından azı ölçülebildi → işlem yok |
| A7b | Boy: coin en sakin çeyrekteyse VE BTC'nin 1h yapısı (son kırılan belirgin tepe ya da dip, 9 mum) işlem yönündeyse "iyi işlem" (risk payı 0,50), değilse 0,25 | A7, BTC 1h | risk payı | BTC verisi yok → 0,25 |
| A8 | Yer: 8R kurgusunda en çok 10, geniş stopta en çok 5 işlem, coinde iki kurgu birlikte 1. Aynı anda çok aday varsa önce 8R kurgusu, sonra kutusu en hacimli olan | adaylar | seçim | Yer yok → işlem yok |
| A9 | Giriş: giriş mumu kapanınca o anki fiyattan. Hedef stop mesafesinin 8 katı (geniş stopta 0,5 katı), tek parça | anlık fiyat | kayıt | Fiyat kapanıştan 0,25R'den (geniş stopta 0,1R) çok uzaksa → işlem yok |
| A10 | Takip (dakikada bir, 1m mumla): aynı mumda önce stop, sonra hedef. 14 günde bitmezse o anki fiyattan kapanır. Stop taşınmaz, ara satış yok | 1m mumlar | sonuç R | Veri yok → tur atlanır, kaldığı mumdan sürer |
| A11 | Kayıt, mesaj ve (cüzdan açıksa) borsa emri | A9, A10 | CSV, Telegram | Yazılamazsa sahibine uyarı |

Tarama 15 dakikada bir, mum kapanınca yapılır. Sonuçtan işlem başı (giriş + çıkış) %0,15 masraf ve long'da günde %0,03 fonlama düşülür.

**Geniş stop kurgusunun şartları** (kutu, hacim, yer, giriş ve takip yukarıdakiyle aynı):

| # | Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|---|
| G1 | A4'ün aynısı 15 dakikalık mumlarda, 9 mumluk tepeyle. Kutu en çok 9 gün yaşar. Denge şartı yok | 15m mumlar | BoS mumu | Kutu 9 günden yaşlıysa bakılmaz |
| G2 | Trend: coin 4h EMA200, BTC 4h EMA200 ve coinlerin en az %60'ı (1h EMA200'e göre) işlem yönünde | 4h ve 1h mumlar | geçti / neden | BTC verisi yok ya da listenin yarısından azı ölçüldü → işlem yok, yeniden denenir. 50 coinden azı ölçüldü → işlem yok |
| G3 | Trend yürüyor ama kaçmamış: 4h EMA50'den işlem yönünde en az %4, günlük EMA50'den en çok %20 uzakta | 4h ve 1d mumlar | geçti / neden | Coin çok yeni → işlem yok |
| G4 | Piyasa ısısı < 0,22. Isı: her coinde 4 saatte bir sanal giriş (stop %12, hedef 0,35R, 1h mum, en çok 336 saat, masraf 0,0125R); son 14 günde girilip son 7 günde kapananların aynı yöndeki ortalama R'si. 2 saatte bir yenilenir | bütün coinlerin 1h mumları | sayı | O yönde 500'den az sanal işlem → işlem yok |
| G5 | Stop girişin %12 ötesinde, hedef %6. Risk payı 0,80 | gerçek giriş fiyatı | stop, hedef | – |

## Borsa adımları (cüzdan açıksa)

| # | Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|---|
| B1 | Niyet: emir gitmeden önce "belirsiz" listesine yazılır, durum kaydedilir | A10 | kayıt | Kaydedilemezse 3. turda uyarı |
| B2 | Kontrol: acil durdurma yok, coinde pozisyon/emir yok, yer var (varsayılan 15 = 10 + 5), günlük zarar sınırı (kasanın %5'i) aşılmamış (gün başı ile şimdi, ikisi de açık kâr/zarar dahil); gerçek hesapta onay bu kural için verilmiş | hesap | izin | Emir yok, nedeni sahibine |
| B3 | Adet = kasa × risk × risk payı ÷ stop mesafesi. Kasa panelde yazılan sabit sayıdır (varsayılan 1000 USDT), hesapta bundan az para varsa hesaptaki para sayılır: 1R kazançla büyümez. Risk varsayılan %1, gerçek hesapta en çok %0,5; pay A7b ve G5'ten. Kaldıraç, tasfiye fiyatı stopun ötesinde kalacak kadar düşürülür | hesap | adet, kaldıraç | Adet küçükse emir yok |
| B4 | Hemen dolacak limit emir: o anki fiyatın en çok %0,3 (ya da 0,1R) ötesi. 15 dakikada dolmazsa silinir | B3 | emir no | Sonuç bilinmiyorsa B1 kaydı kalır, her turda emir kimliğiyle sorulur |
| B5 | **Stop, emir dolmadan hemen konur** (bot kapansa da borsada durur) | B4 | stop no | Konamazsa giriş emri geri çekilir: stopsuz emir beklemez |
| B6 | Dolunca hedef emri konur (tek hedef, pozisyonun tamamı) | dolum | hedef emri | Her turda yeniden denenir |
| B7 | 15 dakika geçti ya da kâğıttaki işlem bitti, borsada hâlâ dolmadı → emir silinir | A9 | – | Her turda yeniden denenir |
| B8 | Kapatma: önce giriş emri iptal edilir ve doğrulanır, sonra pozisyon kapatılır, sonra kalan emirler silinir | A9, /acil | "kapandı" | Borsada bir şey kaldıkça kayıt silinmez, her turda yeniden denenir |
| B9 | Pozisyon kapandıktan 1 dakika sonra borsadaki gerçek alış satışlar ve fonlama okunur, `canli_dolum_sade.csv` dosyasına yazılır, sahibine kâğıtla farkı söylenir | kapanan pozisyon | borsa giriş/çıkış fiyatı, net R | Liste eksikse artan aralıklarla yeniden sorulur; 24 saatte gelmezse eldekiyle, eksik diye yazılır. İşlemleri etkilemez |

## Geçmiş test

Veri: bugün listede olan 177 coin (hisse token'ları çıkarıldı), 2020 - Aralık 2026, Binance 15m mumları. Sonuçlar masraf ve fonlamadan sonradır, aynı anda en çok 10 (8R) + 5 (geniş stop) açık işlemle. Dolar: 1000 USDT sabit kasa, risk %1, yani işleme göre 2,5, 5 ya da 8 USDT.

| | 2020-2023 | 2024-2026 |
|---|---|---|
| **Kural (kutu_8)** | 2092 işlem, +2937$, en derin düşüş 182$ | 2314 işlem, +1936$, en derin düşüş 373$ |
| içinde 8R kurgusu | 1406 işlem, %31 kârda, +0,435R (t 4,3), +2292$ | 1443 işlem, %30 kârda, +0,253R (t 2,9), +1576$ |
| içinde geniş stop kurgusu | 686 işlem, %75 kârda, +0,118R (t 3,6), +645$ | 871 işlem, %70 kârda, +0,052R (t 1,5), +360$ |
| Önceki kural (kutu_7: 1w-2w kutunun ChoCh'u 4h'te) | 2101 işlem, +2810$, en derin düşüş 182$ | 2311 işlem, +2099$, en derin düşüş 355$ |
| Daha önceki kural (kutu_6: 8R'de 5 yer) | 1552 işlem, +1650$, en derin düşüş 121$ | 1631 işlem, +1447$, en derin düşüş 256$ |

| | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|
| 8R | +438$ | +568$ | +757$ | +502$ | +716$ | +217$ | +669$ |
| Geniş stop | veri yok | +393$ | +298$ | −31$ | +22$ | +170$ | +153$ |

Toplam 4406 işlem, +4873$; yılda ortalama 700$ kadar. Ortalama ay +59$, en kötü ay −148$, en iyi ay +329$, en kötü gün −48$; ayların %70'i artı. Günde 2 işlem çıkar (son 12 ayda 2,3). Art arda 25 kayıp görülmüştür (8R kurgusu tek başına 24, geniş stop 9). En iyi 60 işlem çıkarılınca +2490$ kalır. 8R kurgusunda stop ortancası %5,2, işlem ortalama 6,5 gün sürer; geniş stopta 2,7 gün. 8R kurgusunda aynı anda ortalama 7 işlem açıktır, 10 yer zamanın üçte birinde doludur.

Her ay o ayın en hacimli 200 coini tarandığında (sonradan kaldırılanlar dahil, botun gerçekte göreceği listeye en yakın ölçüm) aynı kural +4694$, en derin düşüş 307$: 2020-23 +2950$, 2024-26 +1744$ (kutu_7: +4329$, 344$). Kutu_7 ile ölçülen iki sayı: günlük %5 zarar sınırı kapanan işlemlere göre orada yedi yılda 26 girişi engelledi, aynı anda riske açılan para en çok 90$ oldu.

**Bir şart çıkarılınca** (iki kurgu birlikte):

| Çıkarılan | 2020-2023 | 2024-2026 |
|---|---|---|
| (kural) | +2937$, düşüş 182$ | +1936$, düşüş 373$ |
| Alıcı-satıcı dengesi (A4b) | +2618$, düşüş 184$ | +1812$, düşüş 337$ |
| Coin trendi (A6, G2) | +2305$, düşüş 320$ | +1515$, düşüş 290$ |
| Sakin coin (A7) | +1833$, düşüş 193$ | +1119$, düşüş 304$ |
| BTC trendi (G2) | +2867$, düşüş 192$ | +2279$, düşüş 293$ |
| Piyasa genişliği (G2) | +2955$, düşüş 168$ | +1702$, düşüş 333$ |
| Trend yürüyor (G3) | +2690$, düşüş 197$ | +1728$, düşüş 383$ |
| Kaçmamış (G3) | +2750$, düşüş 243$ | +1623$, düşüş 341$ |
| Piyasa ısısı (G4) | +2889$, düşüş 247$ | +2018$, düşüş 350$ |

En çok işe yarayan şart sakin coin, sonra coin trendi. BTC trendi ve piyasa ısısı şartlarının belirgin katkısı yok.

**Risk payı (A7b):** iyi işlem (coin en sakin çeyrekte, BTC 1h yapısı aynı yönde) +0,55 / +0,50R; diğerleri +0,33 / +0,15R.

**8R kurgusu, kutu dilimine göre:**

| Kutu | 2020-2023 | 2024-2026 |
|---|---|---|
| 45m, 90m | 73 işlem, +40$ | 78 işlem, +243$ |
| 1h - 4h | 289 işlem, +625$ | 316 işlem, +148$ |
| 5h - 18h | 677 işlem, +1312$ | 678 işlem, +486$ |
| 1d, 36h, 2d | 242 işlem, +229$ | 239 işlem, +504$ |
| 3d - 6d | 117 işlem, +76$ | 117 işlem, +115$ |
| 1w, 10d, 2w | 8 işlem, +9$ | 15 işlem, +80$ |

**Haftalık kutunun ChoCh'u 1 günlükte** (kutu_8): 1w, 10d ve 2w kutuda ChoCh ve BoS 4h yerine 1d mumda aranır. Aynı anda 10 + 5 yer, toplam dolar / en derin düşüş:

| Coinler | 4h (kutu_7) | yalnız 1w → 1d | 1w, 10d, 2w → 1d | fark t |
|---|---|---|---|---|
| Eldeki 177 | +4908$ / 355$ | +4923$ / 374$ | +4871$ / 373$ | −0,2 |
| Hiç kullanılmamış 284 | +4002$ / 316$ | +4061$ / 319$ | +4027$ / 314$ | +0,1 |
| Borsadan kaldırılmış 202 | +2054$ / 402$ | +1906$ / 434$ | +1825$ / 452$ | −1,3 |
| O ayın en hacimli 200'ü | +4329$ / 344$ | +4602$ / 343$ | +4694$ / 307$ | +1,7 |

Toplam kazanç şanstan ayrılacak kadar değişmiyor. Değişen işlem sayısı: bu kutulardan yedi yılda 109 yerine 23 işlem çıkar, çünkü günlük BoS seyrektir ve günlük ChoCh mumunun dibi çoğu zaman %15 stop sınırından uzaktır. İşlem başı ortalama +0,32R'den +1,01R'ye çıktı, ama 23 işlem kesin konuşmaya yetmez. Tepe genişliği 1, 2 ve 3 mum denendi, sonuç ayırt edilemedi; 4h ile aynı olan 3 seçildi. 6d kutu da 1d'ye alınınca 177 coinde toplam +4605$'a indi (−303$), 3d-6d kutular 4h'te kaldı.

**Denenip alınmayanlar:** yarım giriş, +2R'de öteki yarıyı eklemek (denge şartıyla birlikte aynı kazancı verdi, ama tek işlemde yazılan riskin 1,5 katı kaybedilebiliyor); 15m ve 30m kutular; hedefi parça parça almak; stopu girişe çekmek.

**Piyasadan giriş yerine geri dönüşe limit emir** (8R kurgusu tek başına, emir 24 saat bekler, 2020-2026):

| Giriş | Dolan emir | Toplam | En derin düşüş |
|---|---|---|---|
| **Piyasadan (kural)** | hepsi | +2103$ | 172$ |
| Kırılan BoS seviyesine | %80 | +1768$ | 194$ |
| Açık FVG'nin ortasına (FVG yoksa piyasadan) | %61 | +907$ | 308$ |
| Stopa giden yolun yarısına | %45 | +472$ | 460$ |
| Kutunun kenarına | %19 | −105$ | 466$ |
| Kutunun ortasına (fib 0,5) | %2 | −27$ | 260$ |

Stopu %0,3'ten yakın kalan dolumlar işlem sayılmadı (A5'teki en dar stop).

BoS seviyesine geri dönmeyen 307 işlem piyasadan girilince ortalama +0,93R verdi, dönen 1308 işlem +0,17R. Limit emir en iyi işlemleri kaçırıyor. Geniş stop kurgusunda fark yok (+1103$'a karşı +1121$).

**Bütün eski fikirler kutu_6 üstünde yeniden ölçüldü** (28 Aralık 2026, 674 değişiklik, iki kurgu birlikte, kural +3096$, düşüş 256$). Geçme şartı baştan kondu: iki dönemde de daha çok kâr, en çok %5 daha derin düşüş, farkın t'si en az 2.

| Değişiklik | Toplam | En derin düşüş |
|---|---|---|
| **Kural** | **+3096$** | **256$** |
| Hacim şartı yok | +2876$ | 233$ |
| Yalnız dürbün / yalnız at nalı | +2790$ / +2572$ | 240$ / 190$ |
| Tek doji de kutu sayılsın | +2330$ | 195$ |
| 15m / 30m kutular eklensin | +2960$ / +2991$ | 280$ / 232$ |
| Bütün teyitler 15m'de | +3093$ | 374$ |
| Başka dilimde de hacimli kutu şart | +2831$ | 241$ |
| Kutuda FVG şart | +2362$ | 193$ |
| FVG'nin kendisi kutu olsun | +2915$ | 330$ |
| Ters yönde kutu varsa alma | +1890$ | 197$ |
| Trend / sakinlik elemesi yok | +2330$ / +1635$ | 317$ / 207$ |
| Hedef 1R / 2R / 5R | +1408$ / +1610$ / +2400$ | 210$ / 185$ / 208$ |
| Yarısı 1R'de, kalanı 8R'de | +2082$ | 205$ |
| 2R görünce stop girişe | +2608$ | 240$ |
| Stop kutunun ucunda | +2096$ | 189$ |
| Mumlar TSİ gece yarısından | +2814$ | 263$ |
| 8R'de 10 açık işlem | +4908$ | 355$ |

5m teyit (40 coin, 2023-2026): 15m, 30m, 45m kutularda işlem başına −0,02 ile −0,18R arası, 1R'den 15R'ye bütün hedeflerde zararda (tepenin iki yanında 9 mum).

Dört değişiklik geçti: yalnız en sakin çeyrek, stopu %6'dan uzak olanı almamak, yalnız iyi paylı 8R işlemleri, riski iyi işlemlere kaydırmak (0,7 / 0,15). Aynı liste değiştirilmeden başka coinlerde ölçüldü (toplam / en derin düşüş):

| | Eldeki 177 | Hiç kullanılmamış 284 | Borsadan kaldırılmış 202 | O ayın en hacimli 200'ü |
|---|---|---|---|---|
| **Kural** | +3096$ / 256$ | +2413$ / 193$ | +987$ / 362$ | +3071$ / 245$ |
| Yalnız en sakin çeyrek | +3940$ / 253$ | +3110$ / 311$ | +1426$ / 412$ | +3555$ / 297$ |
| Stop en çok %6 | +3920$ / 229$ | +2430$ / 323$ | +916$ / 339$ | +3958$ / 294$ |
| Yalnız iyi paylı | +4034$ / 262$ | +3076$ / 284$ | +1530$ / 543$ | +3864$ / 265$ |
| Risk 0,7 / 0,15 | +3538$ / 262$ | +2375$ / 218$ | +890$ / 427$ | +3440$ / 283$ |
| 8R'de 10 açık işlem | +4908$ / 355$ | +4002$ / 316$ | +2054$ / 402$ | +4329$ / 344$ |

Hiçbiri öteki kümelerde bütün şartları sağlamadı; kural değişmedi. Son sütun botun gerçekte göreceği listeye en yakın olanı: her ay o ayın en hacimli 200 spot coini, sonradan kaldırılanlar dahil. Orada 2020-23 +2075$, 2024-26 +996$ ve yedi yılın hepsi artıda.

Formasyonun payı (8R, yer sınırı olmadan): dürbün, nal ve engulf kutuları işlem başına +0,27R, kurayla seçilmiş hacimli mumlardan yapılan kutular +0,16R (6 kura, farkın t'si 2,2).

**Hedef kutu boyuna göre değişsin mi** (kutu_7, 177 coin, taban +4908$ / düşüş 355$): hayır, küçük kutuda da 8R bırakmak daha iyi.

| 8R yalnız büyük kutuda, küçüğünde | Sınır 2h | Sınır 4h | Sınır 8h |
|---|---|---|---|
| küçük kutuya hiç girme | +4613$ | +4244$ | +4294$ |
| 1R | +4500$ | +3989$ | +3706$ |
| 2R | +4502$ | +4160$ | +3767$ |
| 3R | +4620$ | +4257$ | +4051$ |
| 5R | +4801$ | +4702$ | +4663$ |

**Küçük kutu + 5m ChoCh** (15m, 20m, 25m, 30m, 35m, 40m, 45m, 50m, 55m, 60m kutular; üçüncü kurgu, ayrı 5 yer, 2,5$ risk, coin başına tek işlem). Adaylar 40 coinde seçildi, 5m verisine hiç bakılmamış 24 coinde değiştirilmeden sınandı; sütunlar kurala eklenince toplamın değişimi:

| Kutu, stop, hedef | 40 coin | Yeni 24 coin |
|---|---|---|
| 20m, ChoCh mumunun altı, 2R | −333$ | −205$ |
| 35m + 50m, ChoCh mumunun altı, 2R | −1059$ | −602$ |
| 15m-60m, ChoCh mumunun altı, 1R | −3796$ | −1781$ |
| 15m-60m, ChoCh mumunun altı, 2R | −2619$ | −1848$ |
| 15m-60m, ChoCh mumunun altı, 3R | −1486$ | −1702$ |
| 15m-60m, yalnız iyi işlem, stop %3, 8R | +922$ | −79$ |
| 45m-60m, yalnız iyi işlem, stop kutunun ucunda, 8R | +804$ | −57$ |

Sebep masraf: bu kurguda stop ortancası %1,4, gidiş-dönüş %0,15 masraf işlem başına 0,11R eder; 2R hedefte sonuç da işlem başına −0,11R. Kurgu masraftan önce başa baş. Aynı kutular 15m teyitle 177 coinde denendi, en iyisi +546$ (t 1,3) ve daha derin düşüş. Eklenmedi.

**Küçük kutunun ChoCh'u kendi diliminden küçükte** (kutu_8, 177 coin, taban +4871$ / düşüş 373$; 8R, tepenin iki yanında 9 mum). Bugün 45m kutu 45m'de, 1h kutu 1h'te kırılım arar:

| Değişiklik | İşlem başı (sinyal) | Toplam / en derin düşüş | Fark (t) |
|---|---|---|---|
| 45m → 15m | +0,25R (183) → 0,00R (1874) | +4367$ / 304$ | −504$ (−1,4) |
| 1h → 15m | +0,19R (171) → +0,08R (2594) | +4589$ / 471$ | −282$ (−0,7) |
| 45m ve 1h → 15m | +0,05R (4468) | +4503$ / 390$ | −368$ (−0,7) |
| 45m, 90m, 1h → 15m | +0,07R (7459) | +4137$ / 378$ | −734$ (−1,3) |
| 45m - 4h → 15m | +0,12R (15917) | +4355$ / 476$ | −516$ (−0,7) |
| 45m → 30m | +0,24R (457) | +4608$ / 307$ | −263$ (−1,1) |

15m'de on kat sinyal çıkar, işlem başı kazanç erir. 45m-1h, 45m-3h ve 45m-4h kutularda 5 mumluk tepe ve 3R hedef de denendi, toplam artmadı. Farkların çoğu şanstan ayrılmıyor, ama iyileşen de yok: dilimler değişmedi.

**Coin sayısı** (28 Aralık 2026; 663 coin, sonradan kaldırılanlar dahil; liste her gün son 24 saatin spot hacmine göre yenilenir, sakinlik sırası, genişlik ve ısı o listeyle hesaplanır):

| Taranan coin | Toplam | 2020-23 / 2024-26 | En derin düşüş | İşlem |
|---|---|---|---|---|
| 50 | +3651$ | +2338$ / +1313$ | 292$ | 4063 |
| 100 | +4040$ | +2959$ / +1082$ | 247$ | 5589 |
| 120 | +4247$ | +3158$ / +1090$ | 306$ | 5871 |
| 150 | +4676$ | +3284$ / +1393$ | 330$ | 6106 |
| **200** | **+4508$** | +2951$ / +1557$ | 291$ | 6386 |

100 ile 200 arasındaki farkların hiçbiri şanstan ayrılmıyor (t en çok 0,8). Liste ayda bir ve son 30 günün hacmine göre kurulunca 300 coin +3788$, 200 coin +4329$. TOP_N 200 kaldı.

**Oynak coinler neden elenir (A7, yalnız 8R kurgusu):** her ayın en hacimli 200 coininde, sakinlik elemesinden önceki 8R sinyalleri:

| Coin | İşlem başına | 8R'ye ulaşan | Stop olan | Stop uzaklığı (ortanca) |
|---|---|---|---|---|
| En sakin çeyrek | +0,32R | %6,9 | %65 | %5,1 |
| İkinci çeyrek | +0,19R | %5,2 | %68 | %6,6 |
| Üçüncü çeyrek | +0,08R | %4,7 | %71 | %7,4 |
| En oynak çeyrek | −0,03R | %3,7 | %73 | %8,4 |

Stop da oynaklıkla genişlediği için büyük hareket daha çok R getirmez. Eleme kapatılınca toplam +4329$'dan +2763$'a iner. Oynak yarıda 4 stop ve 8 hedef (0,5R - 12R) denendi, iki dönemde de t'si 2'yi geçen ayar yok. Geniş stop kurgusunda bu eleme yoktur: en oynak çeyrekte de +0,07R (t 2,8) kazanır. Tersi, yalnız en sakin çeyrek: +6277$ ama düşüş 430$ (kurala göre kâr %39, düşüş %48 fazla), 177 coinlik kümede fark yok; alınmadı.

**Önceki kural (kutu_5):** tek kurgu, bütün kırılımlar 1h'te, 1700 işlem, +512R, %29 kârda, art arda 22 kayıp, düşüş 51R. Aynı en derin düşüşe (270$) göre yılda 322-462$ veriyordu ama işlem sayısı yarısıydı.

**Tepe genişliği** (önceki kuralda, 12h, 1d, 1w kutularında; sağda ve solda kaç mum):

| Tepe | İşlem | Kârlı | Toplam | En derin düşüş |
|---|---|---|---|---|
| 5 (kutu_2) | 1078 | %28 | +334R | 33R |
| 7 | 1030 | %30 | +399R | 30R |
| **9** | 982 | %33 | +485R | 29R |
| 12 | 929 | %33 | +409R | 30R |

9, sonuç görülerek seçildi; gerçek katkısı daha küçük olabilir. 4-8 saatlik kutularda iyileşme görülmedi, 2-6 günlüklerde görüldü.

**Stop yeri** (önceki kuralda, 5 mumluk tepe ve 12h, 1d, 1w kutularıyla ölçüldü, yalnız stop farklı):

| Stop | Mesafe | İşlem | Kârlı | Toplam | En derin düşüş |
|---|---|---|---|---|---|
| Dönüşten beri en dip − 0,5 ATR (kutu_1, önceki kural) | %6,6 | 930 | %36 | +313R | 26R |
| ChoCh mumunun dibi − 0,5 ATR | %3,8 | 1154 | %26 | +279R | 38R |
| ChoCh mumunun dibi − 1 ATR | %4,3 | 1110 | %27 | +318R | 34R |
| **ChoCh mumunun dibi − 1 ATR, dip BoS'tan önce kırıldıysa işlem yok (kutu_2)** | %4,4 | 1078 | %28 | +334R | 33R |

Dar stop kârı belirgin artırmaz: kazanan oranı düşer, düşüş biraz büyür. Düşüşe göre kazanç önceki kuralda daha iyiydi (12,2'ye karşı 10,2). Son şart, zarar eden 33 işlem görüldükten sonra eklendi.

**FVG** kurala girmedi (kutu_2 ile ölçüldü: +334R, düşüş 33R). BoS'un arkasındaki açık 1h FVG'nin ortasına emir, yoksa piyasadan giriş: +364R, düşüş 39R; emirlerin üçte biri dolmuyor. FVG'yi kutu, hedef, çıkış ya da stop yeri olarak kullanmak sonucu bozdu.

**Bu sayılara ne kadar güvenilir:**

- Kural, aynı veride denenen çok sayıda ayarın içinden seçildi. Canlı sonuç büyük olasılıkla daha düşük olur.
- Geniş stop kurgusunun son üç yıldaki kazancı şanstan ayırt edilemez (t 1,4). Ayrı sayılmasının bir nedeni bu.
- Önceki kuralda ölçüldü: kazancın bir kısmı kutudan gelmez, aynı coine aynı trendde rastgele saatte girmek de işlem başı +0,12 / +0,06R verdi.
- Yukarıdaki ana tablolarda listeden kalkmış coinler yok. Onlarla birlikte ölçülünce toplam aynı kaldı (+3071$), ama yalnız kalkmış coinlerde kâr üçte bire iniyor.
- Dolar sabit kasayla sayılmıştır: kazanınca risk büyümez, kaybedince küçülmez.

`gecmis_test.py esit`: bot kodu ile ölçüm kodu 59 coinde 3647 an için karşılaştırıldı; 2844 girişin, 11376 trend ve oynaklık ölçüsünün, 2457 sonucun hepsi aynı çıktı. Piyasa genişliği, ısısı ve BTC yapısı da rastgele 24 anda aynı.

## Yol haritası

| Aşama | Ne yapılır | Bitti sayılması için |
|---|---|---|
| 1 | Kural bota yazılır, testlerden geçer | Bu belgedeki testler ve `esit` hatasız |
| 2 | Demo hesap ve kâğıt birlikte çalışır, 1R = kasanın %1'i | İlk 20 işlemde gerçek dolum (B9) kâğıtla aynı; fark varsa nedeni bulunur |
| 3 | Demo sürer | 100 kapanan işlem, kurgu başına en az 50 (geçmişteki hızla 10 hafta) ve kötümser tahmin sıfırın üstünde. İkinci şart daha uzun sürebilir |
| 4 | Gerçek hesap, küçük riskle (1R = kasanın en çok %0,5'i) | 3. aşama geçilmeden panel açmaz |

Demo sürerken kural değiştirilmez; değişirse sayaç sıfırdan başlar. 3. aşama tutmazsa kural bırakılır.

## Hata kataloğu

| # | Alan | Hata | Önlem | Test (`tests/`) |
|---|---|---|---|---|
| 1 | Veri | Kapanmamış mumla formasyon/kırılım | Yalnız kapanmış mumlar | test_kapanmamis_mum |
| 2 | Veri | Mum eksik, geç ya da bozuk | Coin o saat içinde dakikada bir yeniden denenir (en çok 15 kez), diğerleri sürer | test_bayat_mum_islem_yok, test_veri_yok_coin_atlanir |
| 3 | Veri | Trend ya da oynaklık verisi yok / bayat | İşlem yok; aday kaybolmaz, o saat bitene kadar her dakika yeniden denenir | test_veri_yoksa_islem_yok_sonra_denenir |
| 4 | Ağ | Tek coinde hata bütün taramayı durdurur | Coin bazında yakalanır; %20'den çoğu hatalıysa sahibine saatte bir uyarı | test_veri_yok_coin_atlanir |
| 5 | Limit/ban | Binance 429/418 | `data.py` bütün istekleri durdurur; tarama kesilir, süre bitince aynı saat yeniden denenir | test_ban_taramayi_keser |
| 6 | Saat | Geç fark edilen sinyal | Yalnız son kapanan kırılım mumunun BoS'u işlem olur; daha eskisi olmaz | test_gec_sinyal |
| 7 | Saat | Bilgisayar uykudan kalkar | Takip kaldığı mumdan sürer (gerekirse 15m mumla) | test_takip_uyku_sonrasi_ve_kayit |
| 8 | Ayar | Yanlış coin sayısı / saat dilimi | Geçersizse varsayılan, log'a yazılır | test_ayar_hatali |
| 9 | Sırlar | Token log'a/ekrana düşer | Log'un son metninden (hata dökümü dahil) silinir; anahtar DPAPI ile saklanır | test_token_loga_yazilmaz |
| 10 | Yeniden başlatma | Aynı sinyal iki kez | `gorulen` anahtarı durum dosyasında | test_tarama_ve_ayni_sinyal_bir_kez |
| 11 | Yeniden başlatma | Durum dosyası bozuk | Yedeğe alınır, temiz başlanır, sahibine haber | test_bozuk_durum |
| 12 | Eşzamanlılık | İki bot aynı klasörde | İşletim sistemi dosya kilidi; ikinci bot başlamaz | test_iki_bot |
| 13 | Eşzamanlılık | Panel durum dosyasını yarım okur | Atomik yazma | test_guvenli_dosya.py |
| 14 | Sayısal | Stop sıfır / ters / aşırı | %0,3'ten yakın ya da %15'ten uzaksa işlem yok | test_stop_sinirlari |
| 15 | Sayısal | Aynı mumda stop ve TP | Önce stop sayılır | test_ayni_mumda_once_stop |
| 16 | Test↔canlı | Bot testten farklı davranır | `gecmis_test.py esit`: bot kodu ile bağımsız yazılmış ölçüm kodu aynı mumlarda karşılaştırılır (sonucu yukarıda) | test_olcum_kodu_ayni |
| 17 | Test↔canlı | Kâğıtta stop sabit, borsada taşınıyor | Cüzdan stopu taşımaz | test_cuzdan_tek_hedef |
| 18 | Kullanıcı | Eski bottan borsada pozisyon kaldı | Açılışta sahibine liste; bot dokunmaz | test_eski_pozisyon_uyarisi |
| 19 | Kullanıcı | Kural değişince eski gerçek hesap onayı yeni kurala da geçer | Onay kuralın adına bağlıdır. Eski onayla yalnız açık kalan işlemler izlenir, yeni emir verilmez | test_eski_onay_yeni_kurala_gecmez |
| 20 | Mesaj | Grafik çizilemez | Yazı olarak gider | test_grafik_hatasi |
| 21 | Veri | Listeden kalkan coinde açık kayıt | Bot **çalışırken** 3 gün boyunca hiç veri gelmezse kayıt silinir, sahibine haber; borsa kaydı kapatılır. Botun kapalı kaldığı süre sayılmaz | test_veri_gelmeyen_kayit, test_uzun_kapanis_kaydi_silmez |
| 22 | Eşzamanlılık | Borsada süre dolunca kapatma başarısız | `kapat` işareti, her turda yeniden denenir | test_cuzdan_sure_doldu_tekrar_dener |
| 23 | Kullanıcı | Panelde yanlış ayar | Kaydedilmez, alanın altında yazar | test_panel_ayar_kontrol |
| 24 | Kullanıcı | Kural değişti, eski sonuçlar yenisiyle toplanır | Eski sonuçlar arşive ayrılır; eski kuralla dolan işlem biter ama sayılmaz; dolmamış emirleri silinir | test_eski_sonuclar_arsivlenir, test_eski_kural_kaydi_sayilmaz, test_eski_emirler_silinir |
| 25 | Veri | Dolara sabit coin (RWUSD gibi) taranır | Adı USD ile biten coinler listeden çıkar | test_dolar_coinleri_yok |
| 28 | Saat | Tarama gecikir, fiyat kapanıştan uzaklaşır | Kapanıştan 0,25R'den çok uzaksa işlem yok | test_fiyat_kacti |
| 29 | Kullanıcı | "Neden almadık?" cevapsız kalır | BoS olup elenen her kutu nedeniyle 7 gün saklanır; bekleyen kutular aşamasıyla listelenir; taranmayan coin ayrıca söylenir | test_elenen_nedeni, test_izlenen_kutular, test_panel_neden_yok |
| 30 | Yeniden başlatma | Borsaya emir gitti, bot kaydedemeden kapandı: sahipsiz emir | B1: "belirsiz" kaydı; aynı kimlikli emir borsada varsa takibe alınır; botun sahipsiz emirleri 10 dakikada bir aranıp silinir | test_emir_hemen_kaydedilir, test_cuzdan_cift_kimlik, test_cuzdan_sahipsiz_emir |
| 31 | Ağ | Hedef emri konamaz, pozisyon hedefsiz kalır | Her turda yeniden denenir, sahibine bir kez haber | test_cuzdan_tp_tekrar_dener |
| 32 | Test↔canlı | Bot işlemi kapattı, borsada pozisyon açık kaldı | Bir sonraki turda piyasadan kapatılır | test_kagit_kapaninca_borsa_kapanir |
| 33 | Yeniden başlatma | Bot kapalıyken (uyku, elektrik, panel kapandı) dolan emir stopsuz kalır | B5: stop emirle birlikte; konamazsa emir de yok | test_stop_emirle_birlikte, test_stop_kabul_edilmezse_emir_yok, test_bot_kapaliyken_dolup_stop_oldu |
| 34 | Ağ | Emir gitti, yanıt da sorgu da gelmedi: bot unutur | B1/B4: belirsiz kaydı sonuç öğrenilene kadar her turda sorulur, o arada yer ve coin dolu sayılır | test_belirsiz_emir_bulunur, test_belirsiz_emir_yoksa_birakilir, test_borsa_sonucu_bilinmiyor_derse_takip_edilir |
| 35 | Ağ | İptal/kapatma başarısız ama "kapatıldı" denir | B8: borsadan doğrulanır, kalan varsa kayıt silinmez | test_acil_iptal_hatasi, test_kismi_dolumda_kapatma_sirasi, test_acil_panel |
| 36 | Limit/ban | Veri tarafındaki bekleme stop koymayı da durdurur | Stopsuz kayıtta ve kapatmada cüzdan veri beklemesini dinlemez | test_koruma_veri_beklemesini_dinlemez, test_yasakta_acilis |
| 37 | Yeniden başlatma | İlk bağlantı koparsa 10 dk hiçbir koruma yapılmaz | Borsada kaydı varken her turda yeniden bağlanılır | test_kayit_varken_hemen_baglanir |
| 38 | Veri | Kısa kopmada kalıcı olarak spot fiyata geçilir (borsa vadeli) | Otomatik geçiş yok; vadeli veri yoksa işlem yok, saatte bir haber | test_spota_gecmez, test_spot_ayari, test_liste_yoksa_haber |
| 39 | Ağ | "STOP KONULAMADI" mesajı kaybolur | Sahip mesajı kuyrukta bekler, ulaşana kadar her turda denenir; biçim hatasında düz yazı gider; hepsi log'a yazılır | test_sahip_mesaji_kuyrukta, test_sahip_mesaji_bicim_hatasi |
| 40 | Kullanıcı | Yüksek kaldıraçta tasfiye stoptan önce gelir | B3: kaldıraç stop mesafesine göre düşer | test_kaldirac_stopa_gore |
| 41 | Test↔canlı | Kâğıtta işlem bitti, borsada giriş emri hâlâ bekliyor | B7 | test_kagit_ilerledi_borsa_emri_silinir |
| 42 | Veri | Borsa "böyle emir yok" der, kayıt sonsuza kadar yer tutar | Pozisyon yoksa kayıt kapanır, varsa korumaları kurulur | test_emir_borsada_yok |
| 43 | Saat | Günlük zarar sınırı günün ilk emrinde başlar, sabahki zarar sayılmaz | Gün başı bakiyesi günün ilk turunda alınır | test_gun_basi_ilk_turda |
| 44 | Yeniden başlatma | Sonuç yazıldıktan hemen sonra kapanan bot aynı işlemi iki kez yazar | Aynı anahtar ikinci kez yazılmaz, durum hemen kaydedilir | test_sonuc_iki_kez_yazilmaz |
| 46 | Kullanıcı | Kazanmayan bot şansla gerçek hesaba geçer | En az 100 kapanan işlem (kurgu başına en az 50) ve kötümser tahmin sıfırın üstünde olmadan gerçek hesap açılmaz | test_gercek_hesap_sarti |
| 47 | Kullanıcı | "Neden aldık?" cevapsız | Ölçülen değerler mesajda ve panelde | test_neden_alindi |
| 48 | Kullanıcı | Bilgisayar uyur, kurulumlar kaçar, kimse bilmez | Bot çalışırken Windows'un kendiliğinden uyuması engellenir; 10 dakikadan uzun ara sahibine yazılır | test_ara_bildirilir |
| 49 | Kullanıcı | Program açıkken güncellenir, eski sürüm sessizce kalır | `EXE_OLUSTUR.bat` açık programı görürse durur, kopyalama hatasını söyler | elle (Windows) |
| 50 | Bağlantı | Parça doğru ama bota bağlı değil | `main` ve `tur` sahte borsa ve sahte veriyle uçtan uca çalıştırılır | test_uctan_uca.py |
| 51 | Limit/ban | Bot yasaklıyken kapanıp açılır, yasağı unutur, istek atar, yasak uzar | Yasağın bitişi `canli_yasak.json` dosyasına yazılır, açılışta okunur | test_yasak_yeniden_baslatmada_surer, test_yasak_acilista_beklenir |
| 52 | Limit/ban | Bazı istekler sınırlayıcıdan geçmez | Bütün piyasa verisi `data._get` üstünden gider | test_butun_istekler_sinirlayicidan |
| 53 | Mantık | Kutu bozulduktan, kutuya dönmeden ya da ChoCh olmadan BoS sayılır | A4 sırası zorunlu | test_kirilim_sirasi |
| 54 | Mantık | Bitmiş kutudan ikinci kez girilir | Bozulan, süresi dolan ya da BoS'u geçen kutu bir daha bakılmaz | test_bos_gectiyse_girilmez |
| 55 | Mantık | Oynaklık sırası az coinle hesaplanır, anlamsız çıkar | Listenin en az yarısının verisi yoksa işlem yok; TOP_N en az 50 | test_oynaklik_sirasi, test_ayar_hatali |
| 56 | Mantık | Aynı anda yerden çok aday: sırayı coin listesi belirler | Bütün coinler taranır, adaylar kutu hacmine göre sıralanır, en hacimliler alınır | test_en_hacimli_once |
| 57 | Veri | 2 haftalık kutu 224 gün geriye bakar, tek istek yetmez | Parça parça çekilir, sonra yalnız yeni mumlar. İstenen boy (15m 1000, 1h 1600, 4h 1600, 1d 720) en eski canlı kutuya yeter | test_uzun_gecmis_parcali, test_gecmis_boyu |
| 58 | Saat | Bot 10 günden uzun kapalı kaldı, takip baştaki mumları atlar | Eksik mumlar parça parça çekilir | test_uzun_aradan_sonra_takip |
| 59 | Test↔canlı | Tek hedefli işlemde borsaya pozisyonun üçte biri kadar hedef konur | Hedef sayısı kayıttan okunur | test_cuzdan_tek_hedef |
| 60 | Test↔canlı | Kâğıtta hemen girildi, borsada emir günlerce bekler | Fiyata yakın limit, 15 dakikada dolmazsa silinir | test_borsa_girisi |
| 61 | Ağ | Taramada çok coin hatalı, o anın sinyali kaybolur | Yalnız hatalı coinler dakikada bir yeniden denenir; art arda 20 coin hatalıysa tur kesilir. Coinin en son hangi ana kadar tarandığı tutulur: son bir saatin girişi sonraki taramada hâlâ yeni sayılır | test_cok_hata_yeniden_tarar, test_atlanan_tarama |
| 62 | Ayar | Eski `.env` dosyasındaki TP ve dilim ayarı yeni kuralı bozar | Kuralın sayıları ayarlanamaz, eski satırlar okunmaz | test_eski_ayarlar_kurali_bozmaz |
| 63 | Saat | Bilgisayarın saati yanlış: açık mum kapanmış sanılır ya da sinyal geç kalır | Binance saatiyle fark saatte bir ve bilgisayarın saati değişince ölçülür, bütün hesaplara eklenir | test_saat_farki, test_saat_degisince_yeniden_olculur, test_onbes_dakika_binance_saatiyle |
| 64 | Saat | Haftalık mum pazartesi kapanır, bot perşembeye kadar eskisini kullanır | Hafıza, son mumun açılışından sayılarak yenilenir | test_haftalik_mum_pazartesi_yenilenir |
| 65 | Kullanıcı | Gerçek hesapta pozisyon açıkken Demo seçilir: bot pozisyonu Demo'da bulamaz, "kapandı" sanır, bırakır | Her kayıt hesabını taşır. Panel hesap değişikliğini kabul etmez; ayar elle değişse bile bot eski hesaptaki işlem bitene kadar onu izler, yeni emir vermez | test_hesap_degisince_acik_islem_dusmez |
| 67 | Mantık | Stop, ChoCh mumu yerine başka bir mumun dibine konur | A4: dip yalnız ChoCh mumunda yazılır, sonraki mumlar değiştirmez | test_stop_choch_mumunda |
| 68 | Mantık | Fiyat BoS'tan önce ChoCh mumunun dibini kırar, BoS onun altında gelir: yön teyidi bozulmuştur, stop da anlamsız dar kalır | A5: işlem yok, nedeni yazılır | test_choch_dibi_kirilmis |
| 69 | Test↔canlı | Aynı mumda aynı hacimli iki formasyon: bot ile ölçüm kodu farklı kutuyu seçer | A2: iki kodda da sıra aynı (dürbün, at nalı, engulf, doji+engulf) | test_ayni_mumda_formasyon_sirasi |
| 66 | Limit/ban | Yasak sürerken açılan bot sahibine her dakika "bağlanamadı" yazar | Yasak bitene kadar sessizce beklenir; yalnız kalan süresi değişen hata yeniden yazılmaz | test_yasakta_acilis |
| 70 | Kullanıcı | Risk fazla: art arda kayıpta kasanın yarısı gider | Varsayılan %1. Gerçek hesapta %0,5'ten fazlası panelde kabul edilmez, ayar dosyasında yazsa da %0,5 uygulanır; Demo'da %1'in üstü mesajda uyarılır | test_risk_siniri, test_panel_risk_siniri |
| 71 | Mantık | Günlük zarar sınırı izole pozisyonun açık zararını görmez (`crossUnPnl` yalnız çapraz marjı sayar) | B2: açık kâr/zarar pozisyonlardan toplanır | test_acik_zarar_sayilir |
| 72 | Ağ | Açık zarar okunamaz, sınır yanlış hesaplanır | O tur yeni emir verilmez, sahibine nedeni yazılır; stop ve kapatma işleri sürer | test_acik_zarar_okunamazsa_emir_yok |
| 73 | Test↔canlı | Borsa kâğıttan kötü fiyata doldurur, kimse fark etmez | B9 | test_dolum_kaydi, test_panel_dolum_ozeti |
| 74 | Ağ | İşlem listesi geç gelir ya da eksiktir, yarım sonuç yazılır | B9: giriş ve çıkış adedi tamamlanana kadar yazılmaz; 24 saat sonra "eksik" diye yazılır | test_dolum_gec_gelir |
| 75 | Yeniden başlatma | Aynı dolum iki kez yazılır ya da kaybolur | Bekleyen kayıt durum dosyasında; yazılmış anahtar bir daha yazılmaz | test_dolum_kaydi |
| 76 | Limit/ban | İşlem listesi en çok 7 günlük istenir, işlem 14 gün sürer | 7'şer günlük parçalarla istenir | test_dolum_yedi_gunluk_parca |
| 77 | Veri | Binance'te olmayan dilimler başka günde başlar, bitmemiş ya da yarım mum kapanmış sayılır | Temel mumlardan sabit başlangıçla toplanır; süresi dolmamış grup atılır, baştaki yarım grup kullanılmaz | test_gunlukten_toplama, test_olcum_kodu_ayni |
| 78 | Limit/ban | Dilim sayısı arttıkça istek artar, Binance IP'yi yasaklar | Dilim sayısı isteği artırmaz: coin başına yalnız 15m, 1h, 4h, 1d. İlk taramadan sonra bir günde coin başına 127 istek, hepsi ağırlık 1; bir turda en çok 4 istek (200 coinde ağırlık 800, sınır 2400). Botun kendi bütçesi dakikada 1200; ilk açılışta geçmiş 5 dakika kadar sürede iner | test_dilim_istek_sayisi, test_hiz_siniri.py |
| 79 | Saat | 45m mum saat başında kapanmaz, saatlik tarama sinyali geç görür | 15 dakikada bir taranır | test_kirkbes_dakika_taramasi |
| 80 | Mantık | Saat başı dışındaki taramada bir önceki saatin 1h BoS'u yeniden açılır | Yalnız son taramadan sonra kapanan mumun girişi yenidir; aynı giriş `gorulen` listesiyle ikinci kez açılmaz | test_kirkbes_dakika_taramasi, test_tarama_ve_ayni_sinyal_bir_kez |
| 81 | Veri | 1h mumda alıcı hacmi yok ya da bozuk, denge yanlış çıkar | İşlem yok, coin yeniden denenir | test_alici_hacmi_yoksa_islem_yok |
| 82 | Yeniden başlatma | Denge bekleyen kutu unutulur ya da ikinci kez girilir | Bekleme durumu saklanmaz: her taramada mumlardan yeniden bulunur, dengenin geçtiği mum son kapanan mum değilse girilmez | test_denge_beklenir |
| 83 | Veri | Eski kutuda dengenin 720 saatlik geçmişi yetmez, sonuç değişir | 1h geçmişi 2 günlük, 4h geçmişi 2 haftalık kutunun ömrünü ve 720 saati birlikte kapsar (1d kırılımda denge 4h mumdan ölçülür). Yetmezse şart sağlanmamış sayılır | test_gecmis_boyu, test_denge_kapanmis_saatten |
| 84 | Mantık | 45m ya da 4h kırılım mumunda kapanmamış saatin dengesi kullanılır | Yalnız o ana kadar kapanmış son 1h mumun dengesi | test_denge_kapanmis_saatten |
| 85 | Mantık | Büyük kutunun 4h ya da 1d kırılım mumu yarım saatlerden toplanır, sahte tepe çıkar | 4h ve 1d mum Binance'in kendisinden istenir | test_buyuk_kutu_dort_saatte_kirilir, test_haftalik_kutu_gunlukte_kirilir |
| 86 | Sayısal | Kasa küçülür, sabit risk büyük kalır; hesap büyük, risk kasadan taşar | Risk, yazılan kasa ile hesaptaki paranın küçüğünden hesaplanır | test_sabit_risk |
| 87 | Ayar | Eski `.env` dosyasındaki sınır ("en fazla 5", sonra "en fazla 10") yeni kuralın emirlerini engeller, kâğıtta olan işlem borsada olmaz | Sınır yeni adla okunur (CUZDAN_YER, 15). Yeni ad yoksa eski CUZDAN_EN_COK'a bakılır: eski varsayılan 10 ise 15 sayılır, kullanıcı başka sayı yazdıysa o geçerlidir. CUZDAN_MAX_POZ okunmaz | test_eski_pozisyon_siniri_okunmaz, test_yer_siniri |
| 88 | Eşzamanlılık | İki kurgu aynı coinde işlem açar: tek yönlü hesapta pozisyonlar birbirine karışır | Coinde tek işlem, aynı anda gelirse 8R kurgusu önce | test_iki_kurgu_ayni_coin |
| 89 | Veri | BTC verisi gelmez | 8R kurgusu küçük riskle girer; geniş stop kurgusu girmez, yeniden denenir | test_btc_verisi_yok |
| 90 | Mantık | Piyasa genişliği ya da ısı az coinle hesaplanır | 50 coinden, listenin yarısından ya da 500 sanal işlemden az → işlem yok | test_genislik_ve_isi |
| 91 | Limit/ban | 15 dakikada bir tarama isteği artırır, Binance IP'yi yasaklar | Coin başına 15 dakikada tek istek (ağırlık 1); 1h, 4h ve 1d yalnız kendi mumu kapanınca | test_dilim_istek_sayisi |
| 92 | Kullanıcı | İki kurgunun R'leri toplanır, sonuç yanlış okunur (1R'ler farklı) | Kurgular ayrı sayılır, ortak toplam risk payıyla dolara çevrilir | test_kurgular_ayri_sayilir |
| 93 | Sayısal | Geniş stop kapanış fiyatına göre konur, gerçek mesafe %12 olmaz | Stop ve hedef gerçek giriş fiyatından hesaplanır | test_genis_kurgu |
| 94 | Kullanıcı | Günlük zarar sınırı büyük demo bakiyesinden hesaplanır, hiç çalışmaz | Sınır, risk gibi kasadan hesaplanır | test_gunluk_sinir_kasaya_gore |
| 95 | Mantık | Geniş stop kurgusunda eski kutunun 15m geçmişi yetmez, tepe yanlış bulunur | 9 günden yaşlı kutuya bakılmaz (1000 mum yeter) | test_genis_kurgu |
| 96 | Saat | Tarama 15 dakikadan uzun sürer ya da bir tarama atlanır, sinyal kaybolur | Tarama süresi log'a yazılır; son bir saatin girişi yeni sayılır, fiyat uzaklaşmışsa A9'da elenir | test_atlanan_tarama, test_fiyat_kacti |
| 97 | Veri | Hisse token'ı coin sanılıp taranır | Borsanın tür alanı ve isim listesi | test_hisse_taranmaz |
| 98 | Test↔canlı | Kırılım dilimlerinden birinin mumu taramaya verilmez, hiçbir coin taranamaz (kodlarken `esit` yakaladı) | Kırılım 15m, 45m, 1h, 4h ve 1d'de aranır, beşinin mumu her taramada hazırlanır | test_tarama_ve_ayni_sinyal_bir_kez, test_haftalik_kutu_gunlukte_kirilir |
| 99 | Saat | Gün bitmeden (TSİ 03:00'ten önce) günlük ChoCh ya da BoS sayılır, kapanışta geri alınır | Yalnız kapanmış 1d mum kullanılır, bitmemiş mum taramadan önce atılır | test_dilim_istek_sayisi, test_haftalik_kutu_gunlukte_kirilir |
| 100 | Veri | Yeni coinin günlük geçmişi kısa, belirgin tepe bulunamaz | İki yanında 3 kapanmış mum olan bir tepe yoksa ChoCh sayılmaz, işlem yok | test_haftalik_kutu_gunlukte_kirilir |

"elle" yazan satırın otomatik testi yok: **EKSİK**.
