# Dürbün Bot — algoritma ve hata kataloğu

Motor: `sade.py`. Ölçüm: `gecmis_test.py` (aynı kuralın bağımsız ikinci kodu). Önceki modeller `eski/` klasöründedir, bot onları kullanmaz.

**Yol:** hacimli kutu → çıkış → kutuya dönüş → ChoCh → BoS → giriş. 15 dakikadan 2 haftaya 99 zaman diliminde kutu aranır, hiçbir coin baştan elenmez. Kutu ters yönde kırılırsa ters yönün kutusu olur (A4c). 4 saat ve üstü kutuda ikinci bir giriş yolu daha vardır: ChoCh kutunun içinde, fiyat kutuya geri döner, sonra BoS (A4d). Bir de **emirli yol** vardır: ChoCh ve BoS kutuyla birlikte oluşur, bot dipten önceki tepeye Fibonacci çeker, 1 seviyesine emir yazar ve fiyatın gelmesini bekler (E1-E8). Girişler altı yere dağılır; her yerin kendi sayısı ve kendi sonucu vardır, biri ötekinin yerini yemez. Bir adım eksikse işlem yok.

| | 8R (`ana`) | Geniş stop (`genis`) | Küçük kutu (`kucuk`) | Her coin (`her`) | Kırılan kutu (`kirik`) |
|---|---|---|---|---|---|
| Kutu | 4h - 2w, 19 dilim | 45m - 2w, 24 dilim | 15m - 3h45, 15 dilim | öteki yerlere girmeyen her kutu (99 dilim) | ters yönde kırılmış kutu (69 dilim) |
| Coin | sakin yarı | hepsi, güçlü trendde (G2-G4) | en sakin çeyrek ve BTC'nin 1h yapısı aynı yönde | hepsi | hepsi |
| ChoCh + BoS | 4h-2d kutuda 1h, 3d-6d kutuda 4h, 1w-2w kutuda 1d mumda | 15 dakikalık mumda | 15m kutuda 5 dakikalık, ötekilerde 15 dakikalık mumda | kutunun boyuna göre, soldaki gibi | kutunun boyuna göre, soldaki gibi |
| Stop | ChoCh mumunun dibi − 1 ATR; geri dönüşlü yolda (A4d) geri dönüşün dibi − 0,25 ATR | girişten %12 | ChoCh mumunun dibi − 2 ATR, 15m kutuda − 4 ATR | kutunun boyuna göre, soldaki gibi | kutunun boyuna göre, soldaki gibi |
| Hedef | 8R | 0,5R (fiyatta %6) | 8R; aynı yönde büyük bir kutunun içindeyse 16R | küçük kutuda soldaki gibi, büyükte 8R | soldaki gibi |
| En uzun süre | 14 gün | 14 gün | 14 gün, 16R'de 30 gün | soldaki gibi | soldaki gibi |
| Yer (aynı anda açık işlem) | 10 | 5 | 5 | 5 | 5 |
| Risk (1000 USDT kasa) | iyi işlemde 7,3 ya da 2,4; diğerinde 3,6 ya da 1,2 USDT (A7c) | 8 USDT | 3,6 ya da 1,2 USDT | 3,6 ya da 1,2 USDT | 3,6 ya da 1,2 USDT |

Altı yerin açık işlemleri ve bekleyen emirleri birlikte kasanın en çok %10'unu riske atar (A8). Altıncı yer olan emirli yol aşağıda ayrı anlatılır.

## Adımlar

| # | Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|---|
| A1 | Coin listesi: hacme göre ilk TOP_N vadeli coin (dolara sabitler ve hisseler hariç), 6 saatte bir yenilenir | Binance | liste | Eski liste kullanılır; hiç yoksa tur atlanır, sahibine haber. Vadeli veri yoksa spota GEÇİLMEZ |
| A2 | Kutu, kapanmış mumlarda. **Küçük:** 15m, 30m, 45m, 1h, 75m, 90m, 105m, 2h, 135m, 150m, 165m, 3h, 195m, 210m, 225m. **Büyük:** 4h, 5h, 6h, 8h, 9h, 10h, 12h, 16h, 18h, 1d, 36h, 2d, 3d, 4d, 5d, 6d, 1w, 10d, 2w. **Ara:** 7h, 11h, 13h, 14h, 15h, 17h, 19h'ten 23h'e her saat, 25h'ten 30h'e her saat, 32h, 33h, 34h, 38h, 40h, 42h, 44h, 46h, 52h, 56h, 60h, 64h, 68h, 8d, 9d, 11d, 12d, 13d. **5 dakikanın katları:** 20m'den 235m'ye 5'er dakika arayla (15'in katları zaten küçükte). Binance'ten yalnız 5m, 15m, 1h, 4h ve 1d istenir, 99 dilim bot içinde bunlardan toplanır (3d Binance'inkiyle aynı gün, 1w ve 2w pazartesi başlar, ötekiler 1 Ocak 1970'ten sayılır). Dürbün (K-K-Y-Y) ve at nalı (K-Y-K-Y, 4. mum 3.'yü yutar) hepsinde; engulf (2. mum 1.'yi yutar) ve doji+engulf (dojinin tepesini kapanışla geçen dolu mum) 1d ve üstünde. Short'ta aynası. Tek doji kutu değildir | üst mumlar | kutu (alt, üst), yön | Coin atlanır, sayılır |
| A2b | **Engulf tek başına kutu değildir.** Engulf ve doji+engulf kutusundan giriş ancak onu destekleyen bir dürbün ya da at nalı varsa olur. Destekleyen kutu: aynı yönde, hacimli (A3), dilimi bu kutununkinin 1/8'i ile 1,5 katı arasında, kapanışı bu kutunun kapanışından en çok 4 üst mum önce ile giriş anı arasında (en çok 70 gün önce) ve ikisinden kısa olanın en az yarısı kadar örtüşüyor. Bakılan dilimler 1 saatin katlarıdır; kutu 8 saatten küçükse 15 dakikanın katları da sayılır. Her yolda geçerlidir | A2-A3 kutuları, giriş anı | destek var / yok | Destek yok → o kutudan giriş yok, aynı anda giriş veren başka kutu varsa o alınır |
| A3 | Hacim: formasyonun son iki mumundan büyüğü > 1,5 × önceki 20 mumun ortalaması (en az 8 mum) | üst mumlar | hacim oranı | Az mum → kutu sayılmaz |
| A4 | Kırılım mumlarında (15m, 20m ve 25m kutu → 5m; 30m-235m kutu → 15m; 4h-68h kutu → 1h; 3d-6d kutu → 4h; 1w ve üstü kutu → 1d) sırayla: (1) kutudan yönünde çıkış **kapanışı**, (2) fiyat kutudan en çok 3 kutu boyu uzaklaşmışken kutuya **dönüş**, (3) **ChoCh:** son belirgin tepenin üstünde kapanış, (4) **BoS:** ChoCh'tan sonra oluşan yeni belirgin tepenin üstünde kapanış. Belirgin tepe: iki yanında 9 mum (4h ve 1d'de 3 mum). Kutu 16 üst mum yaşar | kırılım mumları | BoS mumu, ChoCh mumunun dibi | Uzak kenarın ötesinde kapanış, çok uzaklaşma ya da süre → kutu biter |
| A4b | Denge: son 4 kapanmış saatteki alıcı payı (2 × alıcı hacmi ÷ hacim − 1) eksi coinin son 720 saatteki payı, işlem yönünde. 0,06'yı geçiyorsa giriş BoS mumunda; geçmiyorsa her kırılım mumu kapanışında yeniden bakılır, geçtiği mumda girilir | 1h mumların alıcı hacmi | giriş mumu | Alıcı hacmi yok → işlem yok, yeniden denenir. Beklerken kutu biterse giriş yok |
| A4c | Kırılan kutu: A4'te kutunun ömrü sürerken bir kırılım mumu uzak kenarın ötesinde **kapandıysa** kutu biter ve aynı fiyat aralığı ters yönün kutusu olur (long kutusu aşağı kırıldı → short kutusu). O kapanış yeni kutunun çıkışıdır (A4 adım 1). Sonrası A4, A4b, A5 ve A5b'nin aynısıdır: dönüş, ChoCh, BoS, denge, stop, hedef. Yeni ömür kırılımdan başlar, 16 üst mum sürer. 5 dakikanın katlarında kırılan kutu aranmaz | kutu, kırılım mumları | ters yönde kutu | Yalnız iğneyle geçti, kapanmadı → kırılmış sayılmaz. İlk ömür bittikten sonra kırıldı → sayılmaz. Kırılan kutu bir kez daha kırılırsa biter, üçüncü kez dönmez |
| A4d | **Geri dönüşlü yol** (ikinci giriş yolu, yalnız 4 saat ve üstü, kırılmamış kutuda; A4 ile aynı kırılım mumlarında, ondan bağımsız çalışır): (1) çıkış kapanışı ve kutuya dönüş A4'teki gibi, (2) dönüşten beri en derin dip izlenir, (3) **ChoCh:** son belirgin tepenin üstünde kapanış; tepenin iki yanında 5 mum (4h ve 1d'de 3) vardır ve tepe kutunun içindedir ya da kenarını en çok çeyrek kutu boyu geçer, (4) **geri dönüş:** sonraki bir mumun dibi kutuya girer ya da kenarına çeyrek kutu boyu yaklaşır, (5) **BoS:** ChoCh'tan geri dönüşe kadar görülen en yüksek noktanın üstünde kapanış. İki kırılım da şarttır. Denge A4b'deki gibi aranır | kırılım mumları, 1h alıcı hacmi | BoS mumu, geri dönüşün dibi | ChoCh'tan sonra en derin dip kırıldı → ChoCh silinir, 3. adıma dönülür. Kutunun uzağındaki tepe kırıldı → ChoCh sayılmaz, yeni tepe beklenir. Geri dönüş olmadan yükseldi → BoS sayılmaz, bu yoldan giriş yok. Denge beklerken geri dönüşün dibi kırıldı, uzak kenarın ötesinde kapandı ya da süre doldu → biter |
| A5 | Stop: ChoCh yapan mumun dibi − 1 × ATR14, 30m-235m kutuda − 2 × ATR14, 5m kırılımda − 4 × ATR14 (kırılım diliminde, giriş mumunda ölçülür). A4d'de geri dönüşün dibi − 0,25 × ATR14. Short'ta mumun tepesinin üstü | A4, A4b | stop | Giriş mumu ChoCh mumunun dibinden aşağıda kapandıysa, stop %0,3'ten yakın ya da %15'ten uzaksa → işlem yok |
| A5b | İç içe kutu: 4 saatten küçük kutunun girişinde, onu içine alan büyük kutu var mı. Büyük kutu: en az 4h, küçüğün en az 4 katı dilimde, aynı yönde, hacimli (A3), 16 üst mumluk ömrü sürüyor, kendi kırılım mumunda uzak kenarının ötesinde kapanış yok ve küçük kutunun en az yarısını kaplıyor | A2-A3 kutuları | hedef 16R ve 30 gün; yoksa 8R ve 14 gün | Büyük kutu bulunamadı → 8R |
| A5c | Karşı kutu: işlemin önünde, kâr yönünde, ters yönün kutusu var mı. Sayılan kutu: 1h - 1w dilimde (5 dakikanın katları hariç), dilimi sinyal kutusununkiyle aynı ya da büyük, hacimli (A3), giriş anında 16 üst mumluk ömrü sürüyor ve 1h mumda uzak kenarının ötesinde kapanış yok. Uzaklık: girişten kutunun yakın kenarına, stop mesafesi (R) cinsinden; 1R'den yakın olanlar atlanır, kalanların en yakını alınır. Geniş stopta bakılmaz | A2-A3 kutuları, 1h mumlar, A5 | uzaklık (R); kutu yoksa "önü açık" | Günlük mum yoksa ölçülemedi sayılır, A7c'deki soru 0 olur |
| A5d | **Hedef baskın karşı kutunun önünde:** long'da önündeki satıcı kutusunun alt kenarından, short'ta alıcı kutusunun üst kenarından 0,1R önce. Baskın kutu: ters yönde, 1h - 1w arası (1 saatin katı) dilimde, dört formasyondan biri, hacmi ortalamanın en az 3 katı, kenarı girişten en az 1,5R uzakta, 16 üst mumluk ömrü sürüyor ve 1h mumda uzak kenarının ötesinde kapanış yok. En yakını alınır, hedef 16R'den uzağa düşerse 16R olur. Geniş stopta bakılmaz | A2-A3 kutuları, 1h mumlar, A5 | hedef (R) | Uygun kutu yok → A5b'deki hedef (8R ya da 16R) |
| A6 | Coinin trendi: 4h EMA200 işlem yönünde | 4h mumlar | geçti / neden | Veri yok ya da bayat → işlem yok, yeniden denenir |
| A7 | Sakinlik: son 168 saatin ortalama mum boyu (tepe − dip, %) taranan coinler arasında kaçıncı sırada. BTC yapısı: 1h mumda son kırılan belirgin tepe ya da dip (9 mum) | bütün coinlerin 1h mumları, BTC 1h | sıra, yön | Coinlerin yarısından azı ölçülebildi → işlem yok, yeniden denenir. BTC verisi yok → "aynı yönde değil" sayılır |
| A7b | Yer: büyük kutu ve coin sakin yarıdaysa `ana`; kırılan kutu (A4c) hangi coin ve boyda olursa olsun `kirik`; küçük kutu, coin en sakin çeyrekte ve BTC aynı yöndeyse `kucuk`; kalan her şey (oynak coin, ara dilim, 5 dakikanın katları, BTC'si ters küçük kutu) `her`. Temel risk payı `ana`da en sakin çeyrek + BTC aynı yönde ise 0,50, kalan her girişte 0,25 | A7, kutunun dilimi | yer, temel pay | – |
| A7c | Risk işleme göre değişir. Geniş stop dışındaki her girişe dört soru, her evet 1 puan: (1) büyük bir kutunun içinde mi (A5b; 4 saat ve üstü kutuda bakılmaz, 0 puan), (2) önü açık mı: 1R ile 2R arasında karşı kutu yok (A5c), (3) BTC'nin 1h yapısı işlem yönünde mi, (4) coin sakin yarıda mı. 3-4 puan: temel pay × 1,45. 0-2 puan: temel pay × 0,48. Giriş, stop, hedef ve yer değişmez | A5b, A5c, A7, A7b | risk payı 0,12 - 0,73 | Cevaplanamayan soru 0 sayılır: veri eksiği riski büyütmez |
| A8 | Boş yer: 8R'de en çok 10, emirli yolda 10 (bekleyen emir de sayılır), öteki dördünde 5'er işlem, coinde altısı birlikte 1 (iki giriş yolu aynı yerleri kullanır, aynı kutuda ikisi birden açılmaz). Aynı anda çok aday varsa sıra 8R, geniş stop, küçük kutu, her coin, kırılan kutu, emirli; aynı yerde kutusu en hacimli olan önce. **Toplam risk:** açık işlemlerin risk payları (eski kuraldan kalanlar dahil) ile yeni pay birlikte en çok 10, yani risk %1 iken kasanın %10'u. Risk %1'den büyük yazıldıysa sınır aynı oranda küçülür | adaylar, açık kayıtlar | seçim | Yer yok ya da sınır aşılacak → işlem yok, nedeni yazılır. Başka yere taşmaz, pay sığsın diye küçültülmez |
| A9 | Giriş: giriş mumu kapanınca o anki fiyattan. Hedef A5d'deki karşı kutu, yoksa stop mesafesinin 8 katı (A5b'de 16, geniş stopta 0,5 katı), tek parça | anlık fiyat | kayıt | Fiyat kapanıştan 0,25R'den (geniş stopta 0,1R) çok uzaksa → işlem yok |
| A10 | Takip (dakikada bir, 1m mumla): aynı mumda önce stop, sonra 2R kontrolü (A10b), sonra hedef. 14 günde (16R hedefte 30 günde) bitmezse o anki fiyattan kapanır. Stop taşınmaz, ara satış yok | 1m mumlar | sonuç R | Veri yok → tur atlanır, kaldığı mumdan sürer |
| A10b | **2R'de BTC'ye bakış.** Hedefi 2R'den uzak her işlemde (geniş stop dışında) fiyat 2R'yi ilk gördüğü anda BTC'nin 1h yapısı okunur: o ana kadar kapanmış son 1h mumda son kırılan belirgin tepe ya da dip (iki yanında 5 mum). İşleme tersse 2R'de kapanır. Aynı yönde ya da belirsizse işlem hedefine bırakılır ve BTC'ye bir daha bakılmaz | BTC 1h mumlar, A10 | "BTC TERS 2R" ya da hedefe devam | BTC mumu yok ya da bayat → o işlemin takibi o tur atlanır, veri gelince kaldığı mumdan sürer; borsadaki stop ve hedef emri yerinde durur |
| A11 | Kayıt, mesaj ve (cüzdan açıksa) borsa emri | A9, A10 | CSV, Telegram | Yazılamazsa sahibine uyarı |

Tarama 5 dakikada bir, mum kapanınca yapılır; saat dilimi kapanmamış mumlara bakılmaz, o dilimde yeni giriş çıkmaz. Sonuçtan işlem başı (giriş + çıkış) %0,15 masraf ve long'da günde %0,03 fonlama düşülür.

**Emirli yolun adımları** (hacim, yer, toplam risk ve takip yukarıdakiyle aynı). Coin trendi (A6), alıcı-satıcı dengesi (A4b), BTC, sakinlik ve risk soruları (A7-A7c) bu yolda **aranmaz**.

| # | Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|---|
| E1 | Kutu: dürbün ya da at nalı, 99 dilimin hepsinde (15m - 2w), hacimli (A3) | üst mumlar | kutu | Kutu yok → emir yok |
| E2 | **ChoCh ve BoS kutuyla birlikte.** Kırılım mumu: 15m-25m kutuda 5m, 30m-11h kutuda 15m, 12h-68h kutuda 1h, 3d-2w kutuda 4h; belirgin tepe ve dibin iki yanında 5 mum. Aramaya kutunun kapanışından iki üst mum önce başlanır, yani kırılım kutunun kendi mumları içinde olabilir. (1) **ChoCh:** yapı aşağıyken (ya da daha belli değilken) son belirgin tepenin üstünde kapanış, (2) **BoS:** sonra oluşan yeni tepenin **ve** kutunun üst kenarının üstünde kapanış; önce tepe, sonra kutu geçilirse ikincisi beklenir. Yapı, aramanın başından 80 kırılım mumu öncesinden okunur | kırılım mumları | BoS mumu | Arada son belirgin dip kırılırsa ChoCh silinir. Kutu kapandıktan sonra uzak kenarın ötesinde kapanış ya da 16 üst mum doldu → kutu biter |
| E3 | **Fibonacci aralığı**, kırılım mumunun iki katı mumlarda (10m, 30m, 2h, 8h). **0** = kutunun kapanışından 10 üst mum öncesinden emrin yazılacağı ana kadar görülen en derin dip. **1** = o dipten önceki son tepe: kendisiyle dip arasındaki hiçbir mumdan alçak olmayan ve bir önceki mumdan da alçak olmayan ilk mum, dipten en çok 60 mum geride. Kutu aralığın dışına taşıyorsa 0 kutunun alt, 1 üst kenarına çekilir. Short'ta aynası | kırılım mumları | 0 ve 1 | Tepe bulunamazsa ya da geçmiş mum yetmezse → emir yok |
| E4 | Emir 1 seviyesinde, stop −0,07'de (0'ın hemen ötesi) | E3 | emir, stop | Stop %0,3'ten yakın ya da %15'ten uzaksa → emir yok |
| E5 | Hedef: A5d'deki baskın karşı kutunun önü; burada kutu 16 mumda eskimez, 60 gün (dilimi büyükse 16 üst mum) içinde kırılana kadar sayılır. Uygun kutu yoksa 8R | A2-A3 kutuları, 1h mumlar | hedef (R) | 1h ya da günlük mum yoksa → emir yok, yeniden denenir |
| E6 | Emir, kutunun kapanışı ile BoS mumunun kapanışından geç olanında yazılır. Fiyat hâlâ emrin ötesinde (long'da üstünde) olmalı. Yazılan emir coini, 10 yerden birini ve 0,24 risk payını tutar; 4 saatten küçük kutuda pay 0,12'dir ve 10 yerin en çok 5'i bu kutulara gider. **Yol verme:** dolmamış emir varken aynı coinde öteki beş yoldan giriş çıkar ve bütün şartları geçerse emir silinir, giriş açılır | anlık fiyat, A8 | bekleyen emir | Fiyat emrin yerini geçmişse, coin doluysa, yer ya da risk yoksa → emir yok, nedeni yazılır |
| E6b | **Ters yönde yarım risk:** emir yazılırken açık işlemlerin ve bekleyen emirlerin risk payları toplanır, emirle aynı yöndekiler artı, ters yöndekiler eksi. Toplam sıfırın altındaysa yeni emrin payı yarıya iner (0,24 yerine 0,12; 4 saatten küçük kutuda 0,12 yerine 0,06). Pay bir kez belirlenir, sonra değişmez. Öteki beş yolda uygulanmaz | açık kayıtlar, E6'daki pay | risk payı | Açık kayıt yoksa ya da toplam sıfırsa → tam pay |
| E7 | Bekleme (dakikada bir, 1m mumla): fiyat emre değince dolmuş sayılır. Fiyat önce hedefe giderse ya da kutunun 16 üst mumluk ömrü biterse emir silinir | 1m mumlar | doldu / silindi | Veri yok → tur atlanır, kaldığı mumdan sürer. 3 gün veri gelmezse emir silinir |
| E8 | Dolduğu mumda yalnız stopa bakılır (hedefin dolmadan önce mi sonra mı görüldüğü bilinmez), sonrası A10 ve A10b: stop taşınmaz, dolduktan 14 gün sonra kapanır | 1m mumlar | sonuç R | - |

**Geniş stop kurgusunun şartları** (kutu, hacim, yer, giriş ve takip yukarıdakiyle aynı):

| # | Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|---|
| G1 | A4'ün aynısı 15 dakikalık mumlarda, 9 mumluk tepeyle, 24 dilimin kutusunda (büyük 19 dilim ve 45m, 90m, 1h, 2h, 3h). Kutu en çok 9 gün yaşar. Denge şartı yok | 15m mumlar | BoS mumu | Kutu 9 günden yaşlıysa bakılmaz |
| G2 | Trend: coin 4h EMA200, BTC 4h EMA200 ve coinlerin en az %60'ı (1h EMA200'e göre) işlem yönünde | 4h ve 1h mumlar | geçti / neden | BTC verisi yok ya da listenin yarısından azı ölçüldü → işlem yok, yeniden denenir. 50 coinden azı ölçüldü → işlem yok |
| G3 | Trend yürüyor ama kaçmamış: 4h EMA50'den işlem yönünde en az %4, günlük EMA50'den en çok %20 uzakta | 4h ve 1d mumlar | geçti / neden | Coin çok yeni → işlem yok |
| G4 | Piyasa ısısı < 0,22. Isı: her coinde 4 saatte bir sanal giriş (stop %12, hedef 0,35R, 1h mum, en çok 336 saat, masraf 0,0125R); son 14 günde girilip son 7 günde kapananların aynı yöndeki ortalama R'si. 2 saatte bir yenilenir | bütün coinlerin 1h mumları | sayı | O yönde 500'den az sanal işlem → işlem yok |
| G5 | Stop girişin %12 ötesinde, hedef %6. Risk payı 0,80 | gerçek giriş fiyatı | stop, hedef | – |

## Borsa adımları (cüzdan açıksa)

| # | Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|---|
| B1 | Niyet: emir gitmeden önce "belirsiz" listesine yazılır, durum kaydedilir | A10 | kayıt | Kaydedilemezse 3. turda uyarı |
| B2 | Kontrol: acil durdurma yok, coinde pozisyon/emir yok, yer var (varsayılan 40 = 10 + 5 + 5 + 5 + 5 + 10), günlük zarar sınırı (kasanın %5'i) aşılmamış (gün başı ile şimdi, ikisi de açık kâr/zarar dahil); gerçek hesapta onay bu kural için verilmiş | hesap | izin | Emir yok, nedeni sahibine |
| B2b | Toplam risk: borsadaki açık ve bekleyen işlemlerin riski (adet × stop mesafesi) ile yeni işleminki birlikte kasanın en çok %10'u. Sonucu bilinmeyen emir tam riskle sayılır | cüzdan kayıtları | izin | Emir yok, nedeni sahibine |
| B3 | Adet = kasa × risk × risk payı ÷ stop mesafesi. Kasa panelde yazılan sabit sayıdır (varsayılan 1000 USDT), hesapta bundan az para varsa hesaptaki para sayılır: 1R kazançla büyümez. Risk varsayılan %1, gerçek hesapta en çok %0,5; pay A7c ve G5'ten. Kaldıraç, tasfiye fiyatı stopun ötesinde kalacak kadar düşürülür | hesap | adet, kaldıraç | Adet küçükse emir yok |
| B4 | **Önce stop konur**: emir gitmeden, coindeki bütün pozisyonu kapatan stop borsaya yazılır (bot o anda kapansa da pozisyon stopsuz kalmaz) | B3 | stop no | Fiyat stopun ötesindeyse emir hiç gitmez. Borsa pozisyon yokken stop kabul etmezse ya da yanıt gelmezse stop B5'ten hemen sonra konur |
| B5 | Hemen dolacak limit emir: o anki fiyatın en çok %0,3 (ya da 0,1R) ötesi. 15 dakikada dolmazsa silinir. Emirden sonra stop hâlâ yoksa konur, konamazsa emir geri çekilir | B4 | emir no | Emir gitmezse B4'teki stop silinir. Sonuç bilinmiyorsa B1 kaydı kalır, her turda emir kimliğiyle sorulur; emir yoksa stop silinir, sahibine yazılır |
| B5b | Emirli yolda aynı emir E4'teki fiyata yazılır ve fiyatın gelmesini bekler; süresi E7'dedir. Stopu da birlikte konur (B4). Kâğıtta dolduktan 15 dakika sonra borsada hâlâ dolmadıysa silinir. Kâğıtta silinince borsadan da silinir. Günlük zarar sınırı aşılınca bekleyen emirler geri çekilir | E6, E7 | emir no | Silinemezse kayıt durur, her turda yeniden denenir |
| B6 | Dolunca hedef emri konur (tek hedef, pozisyonun tamamı) | dolum | hedef emri | Her turda yeniden denenir |
| B6b | Hedef emrinin yeri A10b'ye uyar: 2R daha görülmemişken BTC'nin 1h yapısı işleme tersse emir 2R'de, değilse son hedefte durur. BTC saat başında yön değiştirince eski hedef emri silinir, silindiği doğrulanır, kalan pozisyon kadar yenisi konur | kâğıttaki işlemin o anki hedefi | hedef emri | Silinemezse ya da liste okunamazsa hiçbir şey değişmez, sonraki tur yeniden denenir. Silinip yenisi konamazsa B6 gibi her turda denenir; stop bu sırada yerindedir. Kâğıt işlem 2R'de kapanıp borsadaki kaldıysa B8 ile piyasadan kapanır |
| B7 | 15 dakika geçti ya da kâğıttaki işlem bitti, borsada hâlâ dolmadı → emir silinir | A9 | – | Her turda yeniden denenir |
| B8 | Kapatma: önce giriş emri iptal edilir ve doğrulanır, sonra pozisyon kapatılır, sonra botun kendi emirleri (kimliği mh, ms, mt ile başlayanlar) silinir. "Pozisyon yok" yanıtına tek başına güvenilmez: takipte aradan en az 45 saniye geçen iki sorgu, kapatmada 1 saniye arayla iki sorgu ister | A9, /acil | "kapandı" | Borsada bir şey kaldıkça kayıt silinmez, her turda yeniden denenir; ikinci sorguya kadar stop durur |
| B9 | Pozisyon kapandıktan 1 dakika sonra borsadaki gerçek alış satışlar ve fonlama okunur, `canli_dolum_sade.csv` dosyasına yazılır, sahibine kâğıtla farkı söylenir | kapanan pozisyon | borsa giriş/çıkış fiyatı, net R | Liste eksikse artan aralıklarla yeniden sorulur; 24 saatte gelmezse eldekiyle, eksik diye yazılır. İşlemleri etkilemez |

## Geçmiş test

Veri: bugün listede olan 177 coin (hisse token'ları çıkarıldı), 2020 - Aralık 2026, Binance 5m ve 15m mumları. Sonuçlar masraf ve fonlamadan sonradır, aynı anda en çok 10 (8R) + 5 (geniş stop) + 5 (küçük kutu) + 5 (her coin) + 5 (kırılan kutu) + 10 (emirli) açık işlemle ve toplam açık risk en çok %10 iken. Dolar: 1000 USDT sabit kasa, risk %1, yani işleme göre 1,2 - 8 USDT.

| | 2020-2023 | 2024-2026 |
|---|---|---|
| **Kural (kutu_15)** | 8740 işlem, +4970$, en derin düşüş 576$ | 7994 işlem, +3504$, en derin düşüş 640$ |
| içinde 8R | +2560$ | +1760$ |
| içinde geniş stop | +443$ | +136$ |
| içinde küçük kutu | +758$ | +1100$ |
| içinde her coin | +516$ | +633$ |
| içinde kırılan kutu | +419$ | +19$ |
| içinde emirli, 4 saat ve üstü kutu | 888 işlem, +253$ | 713 işlem, −31$ |
| içinde emirli, 4 saatten küçük kutu | 2386 işlem, +22$ | 1948 işlem, −112$ |
| Emirli yol olmadan | 5882 işlem, +4995$, en derin düşüş 460$ | 5585 işlem, +3074$, en derin düşüş 607$ |
| Toplam risk sınırı olmadan | 8890 işlem, +4279$, en derin düşüş 551$ | 8336 işlem, +3202$, en derin düşüş 570$ |
| Önceki kural (kutu_14) | 8654 işlem, +4514$, en derin düşüş 427$ | 7876 işlem, +2669$, en derin düşüş 612$ |

| Yer | İşlem | Kârda | İşlem başı | Toplam | En derin düşüş | Art arda kayıp |
|---|---|---|---|---|---|---|
| 8R | 2961 | %32 | +0,28R | +4320$ | 275$ | 23 |
| Geniş stop | 851 | %72 | +0,09R | +579$ | 90$ | 6 |
| Küçük kutu | 1563 | %23 | +0,32R | +1858$ | 187$ | 30 |
| Her coin | 2840 | %26 | +0,13R | +1148$ | 177$ | 30 |
| Kırılan kutu | 2584 | %24 | +0,07R | +437$ | 339$ | 32 |
| Emirli | 5935 | %29 | −0,04R | +132$ | 289$ | 21 |
| Geri dönüşlü yol (8R ve her coin içinde) | 1487 | %28 | +0,21R | +1512$ | 206$ | 26 |

| | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|
| 8R | +528$ | +539$ | +851$ | +632$ | +453$ | +528$ | +788$ |
| Geniş stop | veri yok | +276$ | +219$ | −38$ | +33$ | −4$ | +92$ |
| Küçük kutu | +252$ | +179$ | +148$ | +187$ | +355$ | +325$ | +413$ |
| Her coin | +3$ | +264$ | +62$ | +184$ | +301$ | +125$ | +209$ |
| Kırılan kutu | +177$ | +312$ | +16$ | −94$ | +27$ | +60$ | −60$ |
| Emirli | −7$ | +250$ | −32$ | +68$ | −164$ | −57$ | +75$ |

Toplam 16734 işlem, %30'u kârda, +8475$. Ortalama ay +101$ (2024-2026'da +97$), en kötü ay −280$, en iyi ay +653$, en kötü gün −80$; ayların %69'u artı. Günde 6,6 işlem çıkar (son 12 ayda 7,7). En iyi 60 işlem çıkarılınca +4958$, en iyi 100 çıkarılınca +2664$ kalır. Ek %0,1 kaymayla +7348$ / 685$, %0,2 ile +6220$ / 795$. Aynı anda ortalama 28 işlem ya da bekleyen emir vardır, toplam açık risk ortancası kasanın %7,8'i.

**Kutu_15 nasıl seçildi.** Emirli yolda ters yönde yarım risk (E6b). Önce görülen: açık işlemlerin riski ters yöne ağır basarken yazılan emirler iki dönemde de toplamda kaybettiriyor (net payı −1 ile 0 arasında −0,23R ve −0,06R, −3'ün altında −0,05R ve −0,15R), öteki yollarda böyle tutarlı bir kayıp yok. Bütün botta +7183$'dan +8475$'a (t 1,7); aylık ortalama 86$'dan 101$'a, son üç yılda 75$'dan 97$'a. En derin düşüş (612$'dan 640$'a) ve eksi ay sayısı (25'ten 26'ya) düzelmedi. Artış emirli yolun kendisinden değil öteki yollardan gelir (emirli yol +150$'dan +132$'a): yarım paylı emir onlara daha çok risk payı bırakır.

Sınır, "net pay şunun altındaysa yarım" diye kaydırılarak denendi; ikinci sütun coinlerin rastgele %60'ıyla 24 kura:

| Emirli yolda risk | Bütün coinler (toplam / en derin düşüş) | Kura ortalaması | Kaç kurada iyi |
|---|---|---|---|
| Hep tam (kutu_14) | +7183$ / 612$ | +5078$ | |
| Hep yarım | +7821$ / 480$ | +5260$ | 17 |
| **0'ın altında yarım (kutu_15)** | +8475$ / 640$ | +5609$ | 21 |
| −1'in altında yarım | +8530$ / 485$ | +5408$ | 18 |
| −2'nin altında yarım | +8166$ / 574$ | +5489$ | 19 |
| −3'ün altında yarım | +7846$ / 548$ | +5478$ | 20 |
| −4'ün altında yarım | +7584$ / 464$ | +5459$ | 20 |

Hepsi aynı yöne çıktığı için ayar gerektirmeyen sıfır seçildi. Yarım riski bütün yollara uygulamak kutu_14'te tutarlı kazandırmadı (sınıra göre +6593$ ile +7810$). Seçim aynı veride yapıldı, ayrı tutulmuş coinde sınanmadı.

**Kutunun kendi alıcı-satıcı dengesi denendi, kurala girmedi.** Soru: kutuyu yapan iki mumun hacmini gerçekten kutunun tarafı mı yapmış (long kutuda alıcı, short kutuda satıcı), bu kutuyu güçlendiriyor mu? Alıcı payı coinin son 720 saatine göre ölçüldü:

- 990 bin dürbün ve at nalı kutusunda fiyat kutuya ilk döndüğünde kutu boyu kadar geri mi sekiyor, kutuyu mu geçiyor: dengesi en ters beşte birde %49,5 / %49,8 (2020-2023 / 2024-2026), en yanda olan beşte birde %49,9 / %49,9 tutuyor. Hacmi 3 kat ve üstü kutularda %51,0 / %50,3 ile %49,4 / %50,1. Kutu tek başına yazı turadır; kazanç kutudan sonra gelen ChoCh, BoS ve giriş anındaki dengeden çıkar.
- Botun girişlerinde kutunun dengesi yalnız 8R yerinde ve yalnız 2020-2023'te işe yarar göründü (+0,18R'den +0,54R'ye), 2024-2026'da kayboldu (+0,22R'den +0,26R'ye). Öteki yollarda düzenli bir fark yok.
- Emirli yolda emrin yazıldığı ve dolduğu andaki denge de (A4b'nin ölçüsü) sonucu ayırmadı: her dilimde %29-31 kârda.

**Kutu_14 nasıl seçildi.** Kullanıcının isteği: hedefe varmadan dönen işlemde kâr masada kalmasın. İki kural eklendi: hedef ilk baskın karşı kutunun önünde (A5d, eskiden en az 3R uzaktaki kutunun tam kenarı) ve 2R'de BTC'ye bakış (A10b). Kazancı artırdığı için değil: bütün botta toplam aynı kaldı (+7235$'dan +7183$'a), en derin düşüş 637$'dan 612$'a indi, eksi ay sayısı değişmedi (84 ayda 25). Kesin değişen tek şey kârda kapanan işlem oranı: %25'ten %30'a.

Coinlerin rastgele %60'ıyla 20 kez yinelenince:

| | kutu_13 | kutu_14 | kutu_14 kaç kurada iyi |
|---|---|---|---|
| Toplam | +5169$ | +4959$ | 6 / 20 |
| En derin düşüş | 610$ | 569$ | 13 / 20 |
| Kârda | %24 | %30 | 20 / 20 |
| Eksi ay | 30,9 | 31,4 | 8 / 20 |

Bu ölçüm tek bir sayıya güvenilmeyeceğini de gösterdi: 2,4 milyon aday girişten 724'ü çıkınca (emir yazılırken fiyat hedefi geçmiş olanlar; `esit` yakaladı) bütün botun en derin düşüşü 523$'dan 612$'a, toplamı +7287$'dan +7183$'a değişti.

Aynı işlemlerde yalnız çıkış değiştirilince (kutu_13'ün seçtiği işlemler, toplam / en derin düşüş):

| Çıkış | Sonuç |
|---|---|
| Kutu_13'ün hedefi | +7258$ / 627$ |
| Hep 2R | +2106$ / 358$ |
| Hedefi işlem sürerken oluşan yeni kutuya çekmek | +4488$ / 386$ |
| Yalnız kutunun önünde hedef | +7230$ / 601$ |
| Yalnız 2R'de BTC'ye bakış | +7277$ / 524$ |
| **İkisi birlikte (kutu_14)** | +7179$ / 511$ |

Hedefi daha uzakta olup yoldaki baskın karşı kutuya varan 843 işlemde kutuda kapatmak yerine ne yapılabilirdi (işlem başı):

| Kutuya varınca | Sonuç |
|---|---|
| **Kapat (kutu_14)** | +1,97R |
| Kapatma, bekle | +1,94R |
| Stopu girişe çek, bekle | +1,90R |
| Stopu kutunun yarım R altına çek, bekle | +1,90R |
| Stopu 1R kâra çek, bekle | +1,84R |

Kutuda kapatıp ters yöne girmek işlem başı −0,12 ile +0,05R verdi (dokununca ya da 15m / 1h ChoCh ile, hedef 2R, 3R ya da 8R; hiçbiri sıfırdan ayırt edilemez). Bot kutuda çıkınca coin boşalır; karşı kutudan kendi şartlarıyla (dönüş, ChoCh, BoS) giriş gelirse onu ayrıca açar. Bu denemeler ve seçimler aynı veride yapıldı, ayrı tutulmuş coinde sınanmadı.

**Kutu_13 nasıl seçildi.** Emirli yol ve bütün dilimlerde çalışması kullanıcının isteğiyle eklendi, geçmiş testte toplamı artırdığı için değil. Emirli yol olmayınca toplam +8753$ / 585$, olunca +7235$ / 637$: fark −1518$, t −1,9. Yolun kendi kazancı sıfıra yakındır (+10$); toplamı, yer, coin ve risk payını öteki girişlerle paylaştığı için düşürür.

| Emirli yol | Toplam / en derin düşüş | 2024-2026 |
|---|---|---|
| Yok | +8753$ / 585$ | +3219$ |
| Yalnız 4 saat ve üstü kutu | +7742$ / 618$ | +2679$ |
| **Bütün dilimler; 4 saatten küçük kutuda yarım risk, en çok 5 yer (kutu_13'ten beri)** | +7235$ / 637$ | +2476$ |
| Bütün dilimler; yarım risk, yer sınırı yok | +7786$ / 489$ | +2707$ |
| Kutu_13, bekleyen emir coini bırakmaz | +7146$ / 570$ | +2761$ |

Satırlar arasındaki birkaç yüz dolarlık farklar gürültüdür: birkaç kırılan kutu işleminin değişmesi bile toplamı bu kadar oynatır.

Emrin yeri, yalnız 4 saat ve üstü kutuda karşılaştırıldı (stop hepsinde −0,07; ilk sütun eleme öncesi dolan bütün emirler):

| Fibonacci seviyesi | İşlem başı (2024-2026) | Yalnız bu yol, 10 yer |
|---|---|---|
| 0,5 | 0,00R (0,00R) | −5$ / 477$ |
| 0,75 | +0,05R (+0,05R) | −87$ / 288$ |
| **1 (kutu_13'ten beri)** | +0,09R (+0,07R) | +367$ / 217$ |
| 1,272 | +0,10R (+0,09R) | +340$ / 275$ |

Kutunun boyuna göre, eleme öncesi dolan bütün emirler:

| Kutu | İşlem başı | 2024-2026 |
|---|---|---|
| 15m - 25m | −0,09R (t −5,1) | −0,10R |
| 30m - 55m | −0,05R | −0,04R |
| 1h - 2h | −0,02R | −0,04R |
| 2h - 3h | +0,01R | −0,02R |
| 3h - 4h | +0,05R | +0,01R |
| 4h - 6h | +0,02R | −0,01R |
| 6h - 12h | +0,08R | +0,05R |
| 12h - 3d | +0,14R (t 3,0) | +0,16R |

Yani kazanç 6 saat ve üstü kutudadır, 1 saatin altındaki kutu testte zarar eder. Bu ayarların hepsi aynı veride seçildi, ayrı tutulmuş coinde sınanmadı.

Engulf'ün tek başına kutu sayılmaması (A2b) ve hedefin baskın karşı kutuya konması (A5d) bütün yerlerde geçerlidir. Engulf tek başına da kutu sayılsa toplam +7749$ / 635$ olurdu (kutu_15); fark gürültü kadar.

**Kutu_12 nasıl seçildi.** ChoCh ile BoS'un arasına kutuya geri dönüş koyan sıra, 4 saat ve üstü kutuda üç ayarla ölçüldü (denge beklenmez, beklenir, ChoCh kutunun içinde olmak zorunda); hepsi bugünkü girişin yerine ve yanına konarak denendi.

| 4 saat ve üstü kutuda giriş | Toplam / en derin düşüş |
|---|---|
| Yalnız ilk yol (kutu_11) | +7741$ / 476$ |
| Yalnız geri dönüşlü yol | +7500$ / 645$ |
| **İkisi birlikte (kutu_12'den beri)** | +8329$ / 555$ |
| İkisi birlikte, ChoCh'un yeri serbest | +7371$ / 576$ |
| İkisi birlikte, BoS son belirgin tepeden sayılır | +7481$ / 494$ |

Kutu_11'e göre fark +588$, t 0,75: şanstan ayırt edilemez. Farkın tamamı 2020-2023'ten gelir; 2024-2026'da toplam aynıdır, en derin düşüş 79$ daha fazladır. Geri dönüşlü yolda stop ortancası %3,2 (ilk yolda %5,8), işlem başı kazanç +0,12R (ilk yolda +0,28R). Ayarlar aynı veride seçildi, ayrı tutulmuş coinde sınanmadı.

**Geri dönüşlü yol 4 saatten küçük kutuda** (aynı kural, üç stop; toplam / en derin düşüş). Kutu_12 +8329$ / 555$; denemelerin hepsi altında kaldı, o yüzden orada yok:

| Stop, geri dönüşün dibinden | İlk yola eklenince | İlk yolun yerine | Yalnız 1h - 3h55 kutuya eklenince |
|---|---|---|---|
| 0,25 ATR | +7368$ / 655$ | +7342$ / 933$ | denenmedi |
| 1 ATR | +7231$ / 658$ | +7136$ / 607$ | +7491$ / 452$ |
| 2 ATR | +7497$ / 742$ | +7636$ / 674$ | +7907$ / 574$ |

Eleme öncesi bütün sinyallerde işlem başı 15m-25m kutuda −0,01 ile −0,08R, 30m-55m'de −0,04 ile −0,12R, 1h-3h55'te +0,04 ile +0,09R; sonuncusu da daha iyi işlemlerin yerini aldığı için toplamı düşürdü.

**Dört soru (A7c)**, geniş stop dışındaki işlemler:

| Puan | 2020-2023 | 2024-2026 |
|---|---|---|
| 3-4 | 2376 işlem, +0,36R | 2303 işlem, +0,34R |
| 0-2 | 2653 işlem, +0,06R | 2616 işlem, +0,04R |

**Kutu_11 nasıl seçildi.** Beş ayrı inceleme (kutu ve seçim, giriş ve stop, hedef ve risk, program, sıfırdan yalın sistem) 141 açık coinde öneri üretti; bağımsız bir denetim, planını önceden yazıp önerileri hiç kullanılmamış coinlerde sınadı. Giriş, stop, hedef ve yer sayısında bugünkü kuralı geçen öneri çıkmadı, yalnız risk payı geçti. Aynı anda gelen sinyallerin sırası 12 kez kurayla değiştirilip ortalaması alındı (toplam / en derin düşüş):

| Coinler | kutu_10 | kutu_11 | kutu_11, ek %0,1 kayma |
|---|---|---|---|
| Kapalı tutulan 36 | +2049$ / 342$ | +2626$ / 377$ | +2291$ / 421$ |
| O ayın en hacimli 200'ü (botun gerçekte göreceği listeye en yakın) | +7153$ / 605$ | +8082$ / 622$ | +7122$ / 679$ |
| Borsadan kaldırılmış 201 | +3433$ / 797$ | +3543$ / 894$ | +2757$ / 1059$ |

Kutu_10'a eşit riskte, kapalı 36 + yeni 276 + kaldırılmış 201 coinde fark +2755$ (t 3,1), iki dönemde de artı. Zayıf yanı: sorular 2024-2026 görüldükten sonra kuruldu; açık coinlerle ortak haftalar çıkarılınca t 1,8'e iner, kaldırılmış coinlerde oran kutu_10'dan iyi değildir ve üstünlük birkaç büyük kazançtan gelir.

**Gerçekte ne beklenir** (kutu_11 ile hesaplandı; sonraki kurallar aynı veride seçildiği için beklenti aynı tutuldu): test ayda 97$ gösterir (en hacimli 200); yalnız 2024-2026 alınınca 72$, ek %0,1 kaymayla 61$, aynı veride seçilmiş kuralların iyimserliği düşülünce (yarısı ya da dörtte biri) **ayda 15-30$**. Hata payı sıfırın altına uzanır. Ayda 30$ varsayılınca bir yılda ortanca en derin düşüş 725$, yılın zararda bitme ihtimali %43. Bu yüzden kural gerçek paraya hazır sayılmaz, önce 12 ay Demo.

**Rastgele girişle karşılaştırma** (141 coin, geniş stop hariç, aynı stop, hedef ve yer; 5'er kura): kutu_10 +5397$; aynı anda rastgele başka coin +3174 ile +4241$; aynı coinde rastgele zaman +654 ile +1759$. Kutu + ChoCh + BoS asıl zamanlamayı buluyor.

**Denenip alınmayanlar** (141 coin, kutu_10 +6125$ / 511$):

| Deneme | Sonuç |
|---|---|
| Kutunun ortasına (fib 0,5) bekleyen emir | %18'i dolar, −2300$ |
| ChoCh seviyesine bekleyen emir | %40'ı dolar, +3549$ / 1374$ |
| 1R'de stopu girişe çekip boşalan yere yeni işlem | günde 7,2 işlem; kazanç yaklaşık 5000$'dan 3600$'a iner, düşüş 588$'dan 888$'a çıkar |
| Hedefi 0,5R yapmak (aynı giriş ve stop) | %68 kârda, −1652$ |
| ChoCh mumu küçükse riski yarıya indirmek | denetimde +605$ (t 1,8), sınırı geçemedi |
| Tek liste, yalnız sakin coin | en hacimli 200'de oran 12,0'dan 10,7'ye iner |

**Bundan sonraki ölçümler kutu_10 ve öncesiyle yapıldı.**

**İki coin listesinde, değişiklikler tek tek** (toplam / en derin düşüş; araştırma koduyla, bu yüzden sayılar yukarıdakinden biraz farklı):

| Kural | Eldeki 177 | O ayın en hacimli 200'ü (botun gerçekte göreceği listeye en yakın) |
|---|---|---|
| kutu_9 | +5821$ / 454$ | +6436$ / 457$ |
| + kırılan kutu, 15m kutuya 5m onay | +6104$ / 558$ | +6766$ / 528$ |
| + eksik saat ve günler (19h, 21h, 23h, 25h ... 13d) | +6960$ / 555$ | +7122$ / 513$ |
| **+ 5 dakikanın katları = kutu_10** | +6540$ / 558$ | +7464$ / 618$ |
| kutu_10, kırılan kutu yeri olmadan | +5953$ / 547$ | +6268$ / 556$ |
| kutu_10, her coin yeri olmadan | +6250$ / 483$ | +6789$ / 474$ |
| kutu_10, 15m kutu olmadan | +6394$ / 491$ | +7033$ / 442$ |

Coinlerin rastgele %60'ıyla 20 kez yinelenince kutu_10, kutu_9'u 177 coinde 15, en hacimli 200'de 17 kez geçti (ortalama fark +225$ ve +598$). Kırılan kutu iki listede de kazandırıyor. Ötekilerin toplam etkisi şanstan ayırt edilemez; kullanıcının isteğiyle eklendiler.

**Kırılan kutunun ömrü:** kırılımdan başlayan yeni 16 mumluk ömür seçildi. İlk kutunun ömrü bitince bitirmek, 5m onayla birlikte +5646$ / 596$ ve +6668$ / 622$ verdi.

**15m kutunun onayı:** 5m mumda stop payı 2, 3 ve 4 ATR denendi (yalnız bu değişince 177 coinde +6198$, +6180$, +6094$; en hacimli 200'de +6611$, +6752$, +6234$). İşlem başı sonuç payla birlikte iyileşti (+0,02 / −0,10R, +0,07 / −0,05R, +0,10 / −0,03R), 4 seçildi. Toplam kazançtaki farklar şans payının içinde.

**5 dakikanın katları (20m, 35m, 50m, 65m gibi):** 1405 işlem, işlem başı +0,04R, +132$. Küçük kutu yerini paylaştıklarında küçük kutunun işlem başı kazancı düştüğü için yalnız her coin yerinde sayılırlar. Kırılanları da eklenince 177 coinde +6439$ yerine +6662$, en hacimli 200'de +7991$ yerine +6599$ çıktı (iç içe kutuda yeni saatler sayılmadan önceki ölçüm); iki liste ayrı yöne gittiği için eklenmedi.

**Oynak coinler:** sakinlik sırasında üst yarıda kalan coinlerde geniş stop dışındaki 2647 işlem +822$ (2020-23 +681$, 2024-26 +141$).

**Yerler tek tek çıkarılınca** (177 coin, toplam / en derin düşüş): kırılan kutu yeri yokken +5781$ / 547$; yalnız 8R ve geniş stop +4116$ / 328$; küçük kutu yeri yokken +5461$ / 497$; her coin yeri yokken +6198$ / 483$; her coine 5 yerine 10 yer verilince +7187$ / 650$.

**İç içe kutu (A5b):** büyük bir kutunun içindeki küçük kutunun hedefi 16R'dir: 2534 işlem, %15 kârda, +0,26R, +1675$.

**Kutunun boyuna göre** (geniş stop dışındaki dört yer):

| Kutu | İşlem | Toplam |
|---|---|---|
| 15m - 25m | 1303 | +455$ (15m tek başına 861 işlem, +511$) |
| 30m - 55m | 575 | +27$ |
| 1h - 3h55 | 3315 | +2106$ |
| 4h - 19h | 2035 | +1901$ |
| 20h - 68h | 906 | +613$ |
| 3d - 6d | 286 | +223$ |
| 1w ve üstü | 30 | +82$ |

**Bir şart çıkarılınca:**

| Çıkarılan | 2020-2023 | 2024-2026 | En derin düşüş |
|---|---|---|---|
| (kural) | +4004$ | +2299$ | 528$ |
| Coin trendi (A6, G2) | +3551$ | +1880$ | 537$ |
| BTC trendi (G2) | +3922$ | +2354$ | 477$ |
| Piyasa genişliği (G2) | +4370$ | +2658$ | 546$ |
| Trend yürüyor (G3) | +4020$ | +2412$ | 646$ |
| Kaçmamış (G3) | +3915$ | +1896$ | 575$ |
| Piyasa ısısı (G4) | +4164$ | +2460$ | 689$ |

**Risk payı (A7b), 8R yerinde:** iyi işlem (coin en sakin çeyrekte, BTC 1h yapısı aynı yönde) +0,56 / +0,33R; diğerleri +0,24 / +0,20R.

**Kutu_9 dört ayrı coin kümesinde** (toplam / en derin düşüş; kutu_10 yalnız ilk ve son kümede ölçüldü):

| Coinler | Kutu_8 | Kutu_9 |
|---|---|---|
| Eldeki 177 | +4873$ / 373$ | +5713$ / 476$ |
| Hiç kullanılmamış 284 | +4027$ / 314$ | +4915$ / 561$ |
| Borsadan kaldırılmış 202 | +1825$ / 452$ | +3181$ / 650$ |
| O ayın en hacimli 200'ü | +4694$ / 307$ | +6436$ / 457$ |

**Aşağıdaki denemeler önceki kurallarla yapıldı**; hangi kuralla ölçüldükleri yanlarında yazar. Kutu_8'in ana sonuçları:

| | 2020-2023 | 2024-2026 |
|---|---|---|
| Kutu_8 | 2092 işlem, +2937$, en derin düşüş 182$ | 2314 işlem, +1936$, en derin düşüş 373$ |
| içinde 8R kurgusu | 1406 işlem, %31 kârda, +0,435R (t 4,3), +2292$ | 1443 işlem, %30 kârda, +0,253R (t 2,9), +1576$ |
| içinde geniş stop kurgusu | 686 işlem, %75 kârda, +0,118R (t 3,6), +645$ | 871 işlem, %70 kârda, +0,052R (t 1,5), +360$ |
| Önceki kural (kutu_7: 1w-2w kutunun ChoCh'u 4h'te) | 2101 işlem, +2810$, en derin düşüş 182$ | 2311 işlem, +2099$, en derin düşüş 355$ |
| Daha önceki kural (kutu_6: 8R'de 5 yer) | 1552 işlem, +1650$, en derin düşüş 121$ | 1631 işlem, +1447$, en derin düşüş 256$ |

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

**Küçük kutunun ChoCh'u kendi diliminden küçükte** (kutu_8, 177 coin, taban +4871$ / düşüş 373$; 8R, tepenin iki yanında 9 mum). Kutu_8'de 45m kutu 45m'de, 1h kutu 1h'te kırılım arıyordu:

| Değişiklik | İşlem başı (sinyal) | Toplam / en derin düşüş | Fark (t) |
|---|---|---|---|
| 45m → 15m | +0,25R (183) → 0,00R (1874) | +4367$ / 304$ | −504$ (−1,4) |
| 1h → 15m | +0,19R (171) → +0,08R (2594) | +4589$ / 471$ | −282$ (−0,7) |
| 45m ve 1h → 15m | +0,05R (4468) | +4503$ / 390$ | −368$ (−0,7) |
| 45m, 90m, 1h → 15m | +0,07R (7459) | +4137$ / 378$ | −734$ (−1,3) |
| 45m - 4h → 15m | +0,12R (15917) | +4355$ / 476$ | −516$ (−0,7) |
| 45m → 30m | +0,24R (457) | +4608$ / 307$ | −263$ (−1,1) |

15m'de on kat sinyal çıkar, işlem başı kazanç erir. 45m-1h, 45m-3h ve 45m-4h kutularda 5 mumluk tepe ve 3R hedef de denendi, toplam artmadı. Bu denemede küçük kutular 8R'nin 10 yerini paylaşıyordu. Kutu_9'da ayrı yere, 2 ATR stopa ve iç içe kutuda 16R hedefe geçince eklendiler.

**Coin sayısı** (28 Aralık 2026; 663 coin, sonradan kaldırılanlar dahil; liste her gün son 24 saatin spot hacmine göre yenilenir, sakinlik sırası, genişlik ve ısı o listeyle hesaplanır):

| Taranan coin | Toplam | 2020-23 / 2024-26 | En derin düşüş | İşlem |
|---|---|---|---|---|
| 50 | +3651$ | +2338$ / +1313$ | 292$ | 4063 |
| 100 | +4040$ | +2959$ / +1082$ | 247$ | 5589 |
| 120 | +4247$ | +3158$ / +1090$ | 306$ | 5871 |
| 150 | +4676$ | +3284$ / +1393$ | 330$ | 6106 |
| **200** | **+4508$** | +2951$ / +1557$ | 291$ | 6386 |

100 ile 200 arasındaki farkların hiçbiri şanstan ayrılmıyor (t en çok 0,8). Liste ayda bir ve son 30 günün hacmine göre kurulunca 300 coin +3788$, 200 coin +4329$. TOP_N 200 kaldı.

**Oynak coinler neden 8R yerine girmez (kutu_8 ile ölçüldü):** her ayın en hacimli 200 coininde, sakinlik elemesinden önceki 8R sinyalleri:

| Coin | İşlem başına | 8R'ye ulaşan | Stop olan | Stop uzaklığı (ortanca) |
|---|---|---|---|---|
| En sakin çeyrek | +0,32R | %6,9 | %65 | %5,1 |
| İkinci çeyrek | +0,19R | %5,2 | %68 | %6,6 |
| Üçüncü çeyrek | +0,08R | %4,7 | %71 | %7,4 |
| En oynak çeyrek | −0,03R | %3,7 | %73 | %8,4 |

Stop da oynaklıkla genişlediği için büyük hareket daha çok R getirmez. Aynı 10 yeri paylaşınca toplam +4329$'dan +2763$'a iner; kutu_9'da ayrı yerleri var. Oynak yarıda 4 stop ve 8 hedef (0,5R - 12R) denendi, iki dönemde de t'si 2'yi geçen ayar yok. Geniş stop kurgusunda bu eleme yoktur: en oynak çeyrekte de +0,07R (t 2,8) kazanır. Tersi, yalnız en sakin çeyrek: +6277$ ama düşüş 430$ (kurala göre kâr %39, düşüş %48 fazla), 177 coinlik kümede fark yok; alınmadı.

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
- Geniş stop, küçük kutu ve her coin yerlerinin son üç yıldaki kazancı şanstan ayırt edilemez. Ayrı sayılmalarının bir nedeni bu.
- Önceki kuralda ölçüldü: kazancın bir kısmı kutudan gelmez, aynı coine aynı trendde rastgele saatte girmek de işlem başı +0,12 / +0,06R verdi.
- Yukarıdaki ana tablolarda listeden kalkmış coinler yok. En hacimli 200 listesi kalkmış coinleri de içerir; yalnız kalkmış coinlerin sonucu kutu_9'un dört kümeli tablosundadır, orada kazanç daha düşüktür.
- Dolar sabit kasayla sayılmıştır: kazanınca risk büyümez, kaybedince küçülmez.

`gecmis_test.py esit`: bot kodu ile ölçüm kodu 30 coinde 3383 an için karşılaştırıldı; 5673 girişin (1723'ü iç içe kutu, 937'si emirli, 943'ü 5m onaylı, 873'ü kırılan kutu, 736'sı geri dönüşlü yol), 22692 trend ve oynaklık ölçüsünün, 3796 karşı kutu uzaklığının, 5277 hedefin, 937 emrin dolma anı ve sonucunun, 4320 öteki sonucun hepsi aynı çıktı. Piyasa genişliği, ısısı ve BTC yapısı da rastgele 24 anda aynı. Tarama hesabı coin başına bütün dilimler yeniden aranınca 115, hafızadan 12 milisaniye sürer (200 coinde yaklaşık 23 ve 3 saniye; Binance'ten mum indirme süresi hariç).

## Yol haritası

| Aşama | Ne yapılır | Bitti sayılması için |
|---|---|---|
| 1 | Kural bota yazılır, testlerden geçer | Bu belgedeki testler ve `esit` hatasız |
| 2 | Demo hesap ve kâğıt birlikte çalışır, 1R = kasanın %1'i | İlk 20 işlemde gerçek dolum (B9) kâğıtla aynı; fark varsa nedeni bulunur |
| 3 | Demo 12 ay sürer, ayar değişmez | Beş yerin her birinde en az 50 kapanan işlem (geçmişteki hızla 12-15 hafta), kötümser tahmin sıfırın üstünde ve aşağıdaki durma sınırlarından hiçbiri aşılmamış |
| 4 | Gerçek hesap, küçük riskle (1R = kasanın en çok %0,5'i) | 3. aşama geçilmeden panel açmaz |

Demo sürerken kural değiştirilmez; değişirse sayaç sıfırdan başlar. 3. aşama tutmazsa kural bırakılır.

**Durma sınırları** (kâğıt sonuçlar, kasa 1000 USDT ve risk %1 iken; başka kasa ve riskte aynı oranda). Kutu_11 ile hesaplandı; sonraki kuralların aylık dalgalanması biraz fazla olduğu için uyarı biraz daha erken çalar. Biri aşılırsa her günlük özette yazılır, karar kullanıcınındır:

| Ne zaman | Sınır | Test doğruysa boşuna çalma | Üstünlük yoksa çalma |
|---|---|---|---|
| İlk 3 ay | tepeden düşüş 540 USDT'yi geçti | %5 | %22 |
| İlk 6 ay | tepeden düşüş 690 USDT'yi geçti | %5 | %31 |
| 6. ay sonu | toplam −330 USDT'nin altında | %5 | %32 |
| 12. ay sonu | toplam sıfırın altında | %9 | %61 |

12. ay sonunda 3-4 puanlı işlemlerin (A7c) ortalama R'si 0-2 puanlılarınkinden düşükse eski paylara dönülür.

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
| 33 | Yeniden başlatma | Bot kapalıyken (uyku, elektrik, panel kapandı) dolan emir stopsuz kalır | B4-B5: önce stop, sonra emir; stop konamazsa emir de yok | test_stop_emirle_birlikte, test_stop_kabul_edilmezse_emir_yok, test_bot_kapaliyken_dolup_stop_oldu |
| 34 | Ağ | Emir gitti, yanıt da sorgu da gelmedi: bot unutur | B1/B5: belirsiz kaydı sonuç öğrenilene kadar her turda sorulur, o arada yer ve coin dolu sayılır | test_belirsiz_emir_bulunur, test_belirsiz_emir_yoksa_birakilir, test_borsa_sonucu_bilinmiyor_derse_takip_edilir |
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
| 46 | Kullanıcı | Kazanmayan bot şansla gerçek hesaba geçer | Beş yerin her birinde en az 50 kapanan işlem ve kötümser tahmin sıfırın üstünde olmadan gerçek hesap açılmaz | test_gercek_hesap_sarti |
| 47 | Kullanıcı | "Neden aldık?" cevapsız | Ölçülen değerler mesajda ve panelde | test_neden_alindi |
| 48 | Kullanıcı | Bilgisayar uyur, kurulumlar kaçar, kimse bilmez | Bot çalışırken Windows'un kendiliğinden uyuması engellenir; 10 dakikadan uzun ara sahibine yazılır | test_ara_bildirilir |
| 49 | Kullanıcı | Program açıkken güncellenir, eski sürüm sessizce kalır | `EXE_OLUSTUR.bat` açık programı görürse durur, kopyalama hatasını söyler | elle (Windows) |
| 50 | Bağlantı | Parça doğru ama bota bağlı değil | `main` ve `tur` sahte borsa ve sahte veriyle uçtan uca çalıştırılır | test_uctan_uca.py |
| 51 | Limit/ban | Bot yasaklıyken kapanıp açılır, yasağı unutur, istek atar, yasak uzar | Yasağın bitişi `canli_yasak.json` dosyasına yazılır, açılışta okunur | test_yasak_yeniden_baslatmada_surer, test_yasak_acilista_beklenir |
| 52 | Limit/ban | Bazı istekler sınırlayıcıdan geçmez | Bütün piyasa verisi `data._get` üstünden gider | test_butun_istekler_sinirlayicidan |
| 53 | Mantık | Kutu bozulduktan, kutuya dönmeden ya da ChoCh olmadan BoS sayılır | A4 sırası zorunlu | test_kirilim_sirasi |
| 54 | Mantık | Bitmiş kutudan ikinci kez girilir | Bozulan, süresi dolan ya da BoS'u geçen kutu bir daha bakılmaz | test_bos_gectiyse_girilmez |
| 55 | Mantık | Oynaklık sırası az coinle hesaplanır, anlamsız çıkar | Listenin en az yarısının verisi yoksa işlem yok; TOP_N en az 50 | test_oynaklik_sirasi, test_ayar_hatali |
| 56 | Mantık | Aynı anda yerden çok aday: sırayı coin listesi belirler | Bütün coinler taranır, adaylar yerlerine ayrılır, her yerde en hacimliler alınır | test_en_hacimli_once |
| 57 | Veri | 2 haftalık kutu 224 gün geriye bakar, tek istek yetmez | Parça parça çekilir, sonra yalnız yeni mumlar. İstenen boy (15m 1300, 1h 1700, 4h 1600, 1d 720) en eski canlı kutuya yeter | test_uzun_gecmis_parcali, test_gecmis_boyu |
| 58 | Saat | Bot 10 günden uzun kapalı kaldı, takip baştaki mumları atlar | Eksik mumlar parça parça çekilir | test_uzun_aradan_sonra_takip |
| 59 | Test↔canlı | Tek hedefli işlemde borsaya pozisyonun üçte biri kadar hedef konur | Hedef sayısı kayıttan okunur | test_cuzdan_tek_hedef |
| 60 | Test↔canlı | Kâğıtta hemen girildi, borsada emir günlerce bekler (B5) | Fiyata yakın limit, 15 dakikada dolmazsa silinir | test_borsa_girisi |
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
| 78 | Limit/ban | Dilim sayısı arttıkça istek artar, Binance IP'yi yasaklar | Dilim sayısı isteği artırmaz: coin başına yalnız 5m, 15m, 1h, 4h, 1d. İlk taramadan sonra bir günde coin başına 415 istek, hepsi ağırlık 1; bir turda en çok 5 istek (200 coinde ağırlık 1000, sınır 2400). Botun kendi bütçesi dakikada 1200; ilk açılışta geçmiş 200 coinde 10 dakika kadar sürede iner | test_dilim_istek_sayisi, test_hiz_siniri.py |
| 79 | Saat | 5m ve 15m kırılım mumu saat başında kapanmaz, saatlik tarama sinyali geç görür | 5 dakikada bir taranır | test_onbes_dakika_taramasi |
| 80 | Mantık | Saat başı dışındaki taramada bir önceki saatin 1h BoS'u yeniden açılır | Yalnız son taramadan sonra kapanan mumun girişi yenidir; aynı giriş `gorulen` listesiyle ikinci kez açılmaz | test_onbes_dakika_taramasi, test_tarama_ve_ayni_sinyal_bir_kez |
| 81 | Veri | 1h mumda alıcı hacmi yok ya da bozuk, denge yanlış çıkar | İşlem yok, coin yeniden denenir | test_alici_hacmi_yoksa_islem_yok |
| 82 | Yeniden başlatma | Denge bekleyen kutu unutulur ya da ikinci kez girilir | Bekleme durumu saklanmaz: her taramada mumlardan yeniden bulunur, dengenin geçtiği mum son kapanan mum değilse girilmez | test_denge_beklenir |
| 83 | Veri | Eski kutuda dengenin 720 saatlik geçmişi yetmez, sonuç değişir | 1h geçmişi 60 saatlik, 4h geçmişi 2 haftalık kutunun ömrünü ve 720 saati birlikte kapsar (1d kırılımda denge 4h mumdan ölçülür). Yetmezse şart sağlanmamış sayılır | test_gecmis_boyu, test_denge_kapanmis_saatten |
| 84 | Mantık | 15m ya da 4h kırılım mumunda kapanmamış saatin dengesi kullanılır | Yalnız o ana kadar kapanmış son 1h mumun dengesi | test_denge_kapanmis_saatten |
| 85 | Mantık | Büyük kutunun 4h ya da 1d kırılım mumu yarım saatlerden toplanır, sahte tepe çıkar | 4h ve 1d mum Binance'in kendisinden istenir | test_buyuk_kutu_dort_saatte_kirilir, test_haftalik_kutu_gunlukte_kirilir |
| 86 | Sayısal | Kasa küçülür, sabit risk büyük kalır; hesap büyük, risk kasadan taşar | Risk, yazılan kasa ile hesaptaki paranın küçüğünden hesaplanır | test_sabit_risk |
| 87 | Ayar | Eski `.env` dosyasındaki sınır (önce 5, sonra 10, 15 ve 25) yeni kuralın emirlerini engeller, kâğıtta olan işlem borsada olmaz | Sınır yeni adla okunur (CUZDAN_TOPLAM, 30). Yeni ad yoksa eskilerine bakılır: CUZDAN_ACIK 25, CUZDAN_YER 15 ya da CUZDAN_EN_COK 10 eski varsayılandır, 30 sayılır; kullanıcı başka sayı yazdıysa o geçerlidir. CUZDAN_MAX_POZ okunmaz | test_eski_pozisyon_siniri_okunmaz, test_yer_siniri |
| 88 | Eşzamanlılık | İki yer aynı coinde işlem açar: tek yönlü hesapta pozisyonlar birbirine karışır | Coinde tek işlem, aynı anda gelirse A8'deki sıra | test_iki_kurgu_ayni_coin |
| 89 | Veri | BTC verisi gelmez | 8R küçük riskle girer, küçük kutu `her` yerine geçer; geniş stop girmez, yeniden denenir | test_btc_verisi_yok |
| 90 | Mantık | Piyasa genişliği ya da ısı az coinle hesaplanır | 50 coinden, listenin yarısından ya da 500 sanal işlemden az → işlem yok | test_genislik_ve_isi |
| 91 | Limit/ban | 5 dakikada bir tarama isteği artırır, Binance IP'yi yasaklar | Coin başına 5 dakikada tek istek (ağırlık 1); 15m, 1h, 4h ve 1d yalnız kendi mumu kapanınca | test_dilim_istek_sayisi |
| 92 | Kullanıcı | Yerlerin R'leri toplanır, sonuç yanlış okunur (1R'ler farklı) | Kurgular ayrı sayılır, ortak toplam risk payıyla dolara çevrilir | test_kurgular_ayri_sayilir |
| 93 | Sayısal | Geniş stop kapanış fiyatına göre konur, gerçek mesafe %12 olmaz | Stop ve hedef gerçek giriş fiyatından hesaplanır | test_genis_kurgu |
| 94 | Kullanıcı | Günlük zarar sınırı büyük demo bakiyesinden hesaplanır, hiç çalışmaz | Sınır, risk gibi kasadan hesaplanır | test_gunluk_sinir_kasaya_gore |
| 95 | Mantık | Geniş stop kurgusunda eski kutunun 15m geçmişi yetmez, tepe yanlış bulunur | 9 günden yaşlı kutuya bakılmaz (1300 mum yeter) | test_genis_kurgu |
| 96 | Saat | Tarama 5 dakikadan uzun sürer ya da bir tarama atlanır, sinyal kaybolur | Tarama süresi log'a yazılır; son bir saatin girişi yeni sayılır, fiyat uzaklaşmışsa A9'da elenir | test_atlanan_tarama, test_fiyat_kacti |
| 97 | Veri | Hisse token'ı coin sanılıp taranır | Borsanın tür alanı ve isim listesi | test_hisse_taranmaz |
| 98 | Test↔canlı | Kırılım dilimlerinden birinin mumu taramaya verilmez, hiçbir coin taranamaz (kodlarken `esit` yakaladı) | Kırılım 5m, 15m, 1h, 4h ve 1d'de aranır, beşinin mumu her taramada hazırlanır | test_tarama_ve_ayni_sinyal_bir_kez, test_haftalik_kutu_gunlukte_kirilir |
| 99 | Saat | Gün bitmeden (TSİ 03:00'ten önce) günlük ChoCh ya da BoS sayılır, kapanışta geri alınır | Yalnız kapanmış 1d mum kullanılır, bitmemiş mum taramadan önce atılır | test_dilim_istek_sayisi, test_haftalik_kutu_gunlukte_kirilir |
| 100 | Veri | Yeni coinin günlük geçmişi kısa, belirgin tepe bulunamaz | İki yanında 3 kapanmış mum olan bir tepe yoksa ChoCh sayılmaz, işlem yok | test_haftalik_kutu_gunlukte_kirilir |
| 101 | Mantık | Oynak coinler sakin coinlerin yerini yer, toplam kazanç düşer (ölçüldü: aynı 10 yerde %40 kayıp) | A7b-A8: kendi 5 yerleri, dolunca başka yere taşmaz | test_her_coin_kendi_yerinde |
| 102 | Mantık | Aday, sıralamadan sonra yer değiştirir: oynak coinin girişi 8R sırasında bekler, aynı coinde yanlış kutu seçilir | Yer, bütün coinler ölçüldükten sonra ve sıralamadan önce belirlenir | test_her_coin_kendi_yerinde |
| 103 | Mantık | Bitmiş, bozulmuş, ters yönde ya da yalnız ucundan değen büyük kutu "içinde" sayılır, hedef boşuna 16R olur | A5b şartlarının hepsi giriş anında bakılır | test_ic_ice_kutu |
| 104 | Test↔canlı | 16R işlem 14 günde kapatılır ya da 8R işlem 30 gün bekler | Hedef ve süre her işlemin kendi kaydında; takip, mesaj ve borsa oradan okur | test_ic_ice_hedef_ve_sure |
| 105 | Sayısal | Küçük kutuda stop çok dar kalır, masraf 1R'nin büyük parçası olur | Stop 2 ATR öteye konur, %0,3'ten yakınsa işlem yok | test_onbes_dakika_taramasi, test_stop_sinirlari |
| 106 | Limit/ban | Dilim sayısı 24'ten 99'a çıkar, istek de artar | Bütün dilimler eldeki 5m, 15m, 1h, 4h ve 1d mumlardan toplanır; dilim eklemek istek eklemez, yalnız ilk açılışta inen geçmiş uzar | test_dilim_istek_sayisi |
| 107 | Saat | 99 dilim 200 coinde hesap uzatır, tarama 5 dakikaya sığmaz | Kutular dilimin yeni mumu kapanana kadar hafızada tutulur; tarama süresi log'a yazılır | test_kutu_hafizasi |
| 108 | Veri | Hafızadaki kutu eski mumlardan kalır, yeni kutu görülmez | Hafıza, dilimin son kapanan mumunun saatiyle anahtarlanır; mum değişince yeniden hesaplanır | test_kutu_hafizasi |
| 109 | Kullanıcı | Bekleyen kutu listesi binlerce satır olur, panel ağırlaşır | Coin başına girişe en yakın 5 kutu saklanır | test_izlenen_kutular |
| 110 | Ayar | Eski kuraldan açık kalan işlem yeni yerleri doldurur | Yalnız bu kuralın işlemleri yer sayar; coinde eski işlem varken yenisi açılmaz | test_eski_kural_kaydi_sayilmaz, test_yer_siniri |
| 111 | Limit/ban | 15m kutunun onayı için 5m mum da istenir, istek üçe katlanır | Ağırlığı 1 olan tek istek; coin başına 2200 mumluk 5m geçmişi yalnız ilk açılışta iner. 200 coinde dakikada ortalama 58 ağırlık | test_dilim_istek_sayisi |
| 112 | Mantık | Kırılan kutudan hem eski yönde hem ters yönde işlem açılır | Kutu uzak kenarın ötesindeki ilk kapanışta eski yönünde biter, ters kutu o andan başlar | test_kirilan_kutu |
| 113 | Veri | Ömrünün sonunda kırılan kutu 16 mum daha yaşar, eldeki geçmiş yetmez; kutu listeden erken düşer | Üst dilimden 60 mum, 1h'ten 2900, 4h'ten 2900, 1d'den 870 mum istenir; kutu 32 üst mum elde tutulur | test_gecmis_boyu, test_hacim, test_kirilan_kutunun_omru |
| 114 | Mantık | İğne, ömür bittikten sonraki kapanış ya da ikinci kırılma yeni kutu sayılır | Yalnız ömür içinde kapanan mum; kırılan kutu bir daha kırılınca biter | test_kirilan_kutu, test_kirilan_kutunun_omru |
| 115 | Test↔canlı | 5 dakikada bir taramada 15m, 1h ya da 4h mumunun eski BoS'u yeniden açılır | Yalnız son taramadan sonra kapanan mumun girişi yenidir; `gorulen` listesi ikinciyi önler | test_onbes_dakika_taramasi, test_tarama_ve_ayni_sinyal_bir_kez |
| 116 | Mantık | Aynı aralıktan bir kutu long, kırılan bir başkası short verir; coinde iki ters işlem açılır | Coinde tek işlem; kırılan kutu sıranın sonunda | test_iki_kurgu_ayni_coin, test_kirilan_kutu_kendi_yerinde |
| 117 | Kullanıcı | "Dürbün long kutusuydu, neden short açtı" anlaşılmaz | Mesajda "kutusu ters yönde kırıldı", panelde ve sayfada "kırılan dürbün" yazar, sonucu ayrı sayılır | test_kirilan_kutu_kendi_yerinde |
| 118 | Mantık | Kırılan kutular çoktur, öteki yerleri doldurur | A8: kendi 5 yeri, en son sırada | test_kirilan_kutu_kendi_yerinde |
| 119 | Mantık | 15m kutunun onayı eski alışkanlıkla 15m mumdan alınır | A4: 15m kutu yalnız 5m muma bakar; 5m verisi yoksa giriş yok | test_onbes_dakikalik_kutu_bes_dakikada_kirilir |
| 120 | Sayısal | 5m mumda ATR küçük kalır, stop masrafa göre çok daralır | 5m onayda stop 4 ATR öteye konur; %0,3'ten yakınsa işlem yok | test_onbes_dakikalik_kutu_bes_dakikada_kirilir, test_stop_sinirlari |
| 121 | Test↔canlı | Geçmiş testte 5m'de açılan işlem 15m mumun başından yürütülür, giriş öncesindeki hareket sonuç sayılır (ölçerken yakalandı) | Çeyrek saate kadar 5m mumla, sonrası 15m mumla yürütülür; bot kodu ile karşılaştırılır | test_olcum_kodu_ayni |
| 122 | Mantık | 5 dakikanın katları çoktur, küçük kutunun yerini yer (ölçüldü: küçük kutunun işlem başı kazancı düştü) | A7b: bu dilimler yalnız `her` yerinde sayılır, kırılanları aranmaz | test_bes_dakikanin_katlari |
| 123 | Limit | Geçmiş uzadıkça bot belleği doldurur | Coin başına en çok 10.200 mum tutulur; 200 coinde yaklaşık 560 MB | test_gecmis_boyu |
| 124 | Kod | Panelde tanımsız bir ad kalır, özet kartları yenilenmez ("Yenileme hatası") | Kullanılan her ad modülde tanımlı mı diye bakılır | test_tanimsiz_ad_yok |
| 125 | Ağ | Borsa bir an "pozisyon yok" der (geç ya da boş yanıt), bot stopu siler ve işlemi unutur | B8: aradan en az 45 saniye geçen iki sorgu 0 demeden stop ve kayıt silinmez | test_tek_sifir_yanit_stopu_silmez, test_kapatmada_tek_sifir_yetmez |
| 126 | Yeniden başlatma | Açılışta durum dosyası bir an kilitli (antivirüs, OneDrive): bot boş başlar, sağlam dosyanın üstüne yazar | 10 kez yeniden denenir, yine açılmazsa bot başlamaz ve nedenini yazar. Bozuk dosya yedeklenemiyorsa da başlamaz | test_kilitli_durum_dosyasi, test_bozuk_durum |
| 127 | Yeniden başlatma | Emir ile stop isteği arasında program kapanır, pozisyon stopsuz kalır | B4: önce stop. Emir gitmeden kapanırsa kalan stop açılışta silinir | test_stop_emirden_once, test_borsa_pozisyonsuz_stop_almazsa, test_emir_gitmezse_stop_silinir, test_acilista_emirsiz_stop_silinir |
| 128 | Kullanıcı | Bot, kullanıcının aynı coindeki bekleyen emrini siler ya da kâr-al emrini kendi stopu sanır | B8: yalnız kendi kimliğini taşıyan emirler silinir; stop sayılması için pozisyonun tamamını kapatan stop emri olmalı. Kullanıcının bekleyen emri ya da stopu olan coinde işlem açılmaz; ters yönde elle açılan pozisyona dokunulmaz | test_kullanici_emrine_dokunulmaz, test_kar_al_emri_stop_sayilmaz, test_kullanicinin_stopu_varken_emir_yok, test_ters_yonde_elle_pozisyon |
| 129 | Kullanıcı | Kayıt kaybolmuşken /acil "açık pozisyon yoktu" der, pozisyon açık kalır | Borsadaki pozisyonlar da listelenir: botun kaydında olmayanlar adıyla yazılır | test_acil_kayitsiz_pozisyonu_soyler |
| 130 | Eşzamanlılık | Acil durdurma dosyası yarım yazılır, "acil yok" sayılır | Atomik yazma; dosya varsa ama okunamıyorsa acil durdurma açık sayılır | test_acil_dosyasi_okunamazsa |
| 131 | Ağ | Telegram'a ulaşılamaz, takip ve tarama dakikalarca bekler | Mesajlar ayrı iş parçacığında sırayla gider, bot beklemez; komut dinleme sıranın önüne geçer | test_telegram_yavasken_bot_beklemez |
| 132 | Eşzamanlılık | Telegram dinlemesindeki ya da özetteki bir hata turun kalanını (takip, cüzdan) atlatır | Turun her adımı ayrı yakalanır. Takip hata verdiyse o tur yeni işlem aranmaz | test_adim_hatasi_turu_durdurmaz |
| 133 | Kullanıcı | Bot her turda hata verir, kimse bilmez; panel yeşil yanar | 3 tur üst üste hata sahibine yazılır; panel 20 dakikadır kayıt yazmayan botta sarı yanar | test_adim_hatasi_turu_durdurmaz, test_panel_durgun_bot |
| 134 | Kullanıcı | İşlem mesajı gelir ama borsaya emir gitmemiştir, nedeni söylenmez | Cüzdan açıkken gönderilmeyen her emir nedeniyle yazılır (bağlantı yok, coin kapalı, coinde pozisyon var, acil durdurma) | test_gonderilmeyen_emir_nedeni |
| 135 | Ağ | Sonucu bilinmeyen emir gitmemiş çıkar, kayıt sessizce silinir | "Emir borsaya ulaşmamış" diye yazılır | test_belirsiz_emir_yoksa_birakilir |
| 136 | Ayar | `.env` dosyasında `CUZDAN_RISK=0,5` ya da boş değer botu açılışta çökertir | Virgül noktaya çevrilir, okunamayan değer yerine varsayılan kullanılır | test_env_virgul |
| 137 | Limit | Listeden çıkan coinlerin mumları bellekte kalır, bellek yalnız büyür | Liste yenilenince listede ve açık işlemde olmayan coinlerin mumu, kutusu ve ölçüleri silinir | test_listeden_cikan_bellekten_silinir |
| 138 | Sayısal | İşleme göre değişen risk payı 1'i geçer, gerçek hesabın %0,5 tavanı delinir | Cüzdan payı en çok 1 sayar | test_pay_en_cok_bir |
| 139 | Limit | Cüzdan açıkken tarama her 20 coinde bütün pozisyonları sorar, 30 pozisyonda 5 dakikalık tarama bir dakikayı aşar | Tarama sürerken yalnız emri bekleyen ya da stopu olmayan kayıt sorulur | test_uzun_taramada_borsa_izlenir, test_taramada_yalniz_korumasiz_sorulur |
| 140 | Sayısal | Stopu geniş short'ta 8R ya da 16R hedef sıfırın altına düşer, borsa hedef emrini her dakika reddeder | Hedef emri konmaz, mesajda söylenir; işlem stopla ya da süreyle kapanır | test_hedef_sifirin_altinda |
| 141 | Veri | Günlük mum gelmemiştir, karşı kutu görülmez; "önü açık" sanılıp risk büyür | Günlük mum yoksa ölçülemedi sayılır, soru 0 puan alır | test_karsi_kutu |
| 142 | Saat | Karşı kutu, giriş anında olmayan bilgiyle ölçülür (girişten sonra oluşan ya da kırılan kutu) | Yalnız giriş anına kadar oluşmuş kutular ve kapanmış 1h mumlar | test_karsi_kutu |
| 143 | Veri | Dört sorudan biri cevaplanamaz, işlem yine de büyük riskle açılır | Cevapsız soru 0 puan; büyük pay en az 3 evet ister | test_risk_dort_soruya_gore |
| 144 | Sayısal | 30 işlem aynı yönde açıkken piyasa döner, hepsi birlikte stop olur | Toplam açık risk sınırı 10 birim (risk %1'de kasanın %10'u) | test_toplam_risk_siniri |
| 145 | Yeniden başlatma | Kural değişince eski açık işlemler sınıra sayılmaz, toplam risk iki katına çıkar | Sınıra bütün açık kayıtlar girer; payı yazmayan kayıt 0,25 sayılır | test_toplam_risk_siniri |
| 146 | Ayar | Risk %1'den büyük yazılır, 10 birim kasanın %20-30'u olur | Kâğıtta sınır riskle küçülür; cüzdan borsadaki gerçek adetlerle ayrıca sayar | test_toplam_risk_siniri, test_cuzdan_toplam_risk |
| 147 | Eşzamanlılık | Sonucu bilinmeyen emir sınıra sayılmaz, sonra dolduğu anlaşılır | Bilinmeyen emir tam riskle (pay 1) sayılır | test_cuzdan_toplam_risk |
| 148 | Kullanıcı | Demo aylarca kötü gider, kimse durma sınırına bakmaz | Sınır aşılınca günlük özette yazılır; okunamayan satır atlanır | test_durma_siniri |
| 149 | Test↔canlı | Karşı kutu ya da risk payı botta ölçümdekinden farklı çıkar | `esit` iki kodun karşı kutu uzaklığını her girişte karşılaştırır | test_olcum_kodu_ayni |
| 150 | Sayısal | Karşı kutu tam 1R ya da 2R ötededir, ondalık hatası onu 0,9999R sayar; bot ile ölçüm ayrı cevap verir (LINK, 19.04.2026) | Uzaklık iki kodda da 6 basamağa yuvarlanır | test_karsi_kutu, test_olcum_kodu_ayni |

| 151 | Veri | ChoCh kutunun uzağında olmuştur, geri dönüşlü yol yine de girer | A4d: kırılan tepe kutu kenarını en çok çeyrek boy geçebilir, yoksa ChoCh sayılmaz | test_geri_choch_kutu_icinde |
| 152 | Veri | Yalnız ChoCh ya da yalnız BoS ile işlem açılır | İki kırılım da şart: ChoCh, sonra geri dönüş, sonra BoS; biri eksikse giriş yok | test_geri_donuslu_yol, test_geri_donmeden_bos_yok |
| 153 | Veri | ChoCh'tan sonra en derin dip kırılır, bot bozulmuş dönüşe girer | ChoCh silinir, yeni ChoCh aranır | test_geri_dip_kirilirsa_bastan |
| 154 | Saat | Geri dönüş mumu aynı anda BoS sayılır; mum içinde hangisinin önce olduğu bilinmez | BoS en erken geri dönüşten sonraki mumda olur | test_geri_donmeden_bos_yok |
| 155 | Veri | Denge beklenirken geri dönüşün dibi kırılır, stop çoktan aşılmışken girilir | Dip kırılınca bu yol biter | test_geri_denge_beklerken_dip |
| 156 | Eşzamanlılık | İki yol aynı kutuda aynı anda ya da art arda giriş verir, coinde iki işlem açılır | Aynı yer ve yönde tek aday kalır, coinde tek açık işlem olur (A8) | test_iki_yol_tek_islem |
| 157 | Kullanıcı | İşlemin hangi yoldan açıldığı görünmez, sonuçlar ayrılamaz | Formasyon adına "geri dönüşlü" yazılır: mesaj, panel, web ve sonuç dosyası | test_geri_yol_gorunur |
| 158 | Test↔canlı | İkinci yol botta ölçümdekinden başka yerde girer | `esit` giriş yolunu ve geri dönüş dibini de karşılaştırır | test_olcum_kodu_ayni |
| 159 | Mesaj | İki yol da beklerken aynı kutu panelde iki kez görünür, beş kutuluk listeyi doldurur | Kutu bir kez, girişe yakın olan yolun aşamasıyla yazılır | test_iki_yol_bir_satir |
| 160 | Test↔canlı | Borsa saatlerce durur; ölçüm duruş öncesinden kalan alıcı-satıcı dengesiyle girer, bot ise taze veri bekler | Bot bayat dengeyle girmez; ölçüm kodu da artık bayat dengeyi yok sayar | test_borsa_durunca_denge |

| 161 | Yeniden başlatma | Bot kapanıp açılınca bekleyen emirler "eski kuralın emri" sanılıp silinir | Açılışta yalnız başka kuralın emirleri silinir | test_bekleyen_emir_acilista_kalir |
| 162 | Veri | Fiyat emre değmeden işlem açılmış sayılır ya da değdiği halde sayılmaz | 1m mumun dibi (short'ta tepesi) emre değmeden dolmaz; açık kalan süre kaldığı mumdan taranır | test_emir_dolar |
| 163 | Saat | Emrin dolduğu mumda hedef de görülür; hangisinin önce olduğu bilinmez, kâr yazılır | Dolduğu mumda yalnız stopa bakılır | test_emir_doldugu_mumda |
| 164 | Veri | Fiyat dolmadan hedefe gider, sonra geri gelip eskimiş emri doldurur | Hedef önce görülürse emir silinir | test_emir_silinir |
| 165 | Saat | Emir haftalarca bekler, kutu çoktan eskimiştir | Kutunun 16 üst mumluk ömrü dolunca silinir | test_emir_silinir |
| 166 | Veri | ChoCh'tan sonra dip kırılır ya da tek kırılım vardır, emir yine yazılır | Dip kırılınca ChoCh silinir; BoS olmadan emir yok | test_emirli_kirilim |
| 167 | Veri | Kutu daha kapanmadan emir yazılır, sonra mum bozulur, kutu hiç oluşmaz | Emir en erken kutunun kapanışında yazılır | test_emirli_yol |
| 168 | Zaman | Emir yazılırken fiyat çoktan emrin yerini geçmiştir, limit emir hemen dolar | Hem BoS anındaki kapanış hem anlık fiyat Fibonacci 1'in ötesinde olmalı | test_emir_fiyat_gecmis |
| 169 | Eşzamanlılık | Aynı coinde iki yol birden işlem tutar, borsada iki işlem birleşir | Coinde açık işlem ya da bekleyen emir varken ikinci emir yazılmaz | test_emir_coini_ve_yeri_tutar |
| 170 | Limit | Onlarca emir aynı anda dolar, toplam risk sınırı aşılır | Bekleyen emir yerini ve risk payını baştan tutar | test_emir_coini_ve_yeri_tutar |
| 171 | Borsa | Kâğıtta emir silinir, borsada kalır, günler sonra dolar | Silme borsaya da gider; olmazsa kayıt durur, her turda yeniden denenir | test_emir_silinince_borsadan_da |
| 172 | Borsa | Kâğıtta dolar, borsada fiyat tam değmediği için dolmaz; sonuçlar ayrışır | Kâğıtta dolduktan 15 dakika sonra borsadaki emir silinir | test_kagitta_dolan_borsada_dolmazsa |
| 173 | Borsa | Borsada dolar, kâğıtta henüz dolmamıştır; kâğıt emri silince pozisyon sahipsiz kalır | Kâğıt işlemi biterse borsadaki pozisyon da kapatılır | test_borsada_once_dolarsa |
| 174 | Limit | Günlük zarar sınırı aşılır, önceden yazılmış emirler dolmaya devam eder | Sınır aşılınca bekleyen emirler borsadan geri çekilir | test_gunluk_sinirda_bekleyen_emir |
| 175 | Kullanıcı | Bekleyen emir açık işlem sanılır ya da hiç görünmez | Mesaj "emir yazıldı", "emir doldu", "emir silindi" diye ayrılır; panelde ve web sayfasında "emir bekliyor" yazar | test_emir_mesajlari, test_emir_panelde |
| 176 | Veri | Engulf tek başına kutu sayılır | A2b: dürbün ya da at nalı desteği yoksa giriş yok | test_engulf_yalniz_destek |
| 177 | Veri | Hedef, kırılmış ya da zayıf bir karşı kutuya konur | A5d: hacim en az 3 kat, 1h kapanışla kırılmamış, giriş anına kadar oluşmuş | test_hedef_baskin_kutu |
| 178 | Sayısal | Karşı kutu çok yakındır, hedef masrafı karşılamaz | En az 3R; yakındakiler atlanır | test_hedef_baskin_kutu |
| 179 | Veri | Fibonacci'nin 0 ve 1'i yanlış yere konur (short'ta ters, kutu dışarıda kalır, henüz kapanmamış mum sayılır) | Uçlar elle hesaplanan örnekle ve short long'un aynasıyla sınanır; yalnız emir anında kapanmış mumlara bakılır | test_fibonacci_araligi, test_emirli_yol |
| 180 | Test↔canlı | Emirli yol botta ölçümdekinden başka yerde emir yazar | `esit` emir fiyatını, stopu, hedefi, dolma anını ve sonucu karşılaştırır | test_olcum_kodu_ayni |
| 181 | Yeniden başlatma | Bot kapalıyken emir dolar ve stop olur, kayıt "bekliyor" kalır | Açılınca aradaki mumlar sırayla işlenir: dolma, stop ya da hedef | test_emir_kapaliyken_dolar |
| 182 | Zaman | Bir coinde aynı kutudan emir silindikten sonra yeniden yazılır | Kutu ve an kimliği görülenlere yazılır, ikinci kez aday olmaz | test_emir_bir_kez |
| 183 | Eşzamanlılık | Bekleyen emir, aynı coinde çıkan piyasa girişini engeller; ya da emir silinmeden giriş açılır, sonra o da dolar | Dolmamış emir bütün şartları geçen girişe yol verir: önce emir silinir (borsadan da), sonra giriş açılır. Borsadaki emir silinemediyse ya da dolmuşsa yeni giriş borsaya gönderilmez | test_emir_yol_verir, test_emir_borsadan_silinemezse |
| 184 | Veri | 15m geçmişi kısa kalır, dip ya da tepe pencerenin dışında kaldığı için yanlış yere Fibonacci çekilir | 15m mum sayısı 1300'e çıkarıldı (11 saatlik kutunun ömrünün sonuna yeter); yetmezse emir yok | test_gecmis_boyu, test_fibonacci_araligi |
| 185 | Mantık | Kapanış yeni tepeyi geçer ama kutuyu geçmez, birkaç mum sonra kutu da geçilir; tepe unutulduğu için BoS hiç sayılmaz | İkisinin de üstünde kapanana kadar tepe akılda kalır | test_emirli_kirilim |
| 186 | Limit | Küçük kutular çok sık emir yazar, 10 yerin hepsini doldurur, kazandıran büyük kutulara yer kalmaz | 4 saatten küçük kutu en çok 5 yer tutar, risk payı yarımdır | test_emir_kucuk_kutu |
| 187 | Zaman | 5m kırılımda emir anı 15m mumun ortasına düşer; fiyat 10 dakika eski mumdan okunur | 15m-25m ve 5 dakikanın katı kutularda son 5m kapanışı okunur | test_emirli_dilimler |
| 188 | Veri | Fibonacci mumunun (10m) süresi tabloda yoktur, 5m kırılım gelen coinin taraması hatayla durur (kodlarken test yakaladı) | 10m dilim tablosuna eklendi; 5m kırılımlı yol gerçek mumla baştan sona sınanır | test_emirli_5m_kirilim |
| 189 | Veri | Borsa bir süre durmuş, mumlar eksiktir; bot Fibonacci için geçmişi yetersiz sanıp emri atlar (`esit` yakaladı) | Geçmişe saatle değil mum sayısıyla gidilir | test_fibonacci_araligi |

| 190 | Mantık | Hedef kutunun tam kenarındadır; fiyat kenara değmeden döner, kâr masada kalır | Hedef kenardan 0,1R önce | test_hedef_baskin_kutu |
| 191 | Mantık | 1,5R - 3R arasındaki baskın kutu yok sayılır, fiyat oradan döner | En az uzaklık 1,5R; daha yakını atlanır (hedef 1,4R'nin altına inmez) | test_hedef_baskin_kutu |
| 192 | Mantık | Aynı mumda hem 2R hem son hedef görülür | Fiyat önce 2R'den geçer: BTC tersse 2R'de kapanır, değilse hedefte | test_iki_r_btc |
| 193 | Mantık | Aynı mumda hem stop hem 2R görülür | Önce stop sayılır | test_iki_r_btc |
| 194 | Mantık | BTC 2R geçildikten sonra döner, bot yeniden karar verip çıkar | Karar bir kez, 2R'nin ilk görüldüğü mumda verilir ve kayda yazılır | test_iki_r_btc |
| 195 | Mantık | Hedef zaten 2R'den yakındır ya da işlem geniş stoptur; 2R kontrolü yanlışlıkla çalışır | Kontrol işlem açılırken yalnız hedefi 2R'den uzak olanlara yazılır | test_iki_r_kimde |
| 196 | Zaman | BTC'nin kapanmamış mumu ya da sonradan oluşan yönü kullanılır (geçmişi bilerek karar) | İşlenen mumun açılışına kadar kapanmış son 1h mum okunur | test_btc_yonu_zamani |
| 197 | Veri | BTC mumu gelmez ya da bayattır; bot yönü bilmeden hedefe bırakır ya da kapatır | O işlemin takibi o tur atlanır, veri gelince kaldığı mumdan sürer; "veri gelmiyor" sayacı artmaz | test_btc_gelmezse_beklenir |
| 198 | Yeniden başlatma | Bot kapalıyken 2R geçilir, BTC sonra yön değiştirir; açılınca bugünkü yönle karar verilir | Aradaki mumlar sırayla, o saatin BTC yönüyle işlenir. "2R geçildi" bilgisi kayıtta durur | test_btc_gelmezse_beklenir, test_iki_r_btc |
| 199 | Borsa | BTC yön değiştirir ama borsadaki hedef emri eski yerinde kalır | Her turda kâğıttaki hedefle karşılaştırılır, farklıysa taşınır | test_hedef_emri_tasinir |
| 200 | Borsa | Eski hedef emri silinmeden yenisi konur, iki emir birden kalır | Önce silinir, açık emir listesinden doğrulanır; hâlâ duruyorsa yenisi konmaz | test_hedef_tasinamazsa |
| 201 | Borsa | Hedef emri bir kısmı dolduktan sonra taşınır, yeni emir pozisyondan büyük olur | Yeni emrin adedi borsadaki kalan pozisyondur | test_hedef_emri_tasinir |
| 202 | Borsa | Taşıma sırasında pozisyon kapanır, boşa emir konur | Kalan pozisyon sıfırsa emir konmaz, sonraki tur kapanışı işler | test_hedef_tasinamazsa |
| 203 | Test↔canlı | BTC saat başında yön değiştirir, borsadaki emir 1-2 dakika sonra taşınır; arada 2R görülürse kâğıt ile borsa ayrılır | Önlenemez, süre en çok birkaç dakikadır. Kâğıt kapandıysa borsadaki de kapatılır; fark B9'da görünür | test_hedef_emri_tasinir |
| 204 | Test↔canlı | Bottaki 2R kararı ölçümdekinden farklı çıkar | `esit` hedefi, sonucu ve bitiş anını iki kodda karşılaştırır | test_olcum_kodu_ayni |
| 205 | Ayar | Güncellemeden önce açılmış işlem yeni kuralla kapanır, sonuçlar karışır | Eski kaydın 2R bilgisi yoktur; kendi hedefiyle biter ve sayılmaz (kutu_14 adı) | test_iki_r_kimde |
| 206 | Test↔canlı | Emir yazılırken son kapanış hedefi geçmiş, sonraki açılış geri gelmiş: ölçüm emri yazar, bot yazmaz (`esit` yakaladı) | Ölçüm de son kapanışa bakar; `esit` 30 coinde 5652 girişin hepsini aynı buldu | elle (`gecmis_test.py esit`) |

| 207 | Mantık | Ters yönün ağır bastığı bekleyen emirler sayılmaz, yeni emir tam riskle yazılır | Toplama dolmamış emirler ve eski kuraldan kalan işlemler de girer (E6b, `_net_risk`) | test_emir_yarim_risk |
| 208 | Mantık | İki yön tam eşitken ondalık hatası yüzünden risk bazen yarıya iner | Sıfırın milyarda bir altı sıfır sayılır | test_emir_yarim_risk |
| 209 | Yeniden başlatma | Emir yazıldıktan sonra açık işlemler değişir ya da bot yeniden açılır; risk oynar, borsadaki adet kayıttan ayrılır | Pay emir yazılırken kayda girer, sonra yalnız kayıttan okunur | test_emir_yarim_risk |
| 210 | Test↔canlı | Yarım risk ölçümde ve botta farklı işleme uygulanır | Aynı aday sırası iki koda verilir, açılanlar ve payları karşılaştırılır | test_yarim_risk_iki_kod |
| 211 | Borsa | Yarım riskte adet borsanın en küçük emrinin altında kalır | Emir gönderilmez, sahibine yazılır, kâğıtta sürer; risk emri sığdırmak için büyütülmez | test_emir_yarim_risk_borsada |
| 212 | Kullanıcı | Emirli iki işlemin riski farklı, nedeni anlaşılmaz | Mesajın "Neden" satırında "açık işlemler ters yönde, risk yarım" yazar | test_emir_yarim_risk |

"elle" yazan satırın otomatik testi yok: **EKSİK**.
