# %70 isabet ve ayda 40R araştırması (2. tur)

Bu belge araştırma kodundan önce yazıldı. Bota kural eklemez; eklenecek kural önce `SADE_ALGORITMA.md`'ye girer.
R = işlemin ilk stopuna kadar olan risk. Kabul: **%70 kârlı işlem, ayda 40R, düşüş en çok 100R**, maliyet dahil.

## Algoritma

| # | Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|---|
| 1 | Bütün USDT vadeli coinleri indir, **kapatılanlar dahil** | Binance resmi arşivi: 5m mum, fonlama | coin başına parquet | Dosya 7 denemede inmezse coin "eksik" listesine yazılır, ölçüme girmez |
| 2 | Veriyi denetle | parquet | temiz mumlar | Sıra bozuk, fiyat ≤ 0 ya da boşluk varsa o aralıkta işlem yok |
| 3 | Dönemleri ayır | temiz mumlar | tasarım 2020-22, deneme 2023, **mühürlü 2024-26** | Kod mühürlü döneme yalnız `--ac` ile bakar; her açılış aşağıdaki deftere yazılır |
| 4 | Fikri tasarım döneminde ölç | giriş kuralı | işlem, isabet, R/işlem, R/ay, düşüş | 100'den az işlem ya da t < 2: fikir elenir |
| 5 | Denemede doğrula | 4'ten geçen, ayarı donmuş kural | aynı sayılar | Kazanç yarıdan fazla düşerse elenir |
| 6 | Mührü bir kez aç | 5'ten geçen kural | son sayı | Tutmazsa kural değiştirilip aynı mühürde yeniden denenmez |
| 7 | Raporla | bütün denemeler | tablo | Hedef tutmazsa öyle yazılır |

Kutu girişlerinin 2024-26'sına 1. turda bakıldı. Onlar için mühürlü veri, eski 200 coinlik listede **olmayan** coinlerdir.

## Hata kataloğu

| Hata | Belirti | Önlem | Test |
|---|---|---|---|
| Yalnız yaşayan coinleri seçmek | geçmiş fazla iyi | kapatılan coinler dahil | coin sayısı ve erken biten coin sayısı yazılır |
| Geleceği görmek | gerçek dışı isabet | sinyal kapanan mumdan, giriş sonraki açılıştan | gelecekteki mumlar bozulunca sinyal değişmemeli |
| Aynı mumda stop ve hedef | isabet şişer | önce stop sayılır | elle kurulmuş mum |
| Limit emrin dolduğunu varsaymak | hayali kâr | fiyat emri en az 5 baz puan geçmeli | elle kurulmuş mum |
| Maliyeti eksik saymak | küçük kâr gerçek sanılır | gidiş dönüş %0,15, gerçek fonlama | maliyet 0 iken fark sıfır olmalı |
| Çok ayar deneyip şanslısını seçmek | mühürde çöküş | mühür defteri, denenen ayar sayısı yazılır | defter |
| Aynı anda batan işlemler | düşüş gizli kalır | açık işlemler her gün fiyatlanır, haftalık kümeli t | düşüş günlük hesaplanır |
| Kapatılan coinde açık işlem | zarar kaybolur | son fiyattan kapatılır | verisi erken biten coin |
| Hacimsiz coin | emir dolmaz | son 24 saat hacmi en az 5 milyon USDT | eşik altı işlem yok |
| Saat / birim karışması | kaymış mum | ms'ye çevrilir, UTC | mum aralığı 5 dakikanın katı |
| Ağ kopması, yarım dosya | eksik ay | yeniden dene, geçici ada yazıp taşı | eksik ay sayısı |

## Mühür defteri

(her açılış: tarih, kural, sonuç)

**1. açılış, 2026-12-29. Sayılara bakılmadan önce yazılan kural (S1):**
- 4 saatte bir, son 24 saat hacmi ≥ 5 milyon USDT olan bütün vadeli coinler sıralanır. Sıralama: üç etiket (1 günlük, 2 ve 3 oynaklık stoplu sonuç) × üç ağaç boyu LightGBM ortalaması, her yıl başında yalnız geçmişle yeniden eğitilir.
- En üst %10 long, en alt %10 short. Giriş sinyalden 5 dakika sonra piyasadan, coinde bir işlem.
- Stop 3 × günlük oynaklık, hedef stopun 0,35'i, en çok 10 gün. Maliyet %0,15 + gerçek fonlama.
- Tasarım sonucu: 2022 %73,1 ve ayda +9,8R, düşüş 68R; 2023 %74,0 ve ayda +25,2R, düşüş 44R.
- Kabul: 2024-26'nın üç yılında da isabet ≥ %70, toplamda ayda ≥ 40R, düşüş ≤ 100R.

**S1 sonucu: KALDI.** 2024-26'da isabet %72,0, ayda +0,1R, günlük fiyatlanan düşüş 418R.

| Yıl | İsabet | Ayda | Long | Short |
|---|---|---|---|---|
| 2024 | %72,9 | +13,6R | -0,6R | +14,2R |
| 2025 | %70,6 | -27,0R | -43,4R | +16,4R |
| 2026 | %72,5 | +13,9R | -7,2R | +21,1R |

Bu dönem artık sıralama fikri için mühürlü değildir. Aşağıdakiler **sonuç görüldükten sonra** seçildi, kanıt sayılmaz; yalnız canlı kâğıt işlemle doğrulanabilir.

| 2022 - Kasım 2026 | İşlem/ay | İsabet | Ayda | Düşüş (kapanışa göre) |
|---|---|---|---|---|
| S1'in yalnız short tarafı | 604 | %74,2 | +16,4R | 172R |
| kutu_13 | 176 | %53,2 | +12,9R | 135R |
| Geniş stop, bütün girişler, en çok 20 açık | 90 | %70,4 | +5,1R | 66R |
| Üçü birlikte | 869 | %69,5 | +34,3R | 185R |

Sonradan düzeltme (2026-12-30): veride 170 kadar hisse/emtia kontratı varmış. Çıkarılınca short tarafı ayda +15,6R, %74,1 isabet, 169R düşüş; üçlü de yaklaşık 0,8R azalarak ayda 33,5R olur. Ayrıntı `KAGIT_KOLLAR.md`.

Elenenler: aşırı fiyat iğnesini limit emirle almak ve yeni listelenen coinde short. İkisi de 2023'te t < 2 kaldı.

# 3. tur: açık pozisyon, long/short oranı, prim (2026-12-30)

Bu bölüm hiçbir sonuç ölçülmeden yazıldı. Kabul aynı: **%70 kârlı işlem, ayda 40R, düşüş en çok 100R**, maliyet dahil.

**Yeni veri:** Binance arşivinden 5 dakikalık açık pozisyon, bütün hesapların ve büyük hesapların long/short oranı (Aralık 2021'den beri), vadeli-endeks primi (saatlik). Fonlama 2. turda kullanıldı. Likidasyon kayıtları arşivde yok, onun yerine açık pozisyonun aniden düşmesi kullanılır. Hisse/emtia kontratları ve bot dışı coinler baştan çıkarıldı.

## Algoritma

| # | Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|---|
| 1 | 2022-23 verisini indir | arşiv | coin başına saatlik tablo | 7 denemede inmezse coin "eksik" yazılır, boş kalır |
| 2 | Denetle | tablo | kapsama oranı, bozuk satır sayısı | Değer ≤ 0 ya da 1 saatten eskiyse boş sayılır, o anda sinyal yok |
| 3 | Fikirleri 2022-23'te ölç | F1-F5 | isabet, R/ay, t | t < 3 ya da iki yıldan biri zararda: elenir |
| 4 | Kuralı dondur, deftere yaz | 3'ten geçenler | yazılı kural | Geçen yoksa sınav açılmaz, "bulunamadı" yazılır |
| 5 | 2024-26 yeni verisini indir ve sınavı **bir kez** aç | donmuş kural | son sayı | Kalırsa aynı dönemde düzeltilip yeniden denenmez |
| 6 | Geçen kural kâğıt kollara eklenir | | canlı kayıt | Gerçek emir yalnız mevcut kilit açılınca |

## Fikirler

- **F1 Sıralama + yeni veri:** 2. turun kuralı aynen, özelliklere açık pozisyon, oran ve prim eklenir. Aynı dönemde eski özelliklerle yan yana ölçülür; ölçülen şey aradaki farktır.
- **F2 Tasfiye sonrası dönüş:** 4 saatte sert hareket ve açık pozisyonda sert düşüş birlikteyse hareketin tersine giriş. Kontrol: aynı hareket, pozisyon düşmeden.
- **F3 Kalabalığın tersi:** bütün hesapların oranı coinin kendi 30 gününe göre uçtaysa tersine giriş; büyük hesaplar ters yöndeyse ayrı ölçülür.
- **F4 Pozisyon birikmesi:** fiyat sakinken açık pozisyon hızla artmışsa ilk kırılma yönünde giriş.
- **F5 Prim ucu:** vadeli fiyat endeksten aşırı uzaklaştıysa kapanma yönünde giriş.
- **F6 Kutu girişini açık pozisyonla seçmek:** botun kutu_13 işlemlerinde giriş anındaki açık pozisyon değişimi ve oranlar kazananı kaybedenden ayırıyor mu? Kontrol: rastgele aynı sayıda işlem.

Hepsinde giriş sinyalden 5 dakika sonra piyasadan. İki çıkış ölçülür: stop 3 oynaklık ve hedef 0,35 stop (isabet için), stop 2 oynaklık ve hedef 1 stop (kazanç için).

## Sınav neden tam temiz değil

2024-26'nın fiyatlarına 2. turda bakıldı: long'un kaybettirdiği, short'un kazandırdığı biliniyor. Bu bilgi kurala sokulmaz: "yalnız short" seçimi 2022-23'te de gerekçelenmedikçe yapılmaz. Yeni verinin 2024-26 kısmı sınav gününe kadar indirilmez. Eşik t ≥ 3'e çıkarıldı ve son söz canlı kâğıt işlemindir.

## Ek hata kataloğu

| Hata | Belirti | Önlem | Test |
|---|---|---|---|
| Veri o anda henüz yayımlanmamış | hayali kâr | yalnız damgası sinyalden en az 5 dk eski kayıt | kayıt damgası ≤ sinyal - 5 dk denetlenir |
| Dosya içi satırlar karışık sırada (2024 sonrası) | yanlış son değer | damgaya göre sıralanır | karışık sıralı örnek |
| Büyük hesap oranı 2022'nin bir kısmında boş | sahte sıfır | boş kalır, doldurulmaz | boş oranı yıl yıl yazılır |
| Sözleşme çarpanı ya da adet değişimi açık pozisyonu sıçratır | sahte sinyal | değişim hem adet hem dolar üzerinden sınırlanır | tek saatte 5 kattan büyük sıçrama boş |
| Aynı piyasa hareketinde yüzlerce coin sinyal verir | t şişer | haftalık kümeli t | `oz` |
| Çok fikir deneyip şanslısını seçmek | sınavda çöküş | denenen her ayar deftere sayı olarak yazılır | defter |

## Defter

**2026-12-30, 2022-23, 254 coin. Sınav AÇILMADI: hiçbir fikir eşiği geçmedi.** Denenen ayar: F2-F5'te 21 kural x 2 çıkış, F6'da 38 özellik, F1'de 4 model x 2 özellik takımı x 2 çıkış.

| Fikir | En iyi hali | 2022 | 2023 | Karar |
|---|---|---|---|---|
| F1 sıralama + yeni veri (Tem 2022 - Ara 2023) | %74,1 isabet, ayda +26,6R (eski özelliklerle +19,8R) | | | Elendi: aradaki fark t +1,9; tek tek tohumlarda t +0,1 ile +1,5; öteki çıkışta tohuma göre -6R ile +3R |
| F2 tasfiye sonrası dönüş | 4s 0,7 oynaklık, pozisyon -%5 | -21R/ay | +5R/ay | Elendi. Kontrol de zararda |
| F3 kalabalığın tersi | z 2, geniş stop: %73 isabet | +6,6R/ay, t 0,5 | +21,9R/ay, t 2,8 | Elendi: 2022 zayıf |
| F4 birikme sonrası kırılma | | zarar | zarar | Elendi |
| F5 prim ucu | z 5: %73 isabet | +1,8R/ay | +2,8R/ay | Elendi: t < 2, çok az kazanç |
| F6 kutu girişini seçmek | 2022'de ayrılan grup %66, +0,41R | | %48, +0,05R | Elendi: 2023'te tutmadı |

F3 ve F1 birbirini doğruluyor: kalabalığın tersinde küçük bir bilgi var, ama masraftan sonra kalan pay hedefe yetmiyor. 2024-26'nın açık pozisyon ve oran verisi hâlâ açılmadı.

# 4. tur: spot akışı ve saat etkisi (2026-12-30, ölçmeden önce yazıldı)

Adımlar, eşikler (t ≥ 3, tasarım yıllarının hepsi artıda) ve tek seferlik sınav kuralı 3. turla aynı. Tasarım dönemi 2021-23, çünkü spot verisi daha eski.

**Yeni veri:** aynı coinlerin Binance spot saatlik mumları (hacim, alıcı payı). Spotta işlem görmeyen coin ve 1000'li sözleşme eşleşmezse boş kalır.

- **F7 Sıralama + spot:** spot/vadeli hacim oranı, spot alıcı payı, spot ile vadeli alıcı payının farkı, spot-vadeli fiyat farkı eklenir. Üç tohumun ortalamasıyla eski özelliklere karşı ölçülür, karar farkın t'sine göre.
- **F8 Spot öncülüğü:** 24 saatte fiyat artarken spot alıcı payı yüksek, vadeli düşükse yönünde; vadeli yüksek, spot düşükse tersine giriş.
- **F9 Saat ve gün etkisi:** 4 saatlik altı dilim x haftanın yedi günü, bütün coinlerde aynı yön. 42 hücre denendiği için eşik t ≥ 4.

| Ek hata | Önlem | Test |
|---|---|---|
| Spot mumu kapanmadan kullanılır | damga = mum kapanışı, sinyal yalnız kapanan saatten | gelecekteki satırlar bozulunca özellik değişmemeli |
| 1000PEPE gibi sözleşmede ad ve fiyat ölçeği farklı | ad eşlenir, fiyat çarpanla düzeltilir | fark ±%10'u aşarsa boş |
| 2025 sonrası arşivde zaman mikro saniye | ms'ye çevrilir | damga 3600000'in katı |

## Defter

**F7-F9 (2026-12-30):** F9 elendi (en yüksek t 2,7; eşik 4). F7 ve F8, aşağıdaki veri hatası yüzünden geçersiz; "coin sıralaması tek başına giriş olamaz" şartı geldiği için F7 yeniden ölçülmedi.

## Veri hatası: alıcı payı fiyatla çarpılmış (2026-12-30)

`arastirma/f3.py`, zaten USDT olan alıcı hacmini bir de kapanışla çarpıyordu. `al4/al24/al168` pay yerine fiyat seviyesine dönmüştü. 2. turdaki S1 sayıları, 3. turdaki F1 ve kâğıt short modeli bu veriyle üretildi. Canlı kod payı doğru hesapladığı için model canlıda eğitildiğinden farklı girdi görüyordu. Karşılaştırma testi hatayı kaçırdı, çünkü canlı koda aynı hatalı ara tabloyu veriyordu.

- Önlem: pay 0-1 dışına çıkarsa özellik kodu durur. Karşılaştırma testi girdiyi ham arşivden almalı, eğitim kodundan değil.

# 5. tur: her işlem formasyonla açıklanır (2026-12-30, ölçmeden önce yazıldı)

**Yeni şart:** her işlemin girişi adı olan bir formasyona dayanır ve o işlem için gösterilebilir. Coini yalnız puanla seçen S1 hedef adayı değildir, kâğıt kolu kapatılır.

| # | Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|---|
| 1 | Formasyon girişlerini al | kutu → dönüş → ChoCh → BoS listesi, 2022-23 | giriş anı, yön, kutu, stop | Formasyonu olmayan giriş yok |
| 2 | Coinin sıralama puanını ekle | son kapanan 4 saatin puanı (düzeltilmiş veri) | yönüne göre 0-1 puan | Puan yoksa giriş sayılmaz |
| 3 | Süz: puan ≥ 0,9 / ≥ 0,8 / ≥ 0,5; kontrol ≤ 0,2 | | işlem listesi | |
| 4 | Vadeli fiyatta, 5 dk gecikmeyle oynat | üç çıkış: formasyon stopu ve 0,5R; %12 stop ve 0,5R; 3 oynaklık stop ve 0,35R | isabet, R/ay, t, düşüş | |
| 5 | Karar | 2022 ve 2023 ayrı | t ≥ 3 ve iki yıl da artıda: dondur, 2024-26'yı bir kez aç | Geçen yoksa "bulunamadı" |

Ek hata: puan girişten sonra hesaplanmış olabilir. Önlem: puan anı ≤ giriş sinyali, testte denetlenir. Ek hata: spotta bulunan formasyon vadelide işlenir; vadelisi olmayan coin düşer, sayısı yazılır.

## Defter

**5. tur, 74 coin, 2022-23 (3 çıkış x 5 süzgeç = 15 deneme):** hiçbiri t ≥ 3 değil. En iyisi puan ≥ 0,8 ve 3 oynaklık / 0,35R: %73,2 isabet, ayda +3,6R, t +1,9, düşüş 29R (2022 +4,9R; 2023 +2,3R). Aynı çıkışta süzgeçsiz -0,4R, düşük puan -3,1R: puan formasyonu doğru yönde ayırıyor ama kazanç küçük.

**Görülmemiş coin sınavı (ölçmeden önce yazıldı):** kural değişmez (puan ≥ 0,8; stop 3 oynaklık, hedef 0,35R, 10 gün; giriş +5 dk). Botun listesinde olmayan bütün vadeli coinlerde, 2022-23. Geçme şartı: t ≥ 2 ve iki yıl da artıda. Geçerse iki küme birlikte t ≥ 3 ise 2024-26 bir kez açılır.

**Görülmemiş coin sonucu: GEÇTİ.** 171 coin, 2022-23: %73,7 isabet, ayda 340 işlem, +9,9R, t +3,2, düşüş 34R (2022 +7,1R; 2023 +12,6R). Düşük puan kontrolü -10,3R, t -3,2. İki küme birlikte %73,5, ayda +13,5R, t +3,3, düşüş 56R.

**2. açılış, 2026-12-30. Sayılara bakılmadan önce yazılan kural (FP1):**
- Giriş: vadeli mumlarda kutu → dönüş → ChoCh → BoS (bütün dilimler, bot kodunun aynısı), sinyalden 5 dakika sonra.
- Süzgeç: coinin son 4 saatlik sıralama puanı işlem yönünde en üst %20'de. Coinde bir işlem.
- Stop 3 günlük oynaklık, hedef 0,35R, en çok 10 gün. Maliyet %0,15 + gerçek fonlama. Hisse/emtia kontratı yok. Ocak 2024 - Kasım 2026.
- Geçti demek için: isabet ≥ %70, üç yıl da artıda, t ≥ 3. **Hedefe ulaştı** demek için ayrıca ayda ≥ 40R ve düşüş ≤ 100R.
- Bilinen zayıflık: puanın long tarafının 2025'te kaybettirdiği S1'den biliniyor; bu bilgi kurala sokulmadı.

**FP1 sınav sonucu: KALDI.** 664 coin, Ocak 2024 - Kasım 2026: isabet %71,1, ayda 863 işlem, +0,1R, t 0,0, düşüş 273R.

| Yıl | İsabet | Ayda | Long | Short |
|---|---|---|---|---|
| 2024 | %73,0 | +10,7R | -1,3R | +12,0R |
| 2025 | %69,6 | -18,3R | -34,2R | +15,9R |
| 2026 | %71,0 | +7,9R | -8,1R | +16,0R |

**Düzeltilmiş veriyle S1 (karar değişmedi, KALDI):** 2022-23 %73,6 ve ayda +18,0R, t +3,0; 2024-26 %72,3 ve ayda +9,6R, t +1,2, düşüş 287R.

**Sonuç görüldükten sonra (kanıt değil):** yalnız short formasyonu + zayıf coin, 2022 - Kasım 2026.

| | İşlem/ay | İsabet | Ayda | Düşüş |
|---|---|---|---|---|
| Bütün vadeli coinler | 360 | %73,9 | +12,0R | 149R |
| Botun 200 coini (kâğıtta denenen) | 162 | %74,2 | +5,4R | 99R |
| kutu_13 + geniş stop + botun coinlerinde short | 427 | %64,8 | +23,4R | 175R |

# 6. tur: ters formasyonda çıkış ve stop incelemesi (2026-12-30, ölçmeden önce yazıldı)

**Fikir (kullanıcı):** büyük zaman diliminde açık işlem varken küçük zaman diliminde ters formasyon gelirse stopu beklemeden kapat. Çıkış da formasyonla açıklanır.

| # | Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|---|
| 1 | Botun şimdiki işlemleri (kutu_13: %25'i 1R'de, kalan stop girişte, hedef 8R/16R) | 200 coin, 5m mum | temel sonuç | Bilinen sonuçtan ayda 3R'den çok saparsa durulur |
| 2 | Ters formasyonlar: aynı coinde ters yönde tamamlanmış kutu → dönüş → ChoCh → BoS | bütün dilimlerin listesi | an + dilim | Listede yoksa işlem eskisi gibi sürer |
| 3 | Senaryoyu uygula; kapatma, ters BoS kapanışından sonraki 5m mumun **ertesinde** açılıştan | işlem + ters an | yeni R ve bitiş | Aynı mumda önce stop/hedef sayılır |
| 4 | Yerler yeniden dağıtılır (erken kapanan yer boşalır) | bütün adaylar | aylık R, isabet, düşüş | |
| 5 | Karar: 2020-23'te temele göre haftalık fark t ≥ 2 ve 2020-21 ile 2022-23'ün ikisinde de artı | | en iyi **bir** senaryo donar | Geçen yoksa sınav açılmaz |
| 6 | 2024-26 bir kez açılır | donmuş senaryo | son sayı | Fark artı değilse bota eklenmez |

| Senaryo | Ne zaman kapatır |
|---|---|
| Ç1 | İşlemin diliminden küçük herhangi bir dilimde ters formasyon |
| Ç2 | Ç1, yalnız dilim en az işlemin 1/4'ü (çok küçükler gürültü) |
| Ç3 | Aynı ya da daha büyük dilimde ters formasyon |
| Ç4 | Ç1, yalnız işlem o anda kârdaysa |
| Ç5 | Ç1, yalnız işlem o anda zarardaysa (stopu beklememek) |
| Ç6 | Ç1 anında kapatma yok: kârdaysa stop girişe çekilir |
| Ç7 | Ç2, yalnız en az 1R görülmüşse (kalan parçayı korumak) |
| Ç8 | Üst üste iki ayrı ters formasyon |

**Stop incelemesi (kural değil, bilgi):** stop olanlar dilime, yöne, süreye, stoptan önce görülen en iyi kâra göre ayrılır; stoptan sonra 3 gün içinde fiyatın girişe ve 1R'ye dönme oranı ölçülür.

| Ek hata | Önlem | Test |
|---|---|---|
| Ters formasyon anı geleceğe bakar | Yalnız BoS mumunun kapanış anı kullanılır, çıkış ondan sonraki mumlarda | elle kurulmuş örnek: çıkış anı > BoS anı |
| İşlemi açan kutunun kendisi ters sayılır | Yön ve an ayrılır: ters yön ve an > giriş | elle kurulmuş örnek |
| Elenmiş (şartı tutmayan) ters formasyonlar da sayılır | Bilerek bütün tamamlanmış formasyonlar alınır; bot da taramada bunları görür | - |

## Defter

**6. tur sonucu, 2020-23: sekiz senaryonun sekizi de temelden kötü, sınav açılmadı.** Temel (5m mumla): 2020-21 +20,9R/ay, 2022-23 +10,7R/ay.

| Senaryo | 2020-21 fark | 2022-23 fark |
|---|---|---|
| Ç1 küçük dilimde ters formasyon | -3,9R/ay | -11,8R/ay |
| Ç2 çok küçükler hariç | -4,7 | -11,2 |
| Ç3 aynı/büyük dilimde ters | -3,0 | -8,2 |
| Ç4 yalnız kârdayken | -2,0 | -7,1 |
| Ç5 yalnız zarardayken | -3,4 | -5,0 |
| Ç6 kapatma yok, stop girişe | -0,2 | -2,1 |
| Ç7 1R görüldükten sonra | -0,2 | -2,3 |
| Ç8 iki ters formasyon üst üste | -3,2 | -6,4 |

**Stop incelemesi (kutu_13, 6.552 işlem, 2020-23):** işlemlerin %47,5'i tam stop, %39,5'i 1R'den sonra girişte, %5'i son hedef, %8'i süre. Bütün kazanç hedefe ya da süreye giden %13'ten gelir. Stopların %64'ü ilk günde; %41'i hiç 0,25R kâr görmeden. Stoptan sonraki 3 günde fiyatın %58'i girişe, %34'ü 1R'ye döner, ama %58'i stopun en az 1R ötesine de gider. Stop oranı dilime, saate ve stop genişliğine göre az değişir (%39-50). Short toplam +19R, long +670R.

# 7. tur: al-çık ve birlikte çalışan parçalar (2026-12-30, ölçmeden önce yazıldı)

## A) Al-çık (kullanıcının fikri): kilitli R'yi döndürmek

Aynı girişler, aynı stop; aynı anda en çok **50 işlem x 1R** (ikinci ölçüm 20). Coinde bir işlem; yer yoksa giriş kaçar ve sayılır.

| Çıkış | Tanım |
|---|---|
| Temel | kutu_13: %25'i 1R'de, kalan stop girişte, 8R/16R |
| A05, A1, A2 | tamamı 0,5R / 1R / 2R'de, en çok 14 gün |
| A1k, A2k | A1, A2 + en çok 2 gün |
| yeniden giriş yok | A1 ve A2'de coin, temel işlemin biteceği ana kadar kapalı tutulur: yeniden girişin katkısı aradaki farktır |

Sayılar: isabet, R/işlem, R/ay, ortalama kilitli R, kilitli R başına günlük kazanç, kaçan giriş, düşüş. Geçme: temele göre haftalık fark t ≥ 2 ve 2020-21 ile 2022-23'te artı; hedef için ayrıca isabet ≥ %70. Geçerse 2024-26 bir kez.

## B) Birlikte çalışan parçalar (sistem)

Giriş her zaman formasyon (vadeli, bütün coinler, 2022-23). Parçalar sırayla ve teker teker çıkarılarak ölçülür:

- **P1 zaman dilimi onayı:** son 24 saatte aynı coinde aynı yönde en az 2 başka dilimde formasyon, ters yöndekilerden fazla.
- **P2 piyasa durumu:** son 24 saatte bütün coinlerdeki long formasyonların payı; işlem çoğunluğun yönünde.
- **P3 coin puanı:** ≥ 0,8 (5. tur).
- **P4 uyarlanan çıkış ve yön:** 12 kol (yön x dilim < 4s / ≥ 4s x üç çıkış). Bir kol yalnız son 60 günde kapanan kendi işlemleri ortalama en az +0,02R ise açıktır; giriş açık kollardan en iyisinin çıkışını kullanır. Yalnız kapanmış işlemlere bakar.

Geçme: t ≥ 3, iki yıl da artı, isabet ≥ %70; parça, çıkarılınca sonuç kötüleşiyorsa kalır. Bilinen zayıflık: P4 fikri long'un 2025'te kaybettirdiği görüldükten sonra yazıldı, 2024-26 sınavı bunun için yarı temizdir.

# 8. tur: coinin genel hacmi ve fitiller (2026-12-30, kullanıcının fikri; ölçmeden önce yazıldı)

Fikir: genel hacmi düşük coinde iğne çoktur, formasyon gibi görünen şey aslında fitildir; hacimli coin seçilirse stoplar azalır.

| Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|
| 1. Genel hacim | girişten önceki 30 tam günün USDT hacmi | günlük ortalama | 10 günden az veri: işlem ölçüme girmez, sayısı yazılır |
| 2. Fitil oranı | girişten önceki 30 günün 15m mumları | (tepe-dip-gövde)/(tepe-dip) ortalaması | aynı |
| 3. İğneyle stop | stop mumu (5m) ve içinde bulunduğu saat | mum/saat kapanışı stopun içinde mi | - |
| 4. Kapanış stopu (KS) | ilk stop yalnız 1h kapanışında stopun ötesindeyse, sonraki mumun açılışında çalışır; 2R ötede sert stop | R | veri biterse işlem yok sayılır |
| 5. Karşılaştırma | kutu_13'ün gerçekten açtığı işlemler, süzgeç önce uygulanıp yer sınırı sonra | R/ay, isabet, haftalık fark t | - |

Hacim dilimleri sabit: < 2, 2-10, 10-50, 50-200, ≥ 200 milyon $/gün. Süzgeçler: hacim ≥ 10M, ≥ 50M; o andaki hacim sırası ilk 30, ilk 60; fitil oranı o andaki coinlerin ortancasının altında. Geçme: temele göre fark t ≥ 2, 2020-21 ve 2022-23'te artı; sonra 2024-26 bir kez.

| Hata | Önlem | Test |
|---|---|---|
| Hacim ortalaması giriş gününü de içerir (geleceğe bakma) | bir gün kaydırılır | gelecekteki hacmi bozunca değer değişmez |
| Coin listesi Kasım 2026 hacmine göre seçilmiş: hacimsiz grupta yalnız sonradan büyüyenler var | sonuç yanında yazılır; vadeli bütün coinlerde ayrıca bakılır | - |
| Kapanış stopunda zarar 1R'yi aşar | gerçek kapanış sonrası açılış fiyatı ve 2R sert stop | elle kurulmuş iki mum örneği |

**8b. Formasyonun toplam hacmi (kullanıcının düzeltmesi; ölçmeden önce yazıldı):** kutunun başından girişe kadar dönen USDT. Üç hali: toplam tutar; saat başına tutar; coinin önceki 30 günlük saatlik ortalamasına oranı. Her yarının ortancası değil, **2020-21'in** çeyrek sınırları kullanılır ve 2022-23'e aynen uygulanır. Süzgeçler: üst yarı (üç hali için). Geçme aynı: fark t ≥ 2, iki dönemde de artı. Giriş anından sonraki mum toplama girmez (test: sonraki hacim bozulunca değer değişmez); 30 günlük ortalama yoksa işlem ölçüme girmez.

# 9. tur: son işlemi açmış gibi izlemek ve "başka olsaydı" senaryoları (2026-12-30, kullanıcının fikri; ölçmeden önce yazıldı)

| Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|
| 1. Taze veri | Binance resmî arşivi, vadeli 5m, 2026-12-29 sonuna kadar | mumlar | günü yayımlanmamış coin listeden çıkar, adı yazılır |
| 2. Bot kuralı | botun formasyonları ve bütün elemeleri | Aralık 2026 işlemleri (hiçbir ölçümde kullanılmamış ay) | - |
| 3. Giriş | sinyalden 1, 3 ve 5 dakika sonraki gerçek fiyat (1m mum) | kaçan fiyat, R olarak; 0,25R'den fazlaysa bot girmez | 1m verisi yoksa sayılmaz |
| 4. Otopsi | stop olan her işlem | giriş yanlış / stop dar / çıkış yanlış / belirsiz | süresi yetmeyen "belirsiz" |
| 5. Senaryolar | aynı giriş, tek şey değişir | R farkı | - |

Otopsi tanımı (stoptan sonraki 3 gün): **stop dar** = fiyat, stopun 1R ötesine gitmeden önce girişten +1R'ye ulaştı; **giriş yanlış** = önce stopun 1R ötesine gitti; **çıkış yanlış** = 1R'den sonra girişte kapandı ama yolda en az 2R görülmüştü.

Senaryolar: GİRİŞ 0,25R ve 0,5R geri çekilmeyi bekle (24 saat geçerli), 1 saat geç gir; STOP 0,5x, 1,5x, 2x, 3x, 60 dk kapanış; ÇIKIŞ 0,5R, 1R, 2R, 4R, TP1 yok (stop girişe çekilmez), TP1'de %50. Bir işlemin sonradan "doğru" senaryosu kural olamaz: yalnız 2020-21 ve 2022-23'ün ikisinde de temelden iyi (haftalık fark t ≥ 2) olan aday sayılır, sonra 2024-26 bir kez.

| Hata | Önlem | Test |
|---|---|---|
| Sonucu bilerek senaryo seçmek | senaryolar önceden sabit, karar yalnız eski yıllardan | - |
| Limit emrin dolduğu mumda kârı saymak | o mumda yalnız stop kontrol edilir, kâr sonraki mumdan başlar | elle kurulmuş mumlar |
| Dolmayan emir kazanç/kayıp sayılır | işlem yok (nan), yer boş kalır | elle kurulmuş mumlar |

**9b (senaryo tablosu görüldükten sonra, 2024-26'ya bakmadan yazıldı):** iki dönemde de artı kalan tek giriş değişikliği 0,25R geri çekilmeyi beklemek (t 2,0 / 0,8; tek başına eşiği geçmedi). Şimdi ölçülecek: (a) limitin gerçekten dolduğundan emin olmak için fiyatın limiti %0,05 aşması şartı, (b) 0,25R geri + TP1 yok. Sınava yalnız 2020-23 toplamında haftalık fark t ≥ 3 ve iki dönem de artı ise girer (birden çok denendiği için eşik 3).

## Defter

**7A al-çık, en çok 50 işlem x 1R (2020-21 / 2022-23, ayda):** temel +27,5R / +7,5R; 0,5R'de çıkış -11,5 / -42,0 (%67); 1R -2,3 / -21,8 (%51); 2R +9,0 / -3,8 (%36); 2 gün sınırlı 1R -4,7 / -31,0, 2R +3,9 / -15,6; yeniden girişsiz 1R +1,6 / -16,6, 2R +6,8 / -3,7. Erken çıkış yeri boşaltıyor (kaçan giriş ayda 53'ten 0-30'a) ama masrafı karşılamıyor. **Geçen yok, sınav açılmadı.**

**7B parçalar (vadeli 243 coin, 2022-23, ayda):** yalnız formasyon %72,1 +4,6R (t 0,5); P1 +6,4R; P2 +22,3R (t 1,7, düşüş 210R); P3 +11,2R (t 2,9); P1+P2+P3 %74,0 +8,3R (t 2,3, düşüş 62R). P4 (uyarlanan kol) girdiği her birleşimde sonucu bozdu (tek başına -16,7R). **t ≥ 3 veren yok, sınav açılmadı.** P2 ve P3 birer küçük katkı; ikisi birlikte 40R'ye uzak.

**8. tur (kutu_13'ün açtığı 6.582 işlem):** stopların %51-66'sı saatlik kapanışta stopun içinde kalıyor, yani çoğu iğne; ama oran hacimle azalmıyor (günlük < 2M$ %58-59, ≥ 200M$ %60-66). Stop oranı da hacimle az değişiyor (%43-49). R/işlem: < 2M$ +0,15 / +0,03; ≥ 200M$ +0,40 / +0,11. Süzgeçler işlem sayısını düşürdüğü için aylık kazanç azaldı: ≥ 10M$ fark -3,4 / -2,5R; ≥ 50M$ -7,5 / -7,6R; ilk 30 +2,1 / -3,4R. Fitili az coinler daha kötü (-9,6 / -6,9R). 60 dk kapanış stopu +5,8 / +0,5R (t 1,6 / 0,1). Formasyonun toplam hacmi: üst yarı işlem başına daha iyi (2020-21 +0,225'e karşı +0,149R), ama 2022-23'te fark yok (+0,076'ya karşı +0,074R); aylık fark +0,5 / -3,2R. **Geçen yok, sınav açılmadı.** Küçük dilimde (< 4s) kutu hacmi arttıkça 0,5R / 1R / 2R'de çıkış düzelmedi.

**9. tur otopsi, 2020-23 (3.116 stop):** %53 giriş yanlış (fiyat stopun 1R ötesine de gitti), %22 stop dar, %25 belirsiz. 1R sonrası girişte kapananların %38'i yolda 2R görmüştü. Senaryolar (fark, 2020-21 / 2022-23): stop 0,5x -25 / -30R; 1,5x +1,6 / +2,5; 2x -5,0 / -1,8; 3x -6,6 / -5,1; 1 saat geç giriş +4,1 / -3,9; TP1 yok +17,6 / +1,6 ama isabet %23; TP1 %50 -6,1 / -5,3; 4R'de çıkış +2,0 / -1,4. **9b:** 0,25R geri çekilme, limitin %0,05 aşılması istenince +9,2 / -3,6R (t 0,8): kazancı dolduğu şüpheli emirlerden geliyordu. 0,25R geri + TP1 yok +14,3R/ay ama t 2,7 < 3 ve isabet %19. **Geçen yok, sınav açılmadı.**

**9. tur, Aralık 2026 (1-29 Aralık; o gün dosyası yayımlanmış 138 coin):** 140 işlem, girişten 1 / 3 / 5 dk sonraki fiyat ortalama 0,00 / -0,01 / -0,01R kaymış, 0,25R dışına çıkan %1-2: giriş yeri alınabiliyor. Emir defteri ve gerçek dolum bu ölçümde yok.

# 10. tur: giriş tarafı (2026-12-30, ölçmeden önce yazıldı)

Neden: stopların %53'ü yanlış giriş, %41'i hiç 0,25R kâr görmüyor. Giriş her zaman aynı formasyon; yalnız ne zaman ve hangisine girildiği değişir.

| Kural | Tanım |
|---|---|
| G1 / G2 teyit | sinyalden sonra 24 saat içinde fiyat işlem yönünde 0,25R / 0,5R gidince gir (stop emri; mum onu aşarak açılırsa açılıştan). Stop aynı yerde, 1R yeni girişten ölçülür. Önce stop görülürse işlem yok |
| G3 / G4 / G5 vazgeçme | 4 / 12 / 24 saatte 0,25R kâr görülmediyse sonraki mumun açılışında çık |
| G6 piyasa | son 24 saatte bütün coinlerde kapanan formasyonların en az yarısı aynı yönde (30'dan az formasyon varsa işlem yok) |
| G7 onay | son 24 saatte coinde aynı yönde en az 3 ayrı dilimde formasyon ve tersinden fazla |
| G8 | G6 + G7 |
| G9 | 2020-23'te tek başına artı kalanların birleşimi (tek deneme) |

Her biri iki çıkışla: kutu_13 ve 0,5R. Geçme: 2020-23 toplamında haftalık fark t ≥ 3 (çok deneme var), iki dönemde de artı. Geçen olursa donar ve 2024-26 bir kez açılır; hedef adayı olması için ayrıca isabet ≥ %70.

| Hata | Önlem | Test |
|---|---|---|
| Teyit emrinin dolduğu mumda kâr sayılır | o mumda yalnız stop bakılır, kâr sonraki mumdan | elle kurulmuş mumlar |
| Vazgeçme geleceğe bakar | karar yalnız kapanmış mumlardan, çıkış sonraki açılıştan | elle kurulmuş mumlar |
| Formasyon payı sinyalden sonrasını içerir | yalnız son tam saate kadar kapananlar | gelecekteki formasyonlar silinince değer değişmez |

**Canlı izleme (`arastirma/canli_izle.py`):** bot kodu aynen çalışır; cüzdan, emir ve Telegram yok. Fiyat Binance'in herkese açık spot verisi (vadeli adres bu sunucudan kapalı). Her girişte emir defterinden 10 USDT riskli işlemin dolum fiyatı, makas ve kayma R olarak yazılır. Veri gelmezse işlem açılmaz; defter yetmezse dolum boş kalır.

**10. tur sonucu, 2020-23: geçen yok, 2024-26 açılmadı.** Aylık fark 2020-21 / 2022-23, toplam t:

| Kural | kutu_13 çıkışı | 0,5R çıkışı (isabet) |
|---|---|---|
| G1 teyit 0,25R | -2,6 / +0,6, t -0,3 | -1,4 / +3,2, t 0,4 (%66) |
| G2 teyit 0,5R | -2,0 / -6,6, t -1,1 | +1,4 / +5,3, t 1,3 (%65-66) |
| G3 vazgeç 4s | -0,9 / -9,9, t -1,7 | -12,2 / -27,0, t -7,7 (%50-53) |
| G4 vazgeç 12s | +4,7 / -4,5, t 0,0 | -5,3 / -11,7, t -4,8 (%59-61) |
| G5 vazgeç 24s | +1,5 / -0,8, t 0,2 | -5,1 / -8,0, t -4,9 (%63-64) |
| G6 piyasa | -2,9 / -1,1, t -0,7 | +2,5 / +5,3, t 2,3 (%67-68) |
| G7 onay | -4,3 / -2,9, t -1,2 | +0,9 / +6,2, t 2,0 (%67) |
| G8 ikisi | -4,8 / -0,7, t -0,8 | +2,2 / +9,3, t 2,7 (%67) |

0,5R çıkışında G6-G8 farkı artı ama toplam hâlâ eksi (-6,2 / -11,4R): yalnız daha az işlemle daha az kaybediyor. G9 ölçülmedi, çünkü iki çıkışta birden artı kalan parça yok.

**Neden 0,5R'de %67'de takılıyor:** yönü hiç bilmeyen bir giriş de 1R stop ve 0,5R hedefle %66,7 tutar (1 / 1,5). Ölçülen %66,9-67,4: formasyon girişi yakın hedefte rastgele girişten ancak 0-1 puan iyi, masraf (işlem başına yaklaşık 0,04R) bunu eksiye çeviriyor. %70'e çıkmak için seçimde en az 3 puanlık gerçek üstünlük gerekir; bunu giriş zamanı değil, hangi coin ve hangi piyasa sorusu verebilir.

# 11. tur: hangi formasyona girilsin, bütün bilgi birlikte (2026-12-30, ölçmeden önce yazıldı)

1. **Girdi:** 5. turun formasyon girişleri (vadeli, 243 coin, 2022-23; giriş 5 dakika sonra, stop 3 oynaklık, hedef 0,35R, 10 gün). Her girişe o andan önceki son 4 saatlik satırın bütün ölçüleri eklenir: fiyat, hacim, alıcı payı, funding, açık pozisyon, long/short oranı, prim; ayrıca coin puanı, piyasa formasyon payı, dilim onayı, dilim, kutu hacmi, stop genişliği, saat, gün. Satır 4 saatten eskiyse giriş atlanır.
2. **Model:** LightGBM, tek ayar (300 ağaç, 15 yaprak, yaprakta en az 1000 giriş, öğrenme 0,03; üç tohumun ortalaması), hedef işlemin R'si. Yarım yıllık ileri yürüyüş: deneme döneminden önce **kapanmış** işlemlerle eğitilir. Deneme: 2022-2, 2023-1, 2023-2.
3. **Seçim:** girişin tahmini, önceki 30 gündeki tahminlerin ilk %20'sindeyse (ikinci bakış %10) girilir. 30 günde 500 tahmin yoksa girilmez.
4. **Karşılaştırma:** aynı dönemde coin puanı ≥ 0,8.
5. **Geçme:** üç yarıyıl da artı, t ≥ 3, isabet ≥ %70 ve aylık kazanç karşılaştırmadan yüksek (haftalık fark t ≥ 2). Geçerse 2024-26 (açık pozisyon verisi hiç açılmadı) bir kez ölçülür.

| Hata | Önlem | Test |
|---|---|---|
| Kapanmamış işlemin sonucu eğitime girer | yalnız kapanışı deneme başından önce olanlar | maske denetimi |
| Seçim eşiği geleceği bilir | eşik yalnız önceki tahminlerden | sonraki tahminler bozulunca seçim değişmez |
| Alıcı payı ölçeği bozuk (4. turdaki hata) | 0-1 aralığı denetlenir, değilse durur | assert |

**11. tur sonucu, 2022-07 - 2023-12: geçmedi, 2024-26 açılmadı.** (İlk koşuda eski bir ara dosyadan bozuk alıcı payı geldi; denetim sıkılaştırıldı, düzeltilmiş veriyle yeniden ölçüldü. Aşağıdakiler düzeltilmiş sayılar.)

| Seçim | İşlem/ay | İsabet | R/ay | t | Düşüş | 2022-2 / 2023-1 / 2023-2 |
|---|---|---|---|---|---|---|
| hepsi | 1273 | %71,3 | -5,0 | -0,5 | 174R | -25,9 / +17,3 / -9,9 |
| coin puanı ≥ 0,8 | 550 | %72,6 | +9,7 | 1,9 | 68R | +2,5 / +9,1 / +16,2 |
| model ilk %20 | 579 | %72,1 | +4,8 | 0,3 | 349R | +22,8 / -9,2 / +3,8 |
| model ilk %10 | 353 | %71,8 | +1,3 | 0,1 | 260R | +15,7 / -12,6 / +3,1 |
| model %20 ve puan ≥ 0,8 | 175 | %72,5 | +4,1 | 1,0 | 78R | +7,3 / +1,4 / +4,0 |

Modelin en çok kullandığı ölçü piyasadaki formasyon payı: girişleri coinler arasında değil, dönemler arasında ayırıyor ve aynı anda tek yöne yığılıyor (düşüş 349R). Açık pozisyon ve long/short oranı coin puanının üstüne bir şey eklemedi. 0,35R hedefte rastgele giriş zaten %74 tutar (1 / 1,35); %70'in üstündeki isabet bu yüzden tek başına başarı göstergesi değildir.

# 12. tur: masrafı düşüren limit emir ve long/short dengesi (2026-12-30, ölçmeden önce yazıldı)

Girişler: 5. turun formasyon + coin puanı ≥ 0,8 girişleri (vadeli, 2022-23, stop 3 oynaklık, hedef 0,35R, 10 gün).

- **Limit:** sinyal kapanış fiyatına limit, 1 saat geçerli; dolmuş sayılması için fiyat limiti %0,05 aşmalı; dolduğu mumda kâr sayılmaz. Masraf: giriş ve hedef çıkışı maker %0,02; stop ve süre çıkışı taker %0,05 + %0,025 kayma. Piyasa emri eskisi gibi gidiş-dönüş %0,15.
- **Denge:** açık long ile açık short sayısının farkı 20 / 10 / 5'i aşacaksa o yöne girilmez.
- **Geçme:** t ≥ 3, iki yıl da artı, isabet ≥ %70, temele göre haftalık fark t ≥ 2. Geçerse 2024-26 bir kez; 5. turun kuralı o sınavda kaldığı için sınav yarı temizdir, geçse de önce kâğıtta denenir.

| Hata | Önlem | Test |
|---|---|---|
| Limit yalnız ters gidince dolar (iyi işlemler kaçar) | kaçan işlem işlem sayılmaz, dolma oranı yazılır | - |
| Maker ücreti her çıkışa uygulanır | yalnız hedefte | elle hesap |
| Denge kararı ileriye bakar | yalnız o anda açık işlemler | elle kurulmuş dört işlem |

**12. tur sonucu, 2022-23 (aylık):**

| Emir / denge | İşlem | İsabet | R/ay | t | Düşüş | Temele fark t |
|---|---|---|---|---|---|---|
| piyasa, sınırsız (temel) | 517 | %73,1 | +11,2 | 2,9 | 68R | |
| piyasa, fark ≤ 20 / 10 / 5 | 515 / 496 / 463 | %73 | +10,9 / +8,8 / +6,4 | 2,9 / 2,4 / 2,0 | 68 / 81 / 70R | -0,8 / -2,1 / -2,9 |
| **limit, sınırsız** | 486 | %72,9 | **+12,9** | **3,3** | 60R | **2,02** |
| limit, fark ≤ 20 / 10 / 5 | 484 / 467 / 435 | %73 | +12,8 / +11,8 / +8,6 | 3,4 / 3,3 / 2,7 | 58 / 64 / 67R | 1,8 / 0,5 / -1,4 |

Denge zarar veriyor. Limit, sınırsız hali eşikleri sınırda geçti. **Donduruldu (LP1), 2024-26 henüz açılmadı.** Sınavda geçme: isabet ≥ %70, üç yıl da artı, t ≥ 2. Sonuç ne olursa olsun yazılır, kural değiştirilip yeniden denenmez.

**LP1 sınavı (2024 - Kasım 2026, 664 coin, bir kez açıldı): KALDI.** İsabet %70,8, ayda +2,1R, t 0,4, düşüş 245R; yıllar +13,5 / -17,1 / +10,0R. Piyasa emriyle aynı girişler %71,1 ve ayda +0,1R. Limit emrin katkısı iki dönemde de küçük ama tutarlı (ayda yaklaşık +2R, fark t 2,0 ve 2,1): modeli kurtarmaz, uygulama ayrıntısı olarak değerlidir. 2025 kaybı yine duruyor.

# 13. tur: spot ve vadeli farkı (2026-12-30, kullanıcının isteği; ölçmeden önce yazıldı)

Neden: kutu_13 spot mumlarla ölçüldü, bot vadelide işlem açar, canlı izleme spot okuyor.

| Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|
| 1. Ortak küme | iki piyasada da verisi olan coinler, 2022-01 - 2026-11, coin başına iki verinin de olduğu günler | aynı coin, aynı zaman | biri eksikse o coin/gün iki taraftan da çıkar |
| 2. Formasyon | botun kuralı iki veride ayrı ayrı, elemeler dahil | iki işlem listesi | - |
| 3. Eşleştirme | aynı coin ve yön, 1 saat içinde giriş | ortak / yalnız spot / yalnız vadeli | - |
| 4. Sonuç | dört hal: spot sinyal + spot fiyat, vadeli + vadeli, **spot sinyal + vadeli fiyat**, iki piyasada birden çıkan sinyal + vadeli fiyat | isabet, R/ay, t | vadeli mumu yoksa işlem yok |
| 5. İğne | 5m mumlarda spot ile vadelinin en uç fiyat farkı; yalnız bir piyasada vuran stop payı | % | - |

Karar: canlıda işlem vadeli olduğu için yalnız vadeli fiyatla ölçülen haller aday olur. Geçme: vadeli + vadeliye göre haftalık fark t ≥ 2 ve 2022-23 ile 2024-26'nın ikisinde de artı (2024-26 bu coinlerde önceden görüldüğü için temiz sınav değildir, sonuç kâğıtta doğrulanır).

| Hata | Önlem | Test |
|---|---|---|
| 1000 katlı vadeli adlar (1000PEPE) ve farklı fiyat ölçeği | stop yüzde olarak taşınır, ölçek adından alınır | ortanca fiyat oranı 0,98-1,02 değilse coin çıkar |
| Vadelide sinyal anında mum yok | işlem yok | - |
| Eşleştirme bir sinyali iki kez sayar | birebir, en yakın an | elle kurulmuş örnek |

**13. tur sonucu (186 ortak coin, 2022 - Kasım 2026):**

- Vadelide alt/üst iğne belirgin: 5m mumda alt fitil ortalaması fiyatın %0,119'u, spotta %0,099'u (yaklaşık %20 uzun). Ama aynı sinyalde ilk stop vadelide %47,7, spotta %48,0 vuruyor; yalnız vadelide vuran %0,8, yalnız spotta vuran %1,1. İğne farkı stopları açıklamıyor.
- Sinyaller büyük ölçüde farklı: elemeden geçen girişlerde vadelinin yalnız %37'si spotta da var (spotun %28'i). Bot yer sınırıyla seçince ortak işlem 8.645'te 1.052.

| Hal | 2022-23 | 2024-26 | Vadeliye fark t |
|---|---|---|---|
| vadeli sinyal + vadeli fiyat (bot) | %54,4, +11,6R/ay | %53,7, +10,4R/ay | |
| spot sinyal + spot fiyat | %51,2, +7,3R | %53,2, +16,8R | 0,6 |
| spot sinyal + vadeli fiyat | %51,6, +9,0R | %53,8, +19,0R | 1,1 |
| ikisinde birden çıkan + vadeli fiyat | %54,0, +8,8R | %55,5, +11,1R | -0,2 |
| yalnız vadelide çıkan + vadeli fiyat | %53,6, +10,1R | %53,5, +11,6R | 0,0 |

**Geçen yok:** hiçbiri iki dönemde de vadeliden iyi ve t ≥ 2 değil. Spot sinyalin 2024-26 üstünlüğü 2022-23'te ters. Canlı izleme spot okuduğu için oradaki işlemler vadeli botun açacaklarıyla aynı sayılmaz. Yan bulgu: vadelide 2022'den beri kazancın hemen hepsi short'tan (+10,9 / +11,7R/ay), long sıfır civarı (+0,8 / -1,3R/ay).

# 14. tur: her formasyon ayrı ayrı (2026-12-30, kullanıcının isteği "formasyon"; ölçmeden önce yazıldı)

1. **Girdi:** botun trend şartını geçen bütün girişleri; 2020-21 spot (200 coin), 2022-23 ve 2024-26 vadeli (186 coin). Coin puanı, piyasa süzgeci yok.
2. **Hücre:** formasyon (dürbün, at nalı, doji, engulf, doji+engulf) x yol (ilk, geri dönüşlü, kırılan kutu) x kutu dilimi (< 1s, 1-4s, 4-24s, ≥ 1g) x yön = en çok 120 hücre. Hücrede aynı coin ve an bir kez, coinde bir işlem.
3. **Kontrol:** aynı coin, aynı yön, aynı stop yüzdesi, girişten 1-7 gün sonra rastgele bir an (tohum sabit). Formasyonun gerçek katkısı = işlem - kontrol.
4. **Çıkış:** kutu_13 ve 0,5R.
5. **Seçim:** 2020-21 ve 2022-23'ün ikisinde de R/işlem > 0 ve ikisinin birleşik haftalık t ≥ 2,5; en az 100'er işlem. Seçilen hücreler tek portföyde (botun yer sınırıyla) 2024-26'da **bir kez** ölçülür. Geçme: ayda artı, t ≥ 2, isabet hedefi için ≥ %70. 120 hücrede şansla 1-2 hücrenin geçmesi beklenir; seçilen sayısı bununla birlikte yazılır.

| Hata | Önlem | Test |
|---|---|---|
| 120 hücreden şansla iyi görünen seçilir | iki dönem şartı, beklenen şans sayısı yazılır, son dönem tek sefer | - |
| Kontrol anı veri dışına düşer | işlem yok sayılır | - |
| Aynı hareket birçok hücrede sayılır | portföyde coinde tek işlem | g.sec |

**14. tur sonucu:**

- 46 hücrede iki dönemde de en az 100 işlem var. kutu_13 çıkışında eşiği geçen formasyon yok. 0,5R çıkışında yalnız **at nalı, ilk dönüş, 4-24s, short** geçti (şansla da 1-2 hücre beklenirdi).
- Tek seferlik sınav (2024-26): isabet %71,7, işlem başı +0,047R, ayda **+1,8R**, t 1,7, düşüş 37R. İsabet tuttu, t ≥ 2 şartı tutmadı: **KALDI**. 40R'ye katkısı küçük.
- Formasyonun kendi payı küçük: aynı coinde, aynı yönde rastgele bir anda açılan işlem neredeyse aynı kazandırıyor (2020-21 long: formasyon +0,190R, rastgele +0,230R; 2022-23 short: +0,168R, rastgele +0,093R). 0,5R hedefte isabet %66-71, rastgele %65-69. Kazancın çoğu yönden (trendden) geliyor.
- Büyük dilimler (≥ 4s) 0,5R'de short: 2020-21 %68,1 ve ayda -0,4R, 2022-23 %72,0 ve +4,7R (t 1,35); eşik altı.

# 15. tur: eski formasyon modeli (doji + eşit tepe/dip + 0,618) vadelide (2026-12-30, ölçmeden önce yazıldı)

Kural `eski/FORMUL.md`'deki gibi, hiçbir sayı değiştirilmez. O modelin 106 işlemi 2025-26'da ayarlandı; bakılmamış asıl dönem 2020-24.

| Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|
| 1. Mumlar | 5m; 2020-21 spot (200 coin), 2022 - Kasım 2026 vadeli (186 coin) | 15m-1w mumlar, yalnız dolu dilimler | 60 günden kısa veri: coin atlanır |
| 2. Kutu | dürbün, 30m-1w | bölge, yön, oluşum anı | - |
| 3. Dokunuş | onay dilimi (30m-4s: 15m, 6s-1g: 1s, 1w: 4s) | 10 gün içinde ilk giriş | yoksa kurulum yok |
| 4. Yol | dokunuştan önce kapanmış günlük mum: boşaltılmış bölge; yoksa 4s yapı | yön uyuyor mu | belirsizse işlem yok |
| 5. Taze doji ve eşitler | 5m-1g, son 32 gün | en az bir 5m doji, en az 2 eşit | yoksa işlem yok |
| 6. Kırılım | uçtan önceki son 2+2 pivot, bölgenin içinde, kapanışla, 96 saat | tetik anı | uzak kenar kapanışla kırılırsa iptal |
| 7. Hacim | tetik mumu ≥ 1,5 x son 24s; 24s alıcı/satıcı dengesi yönde | geçti / kaldı | hacim yoksa işlem yok |
| 8. Limit | 0,618, 6 saat, fiyat %0,05 aşarsa doldu | giriş | dolmadan 1R kaçarsa iptal |
| 9. Stop, çıkış | uç ± %0,1, en az %1, en çok %12; (a) iz süren stop 10 gün, (b) 0,5R hedef 14 gün | R, maliyet %0,15 | aynı mumda ikisi: stop sayılır |

Ölçülen katmanlar: kutu + kırılım → + yol → + hacim ve denge → + doji → tam model. Kontrol: aynı coin, yön ve stop, 1-7 gün sonra rastgele an. Coinde aynı anda bir işlem. **Geçme (tam model):** 2020-21 ve 2022-24'ün ikisinde de R/işlem > 0, birleşik haftalık t ≥ 2; hedef için ayrıca isabet ≥ %70 ve ayda 40R. 2025-26 yalnız bilgi.

| Hata | Önlem | Test |
|---|---|---|
| Kapanmamış üst dilim mumu kullanılır | her olay kendi kapanış anıyla bilinir, yol önceki kapanıştan | yarın değişince bugünkü karar aynı |
| Tazelik hesabı canlı koddan ayrılır | aynı kural hızlı yazılır | `pattern.taze_dojiler` / `taze_esitler` ile birebir |
| Stop ile hedef aynı 5m mumda | stop önce | elle kurulmuş mum |
| İz süren stop aynı mumun tepesiyle yükselip aynı mumda vurur | stop yalnız önceki mumların tepesinden | elle kurulmuş mum |
| Birden çok kutu aynı işlemi üretir | coin + yön + tetik anı tek | - |

**15. tur sonucu: KALDI.** Her katman ve iki çıkış; R/işlem, parantezde rastgele an:

| Model | Çıkış | 2020-21 | 2022-24 | 2025-26 (ayar dönemi) | t (2020-24) |
|---|---|---|---|---|---|
| kutu + kırılım | iz süren | -0,166 (-0,137) | -0,207 (-0,123) | -0,198 (-0,116) | -9,5 |
| + yol + hacim/denge | iz süren | -0,199 (-0,058) | -0,062 (-0,108) | -0,079 (-0,160) | -1,3 |
| + doji | iz süren | -0,258 (-0,184) | -0,006 (-0,096) | +0,009 (-0,076) | -0,5 |
| **tam model** | iz süren | **-0,539** (n 34) | **+0,140** (n 120) | **-0,033** (n 144) | **-0,1** |
| **tam model** | 0,5R | %67,6, -0,113 | %60,0, -0,243 | %64,4, -0,172 | -3,4 |

- Tam model ayda yalnız 2-6 işlem buluyor ve rastgele andan ayrılmıyor (fark t 0,0).
- Eski belgedeki işlem başı +0,83R (106 işlem) tekrar çıkmadı. Eski testin yumuşak şartlarıyla da (%0,1 maliyet, fiyata değince doldu) vadelide 2025-26: -0,006R. Fark, coin listesi ve o dönemde şartların seçilmiş olmasıyla açıklanabilir; kesin nedeni ayrıştırılmadı.
- Maliyet ağır: işlemlerin %82'sinde stop %1 tabanda, yani maliyet işlem başına 0,15R.

# 16. tur: long neden kazandırmıyor (2026-12-30, ölçmeden önce yazıldı)

1. **Girdi:** 14. turun girişleri (`f14.pkl`), aynı coin/yön/stop ile rastgele an kontrolü.
2. **Teşhis (2020-23):** yıl yıl long ve short, formasyon ve rastgele an; coinlerin ortanca yıllık getirisi. Soru: long kaybı formasyondan mı, coinlerin genel düşüşünden mi?
3. **Üç piyasa hali**, hepsi önceki günün kapanışından: (P1) BTC günlük kapanış > EMA200; (P2) coinlerin yarısından çoğu kendi 200 günlük EMA'sının üstünde; (P3) ikisi birden. Long yalnız bu halde, short yalnız tersinde.
4. **Çıkış:** kutu_13 ve 0,5R. 3 x 2 = 6 deneme. Botun yer sınırıyla portföy.
5. **Geçme (2020-23):** iki dönemde de artı, t ≥ 2,5 ve süzgeçsiz portföye haftalık fark t ≥ 2. Geçen en iyi tek kural 2024-26'da bir kez açılır; geçen yoksa açılmaz.

| Hata | Önlem | Test |
|---|---|---|
| Günün kapanışı gün içinde bilinmiş sayılır | hal bir gün kaydırılır | bugünkü mum değişince bugünkü hal aynı |
| Geçmişi 200 günden kısa coin genişliği bozar | en az 200 günlük coin sayılır; 20 coinden azsa hal belirsiz, işlem yok | az coinli örnek |

**16. tur sonucu: geçen kural yok, 2024-26 açılmadı.**

| Yıl | Ortanca coin getirisi | Long: formasyon / rastgele an | Short: formasyon / rastgele an |
|---|---|---|---|
| 2020 | +%129 | +0,163R / +0,205R | -0,106R / -0,134R |
| 2021 | +%288 | +0,210R / +0,247R | -0,028R / -0,047R |
| 2022 | -%83 | -0,253R / -0,269R | +0,279R / +0,136R |
| 2023 | +%60 | +0,085R / -0,002R | +0,047R / +0,046R |

- **Teşhis:** long kaybı formasyondan değil, coinlerin genel yönünden. Rastgele an da aynı yıllarda aynı işareti veriyor. Formasyonun belirgin katkısı 2022 short (+0,14R) ve 2023 long'da (+0,09R).
- **Piyasa halleri (kutu_13, R/ay, 2020-21 | 2022-23; süzgeçsiz +18,7 | +9,7):** P1 +20,3 | +7,1; P2 +14,1 | +9,5; P3 +15,6 | +6,3. Süzgeçsize fark t -0,1 / -0,7 / -0,9. Kötü yılın long kaybı azalıyor, dönüşlerdeki kazanç da kaçıyor.
- 0,5R çıkışında altı dönem ve halin hepsi ekside (isabet %66,5-69).

# 17. tur: erken küçük pay + uzun hedef (2026-12-30, ölçmeden önce yazıldı)

Neden: 0,5R hedefte %70 isabet işlem başına en çok +0,05R bırakır. İsabeti yükseltip büyük kazancı da korumanın yolu, erken küçük bir pay alıp kalanı girişte stopla uzun hedefe taşımaktır. kutu_13 bunu 1R'de %25 ile yapıyor.

1. **Girdi:** 14. turun girişleri ve kutu_13'ün hedefi/süresi (8R ya da 16R). Seçim ve yer sınırı aynı.
2. **Çıkış:** ilk pay `a` R'de `p` oranında, sonra stop girişe, kalan uzun hedefe. a ∈ {0,35; 0,5}, p ∈ {%25; %50} = 4 deneme. Karşılaştırma: kutu_13.
3. **Kârlı işlem** = maliyetten sonra R > 0. Bu tanımda küçük kâr da "kazanan"dır; ortalama kazanç ayrıca yazılır.
4. **Geçme (2020-23):** iki dönemde de isabet ≥ %70, R/ay kutu_13'ün en az %80'i, birleşik t ≥ 2,5. Geçen en iyi tek hal 2024-26'da bir kez açılır; sınav: isabet ≥ %70, ayda artı, t ≥ 2.

| Hata | Önlem | Test |
|---|---|---|
| Aynı mumda ilk pay ve stop | stop önce | elle kurulmuş mum |
| İlk payı alınan mumda girişe dönüş görülmez | stop girişe sonraki mumdan geçer; kutu_13'ün hesabıyla aynı | a=1, p=0,25 kutu_13 ile birebir |
| Maliyet ilk payı yutar | R maliyetten sonra sayılır | dar stoplu örnek |

**17. tur sonucu: geçen hal yok, 2024-26 açılmadı.**

| İlk pay | 2020-21 | 2022-23 | t | Kazanan ort. / ortanca |
|---|---|---|---|---|
| kutu_13 (1R'de %25) | %52,4, +17,2R/ay | %53,0, +8,9R/ay | 2,6 | 1,15R / 0,22R |
| 0,35R'de %25 | %70,4, +12,9R | %65,0, +5,0R | 2,0 | 0,45R / 0,06R |
| 0,35R'de %50 | %75,2, +7,2R | %74,2, +2,0R | 1,4 | 0,37R / 0,14R |
| 0,5R'de %25 | %65,6, +13,8R | %65,1, +7,9R | 2,3 | 0,62R / 0,09R |
| 0,5R'de %50 | %67,3, +7,3R | %69,4, +5,1R | 1,8 | 0,54R / 0,22R |

Erken pay isabeti yükseltiyor ama kazancı azaltıyor: çıkış, aynı girişin kazancını yalnız yeniden dağıtıyor. "Kazanan" sayılan işlemlerin ortancası 0,06-0,22R, yani %70 burada çoğunlukla başa baş işlemlerden geliyor. 40R'ye çıkış değişikliğiyle ulaşılmaz; daha iyi giriş gerekir.

# 18. tur: girişin geçmişi ve büyük-küçük dilim zinciri (2026-12-30, ölçmeden önce yazıldı)

Daha önce denenenler (teyit, vazgeçme, piyasa payı, üç dilim onayı, bütün ölçülerle model) tekrar edilmez. Denenmemiş dört giriş, hepsi formasyon:

| Kural | Tanım |
|---|---|
| E1 devam | coinde aynı yöndeki son **kapanmış** formasyon işlemi (7 gün içinde) kârlıydı |
| E2 ikinci deneme | aynı yöndeki son kapanmış formasyon işlemi (7 gün içinde) zarardı; yeni formasyon oluştu |
| E3 zincir | aynı yönde ≥ 4 saatlik bir formasyon son 48 saatte giriş verdi ve o işlem hâlâ açık; şimdi < 1 saatlik formasyon giriş veriyor (dar stop, aynı uzun hedef) |
| E4 geniş zincir | E3 gibi, ama küçük formasyon < 4 saat ve büyük olan ≥ 12 saat, son 7 gün |

1. **Girdi:** `f14.pkl` 2020-23, botun yer sınırı, çıkış kutu_13 ve 0,5R (4 x 2 = 8 deneme).
2. **Geçme:** iki dönemde de artı, t ≥ 2,5, süzgeçsiz portföye işlem başı R farkı da artı. Hedef adayı olması için ayrıca isabet ≥ %70. Geçen en iyi tek kural 2024-26'da bir kez açılır (t ≥ 2, artı). Geçen yoksa açılmaz.

| Hata | Önlem | Test |
|---|---|---|
| Kapanmamış işlemin sonucu bilinmiş sayılır | yalnız bitişi ≤ giriş anı olanlar | bitişi sonra olan örnek |
| Aynı anda oluşan formasyon kendi geçmişi sayılır | yalnız girişi kesin önce olanlar | aynı anlı örnek |
| Verisi yarım işlem (R boş) | geçmişe girmez | boş örnek |

**2020-23 sonucu (kutu_13 çıkışı; süzgeçsiz +0,139R ve ayda +17,2R | +0,089R ve +8,9R, t 2,6):** E1 +7,5 | +6,2 (t 2,0); **E2 %51,6, +0,150R, +13,5R | %55,9, +0,185R, +12,6R (t 3,1)**; E3 -1,0 | -0,2; E4 +8,2 | +5,1 (t 2,2). 0,5R çıkışında dördü de ekside. **E2 + kutu_13 donduruldu**; 8 denemeden biri olduğu ve isabeti %70'in altında kaldığı biliniyor. Sınav bir kez: 2024-26'da artı ve t ≥ 2.

**18. tur sınavı (2024 - Kasım 2026, bir kez): KALDI.** E2: isabet %51,4, +0,048R, ayda +6,1R, t 1,0, düşüş 194R; aynı dönemde süzgeçsiz +8,3R (t 1,2). Yıl yıl E2 short 2022-26'nın beş yılında da artı (+198 / +71 / +64 / +221 / +85R), long 2025-26'da -162R. Bu, sonradan bakılan bilgidir, kural yapılmaz; canlı kâğıt kaydı yön ayrı tutularak izlenir.

**Durum:** formasyon girişleri için 2024-26 artık defalarca açıldı ve temiz sınav sayılmaz. Bu veride yeni deneme, şansla geçen kural bulma ihtimalini artırır; bundan sonra bulunacak her kuralın gerçek sınavı canlı kâğıt işlemlerdir.

# 19. tur: üst üste taze büyük kutular + karşı kutu hedefi (2026-12-30, elle paylaşılan bir kurgudan; ölçmeden önce yazıldı)

1. **Kutular:** 2s, 4s, 6s, 8s, 12s, 1g; dürbün, at nalı, engulf, doji+engulf, doji (yönü ilk 15m kapanış kırılımı). Kutu kapandığı anda bilinir. **Taze:** oluşumdan sonra fiyat hiç değmemiş, en çok 60 gün.
2. **Giriş:** fiyat bir long kutusunun üst kenarına ilk kez değdiğinde, o anda taze olan ve bu kutuyla kesişen long kutuları en az N ayrı dilimdeyse üst kenardan limit (N = 3 ya da 4). ChoCh ve trend şartı yok. Fiyat limiti %0,05 aşarsa doldu. Short tersi.
3. **Stop:** kümenin en uzak kenarının %0,1 ötesi; %0,5-%12 dışındaysa işlem yok.
4. **Hedef:** (a) karşı yöndeki en yakın taze kutunun yakın kenarı; 1,5R'den yakınsa işlem yok, 8R'den uzak ya da yoksa 8R. (b) 0,5R. En çok 14 gün, maliyet %0,15 + fonlama.
5. **Deneme:** 2 x 2 = 4, 2020-23. Coinde bir, toplamda en çok 20 açık. Kontrol: aynı coin, yön, stop ve hedef oranıyla 1-7 gün sonra rastgele an.
6. **Geçme:** iki dönemde de artı, t ≥ 2,5, rastgeleden iyi. Geçen en iyi hal 2024-26'da bir kez; sonra canlı kâğıt.

| Hata | Önlem | Test |
|---|---|---|
| Kutu kapanmadan ya da dokunuştan sonra oluşan kutu kümeye girer | oluşum ≤ mumun açılışı, dokunuş o mumdan önce değil | elle kurulmuş kutular |
| Fiyat boşlukla kutunun altına açılır | açılış limitin iyi tarafındaysa açılıştan değil limitten sayılır, stop ötesindeyse işlem yok | elle kurulmuş |
| Dolum mumunda hedef sayılır | o mumda yalnız stop | 15. turun testi |

**19. tur sonucu, 2020-23: geçen yok, 2024-26 açılmadı.** Parantez: aynı stop ve hedefle rastgele an.

| Kural | 2020-21 | 2022-23 | t |
|---|---|---|---|
| ≥ 3 dilim, karşı kutu (ortanca 2,9R) | %28,4, +0,113R (+0,034), +20,6R/ay | %27,9, -0,031R (-0,043), -6,3R/ay | 1,1 |
| ≥ 4 dilim, karşı kutu | %29,1, +0,098R (+0,034), +8,7R/ay | %28,7, -0,004R (+0,014), -0,5R/ay | 0,9 |
| ≥ 3 dilim, 0,5R | %67,3, -13,1R/ay | %65,6, -36,2R/ay | -7,2 |
| ≥ 4 dilim, 0,5R | %68,6, -0,4R/ay | %65,5, -19,9R/ay | -4,6 |

Üst üste taze kutuya mekanik limit koymak, yükseliş yılları dışında kazandırmıyor. Elle seçilen işlemlerde fark varsa kümenin kendisinden değil, seçimden geliyor; bunu ancak işlem listesi gösterebilir.

# 20. tur: bütün bot kutudan kutuya olsa (2026-12-30, ölçmeden önce yazıldı)

Soru kullanıcının; kural 19. turdaki "≥ 3 dilim, karşı kutu" halidir, hiçbir ayarı değişmez. 2024-26 bu kural için ilk kez açılır, ama dönem başka kurallar için defalarca açıldığından temiz sınav sayılmaz. Sonuç yeni ayar seçmek için kullanılmaz.

1. **Girdi:** aynı coin listesi, aynı mumlar (2020-21 spot, 2022'den sonra vadeli), aynı maliyet (%0,15 + long'a günlük 0,0003 fonlama). Yalnız iki tarafın da verisi olan coinler.
2. **Üç hal:** (a) asıl model kutu_13, botun yerleriyle (30 yer); (b) yalnız kutudan kutuya, 30 yer; (c) ikisi birlikte, ortak 30 yer, coinde bir işlem, önce gelen girer; ayrıca (d) ayrı yerlerle toplam (30 + 20, botun bugünkü kâğıt düzeni).
3. **Çıktı:** dönem başına ayda işlem, isabet, R/işlem, ayda R, haftalık t, en derin düşüş (kapanışlara göre, R). Her işlem eşit risk; botun gerçek riski işleme göre değişir.

| Hata | Önlem | Test |
|---|---|---|
| Yer sınırı iki halde farklı uygulanır | (b) ve (c) aynı seçme fonksiyonu; (a) botunki | test_ortak_yer |
| Aynı coinde iki işlem sayılır | coin açıkken girilmez | test_ortak_yer |
| Dönem sonunda kapanmamış işlem kâr sayılır | sonucu boş olan atılır, sayısı yazılır | test_ortak_yer |
| Hisse kontratı bir tarafa girer | ortak liste | koşuda yazılır |

**20. tur sonucu** (ayda işlem, isabet, ayda R, en derin düşüş):

| Hal | 2020-21 | 2022-23 | 2024-26 | hepsi |
|---|---|---|---|---|
| Asıl model | 136, %54,6, +21,4R, 82R | 108, %54,5, +13,1R, 91R | 173, %54,1, +11,8R, 142R | 143, %54,3, +15,0R, 142R (t 3,5) |
| Yalnız kutudan kutuya | 212, %28,3, +21,2R, 214R | 263, %27,9, -4,6R, 430R | 338, %26,9, -24,8R, 973R | 280, %27,5, -5,7R, 1375R (t -0,9) |
| Birlikte, ortak 30 yer | 257, %41,7, +21,9R, 258R | 223, %41,0, +10,2R, 191R | 268, %42,2, +1,2R, 281R | 252, %41,7, +9,8R, 283R |
| Ayrı yerler, toplam | +39,2R, 238R | +6,5R, 336R | -3,7R, 530R | +11,7R, 641R |

Kurgu yalnız 2020-21'in yükselişinde long'dan kazandırdı. Asıl modelin yerine geçerse ya da yer paylaşırsa sonuç kötüleşiyor.

# 21. tur: kutudan kutuya, yalnız paylaşılan işlemdeki formasyonlarla, iki yön ayrı (2026-12-30, ölçmeden önce yazıldı)

Kullanıcının açıklaması: long'da alıcı kutusundan gir, satıcı kutusunda çık; short tam tersi; kümede paylaşılan işlemdeki formasyonlar olmalı. O işlemin kümesi: 12s engulf, 8s engulf, 4s doji, 2s doji+engulf.

1. **F1:** küme yalnız engulf, doji ve doji+engulf kutularından sayılır, en az 3 ayrı dilim.
2. **F2 (paylaşılan işlemin aynısı):** F1'in kutuları, en az 4 ayrı dilim, içinde 8s ya da üstü bir engulf **ve** 4s ya da altı bir doji ya da doji+engulf.
3. Giriş, stop, hedef (karşı kutu her formasyondan olabilir), 20 yer ve maliyet 19. turla aynı. Long ve short ayrı ayrı da yazılır (yer sınırı kendi içinde).
4. **Deneme:** 2 kural x (iki yön, long, short) = 6. **Geçme:** 2020-21 ve 2022-23 ikisi de artı ve t ≥ 2,5. 2024-26 kullanıcı bütün dönemi sorduğu için gösterilir; temiz sınav değildir.

| Hata | Önlem | Test |
|---|---|---|
| Süzgeç yalnız ilk kutuya bakar, kümeye değil | küme sayımı izinli kutularla yapılır | test_formasyon_suzgeci |
| Süzgeç hedefi de değiştirir | karşı kutular bütün formasyonlardan | test_formasyon_suzgeci |

**21. tur sonucu: geçen yok** (ayda R, isabet, parantezde t):

| Kural | 2020-21 | 2022-23 | 2024-26 |
|---|---|---|---|
| F1 iki yön | +17,1R, %27,3 (1,8) | -10,6R, %25,7 (-1,0) | -11,7R, %26,7 (-1,5) |
| F1 long | +31,7R, %29,8 (2,8) | -21,0R, %24,8 (-2,2) | -22,9R, %25,9 (-2,1) |
| F1 short | -12,6R, %25,3 (-1,9) | +7,6R, %28,0 (0,7) | +3,3R, %28,5 (0,3) |
| F2 iki yön | +2,0R, %28,2 (0,9) | -5,3R, %23,9 (-2,2) | +0,7R, %29,0 (0,2) |
| F2 long | +3,4R, %29,4 (1,8) | -2,8R, %23,5 (-1,7) | -2,2R, %27,5 (-0,9) |
| F2 short | -1,3R, %26,6 (-1,1) | -2,5R, %23,9 (-1,2) | +2,7R, %30,3 (0,7) |

Aynı formasyon dizilimi 2024-26'da kaybı durduruyor ama kazanç da bırakmıyor (ayda 76 işlem). Bottaki kâğıt kol F2'ye çevrildi, çünkü kullanıcı kümede bu formasyonları istedi.

# 22. tur: testin denetimi (2026-12-30, ölçmeden önce yazıldı)

**Bulgu (paylaşılan ETH işlemi).** Test bu yeri buluyor (4 dilim, 1550,77 kenarı, stop 1521,6; paylaşılan 1558 ve 1515) ama işlemi **almıyor**: 18:00'de düşüşün kendisi 1563,3'ten başlayan yeni satıcı kutuları bırakmış, en yakın karşı kutu 0,4R'de kalıyor ve "en az 1,5R" şartı eliyor. Paylaşılan hedef bu yakın kutuları değil, uzaktaki satıcı kutusunu almış. Yani hedef kuralı örnek işlemi temsil etmiyor.

1. **Temel:** 21. turun F2'si, 30 yer, iki yön.
2. **Her seferinde tek değişiklik:** (a) 1,5R'den yakın karşı kutular atlanır, hedef 1,5R'den uzaktaki ilk karşı kutudur; (b) en az R şartı yok; (c) kümede taze şartı yok, uzak kenarı 15m kapanışla kırılmamış olması yeter; (d) en az 3 dilim; (e) en az 2 dilim; (f) formasyon şartı yok, en az 4 dilim; (g) yer sınırı yok; (h) 8R üst sınırı yerine 20R; (i) stop genişliği sınırı yok; (j) emir 4 saat yerine 14 gün bekler, 1R kaçınca düşmez; (k) limit değince dolar; (l) maliyet sıfır; (m) aynı mumda önce hedef; (n) örnekteki paylarla: giriş kenarın %0,47 önünde, stop %0,43 daha geride; (o) a + n: örnek işlemin kendisi.
3. **Çıktı:** dönem başına ayda işlem, isabet, ayda R, t. 15 deneme var; en iyi çıkan kanıt sayılmaz. k, l ve m gerçekçi değildir, yalnız sonucun bunlara ne kadar bağlı olduğunu gösterir.
4. **Elle doğrulama:** ETH'de birkaç işlem ham 5m mumdan ayrı yazılmış basit kodla yeniden oynatılır; dolum, stop/hedef sırası, kutu kenarları ve maliyet karşılaştırılır.

| Hata | Önlem | Test |
|---|---|---|
| Yeni kod temel kuralı farklı hesaplar | temel, 21. turun sonucuyla birebir karşılaştırılır | koşuda (kesin eşitlik) |
| Kırılmış kutu taze olmayan kümeye girer | kırılma anı ayrı bulunur | test_kirilma |
| Çıkış kodu yanlış | basit, bağımsız ikinci kod | test_cikis_bagimsiz |

**22. tur sonucu:** şartların hiçbiri sonucu bozan taraf çıkmadı. 30 yer, iki yön; 2020-21 / 2022-23 / 2024-26, ayda R:

| Hal | 20-21 | 22-23 | 24-26 |
|---|---|---|---|
| temel (F2) | +1,5 | -4,9 | +0,7 |
| a: 1,5R'den yakın kutuyu atla | +4,3 | -3,3 | -1,8 |
| b: en az R yok | +1,9 | -8,4 | -3,2 |
| c: taze şartı yok | +10,7 | -9,3 | -23,2 |
| d: en az 3 dilim | +6,8 | -6,0 | -0,3 |
| e: en az 2 dilim | +10,3 | -4,3 | -4,6 |
| f: formasyon şartı yok | +8,4 | -3,0 | +1,5 |
| g: yer sınırı yok | +1,5 | -4,9 | +0,7 |
| h: 20R sınırı | +3,2 | -5,8 | +2,3 |
| i: stop sınırı yok | +1,1 | -5,1 | +1,2 |
| j: emir 14 gün bekler | +1,2 | -4,5 | +0,4 |
| k: limit değince dolar | +1,6 | -3,8 | +2,0 |
| l: maliyet sıfır | +2,5 | -2,7 | +5,3 |
| m: aynı mumda önce hedef | +1,5 | -4,9 | +0,8 |
| n: örnekteki giriş ve stop payı | +0,4 | -2,6 | +0,8 |
| o: a + n | +2,2 | -0,9 | +0,1 |

# 23. tur: ChoCh, sonra limit, hedef karşı kutu, sabit R yok (2026-12-30, ölçmeden önce yazıldı)

Kullanıcının tarifi: önce ChoCh oluşur, sonra limit geride kalan kutuya konur, fiyatın gelmesi beklenir; sabit R yok. ETH örneğinde (18:13 UTC'de dönüş): 15m'de (iki yanda 9 mum) son kırılım 11:30'da yukarı, 1h'de (iki yanda 3 mum) 06:00'da yukarı ve dönüşe kadar bozulmamış. 1h'de iki yanda 9 mumla yukarı kırılım yok. Bu yüzden iki aday: **15m/9** ve **1h/3**.

1. **Küme:** 21. turun F2'si ya da (G) her formasyondan en az 3 dilim. Kutular taze.
2. **ChoCh:** dokunuş anındaki son yapı kırılımı işlem yönünde ve kümenin ilk kutusunun başladığı andan sonra. Yalnız kapanmış mumlar.
3. **Emir anı:** küme şartının tamamlandığı an ile ChoCh'tan geç olanı. **Hedef:** emir anına kadar oluşmuş ve dokunuşa kadar değilmemiş en yakın karşı kutunun yakın kenarı. Emirden sonra oluşan kutular hedefi değiştirmez (ETH'de 18:00'de oluşan 1563 kutuları böyle eleniyordu; bu kuralla hedef 1728 olur, paylaşılan 1715).
4. Sabit R yok: alt ve üst R sınırı kalkar. Hedef girişe maliyetin üç katından (%0,45) yakınsa sonraki karşı kutu alınır; karşı kutu yoksa işlem yok. Stop kümenin arkası (%0,5-12 arası; çok dar stopta emir büyüklüğü patlar). En çok 14 gün.
5. **Deneme (5):** F2 ChoCh'suz, F2 15m/9, F2 1h/3, G 15m/9, G 1h/3. 30 yer, aynı maliyet. **Geçme:** 2020-21 ve 2022-23 artı, t ≥ 2,5. 2024-26 gösterilir, temiz sınav değil.
6. Ayrıca asıl modelde 4h EMA200 trend şartı kaldırılıp ölçülür (RED örneği).

| Hata | Önlem | Test |
|---|---|---|
| ChoCh dokunuş mumuyla bilinir | yalnız dokunuş mumu açılmadan kapananlar | test_yapi_gelecek |
| Hedef sonradan oluşan kutudan seçilir | kutunun bilindiği an ≤ emir anı | test_hedef_emir_aninda |

**Sonuç (23. tur): hiçbiri geçmedi.** Ayda R, 30 yer:

| Deneme | 2020-21 | 2022-23 | 2024-26 | İsabet |
|---|---|---|---|---|
| F2, ChoCh'suz | -0,8 | -7,6 | -6,0 | %51 / 47 / 52 |
| F2, ChoCh 15m/9 | -0,7 | -4,4 | -0,7 | %47 / 45 / 51 |
| F2, ChoCh 1h/3 | -1,6 | -4,8 | -2,4 | |
| G, ChoCh 15m/9 | -14,1 | -28,7 | -31,2 | |
| G, ChoCh 1h/3 | -7,4 | -20,9 | -32,1 | |

ChoCh ve ETH dizilimi şartları kaybı azaltıyor, bu yüzden ikisi de modelde kaldı; ama kural kazandırmıyor (F2 15m/9, 2020-23 t -2,55; 2024-26'da ayda 86 işlem). Asıl modelde (kutu_13) trend şartını kaldırmak sonucu düşürüyor: +10,8 / +9,5 / +2,4, şartla +21,4 / +13,1 / +11,8.

Kullanıcı kararıyla (30 Aralık 2026) F2 + ChoCh 15m/9, Demo'da asıl model oldu (`KUTUDAN_KUTUYA.md`); aynı gün kutu dilimleri 15 dakikadan 2 haftaya genişletildi (`kutudan_2`), bu hali ölçülmedi. Karşı kutuda yarım satış ve kırılan kutuya stop taşıma **ölçülmedi**.

# 24-25. tur: neden kaybediyor, güçlü çıkış, karma (2026-12-30)

**24. tur, kök şartı** (yapıyı kıran hareket bu kutudan başlamış): 23. turun F2 15m/9 girişlerinde -0,4 / -3,1 / -1,5R/ay, şartsız -0,7 / -4,4 / -0,7. Tek başına düzeltmiyor.

**25. tur** (`arastirma/neden25.py`): botun `kutudan_2` kuralı, 15 dilim, bütün ölçekler, botun çıkışıyla (yarım satış, stop girişe, kırılan kutuya taşınan stop, 30 gün), 30 yer. Ayda R, net (parantezde masrafsız):

| Ölçek | 2020-21 | 2022-23 | 2024-26 |
|---|---|---|---|
| Hepsi | -13,5 (-4,4) | -30,0 (-11,3) | -45,0 (-9,1) |
| 2-8 saat | -14,8 (-6,2) | -27,3 (-9,5) | -54,7 (-16,9) |
| 12 saat ve üstü | +0,1 (+1,5) | -4,3 (-1,1) | -0,5 (+6,5) |

Kaybın nedenleri: (1) masraf, 2024-26 kaybının %80'i; küçük ölçekte stop %2, masraf işlem başına 0,09R. (2) Giriş yeri masrafsız da aynı coin ve yönde rastgele bir andan iyi değil. Zararlı işlemlerin %40'ı 2R geri gidip sonra hedefe vardı, %35'i 2R ters gitti ve hedefi görmedi, %24'ü 2R görmeden hedefe vardı (dar stop). Stopu iki kat genişletmek kaybı azaltıyor (-0,100 → -0,063R, tek hedefle), kâra çevirmiyor.

**Güçlü çıkış** (1s mum: gövde ≥ 2 ATR, hacim ≥ 2 kat, yöndeki pay ≥ %54, kök kutuda; eşikler ETH örneğinden yuvarlandı, taranmadı): bütün ölçeklerde işlem başına 2024-26 long -0,234R, yani tek başına işe yaramıyor. 12 saat ve üstüyle +0,7 / -0,2 / +0,4R/ay, ayda 3-10 işlem, t ≤ 1: kanıt değil.

**Karma** (kutu_13'ün 30 yeri + ETH kurgusunun 10 yeri, coin başına tek işlem, ortak risk sınırı hesaba katılmadı):

| | 2020-21 | 2022-23 | 2024-26 | 2024-26 düşüş |
|---|---|---|---|---|
| kutu_13 | +21,4 | +13,1 | +11,8 | 142R |
| Karma | +22,8 | +13,0 | +12,2 | 117R |

Kullanıcı kararıyla Demo'da asıl model karma. 2024-26 birçok kez açıldığı için temiz sınav değil.

# 26. tur: elle seçilen kutuları ayıran ne (2026-12-30)

Elle paylaşılan işlemlerin vadeli coinlerdeki tekrarsız 70 kaydı (52'si girişten önce, 18'i açıkken paylaşılmış; liste depoda yok). Zaman mesaj saatidir; yalnız o ana kadar kapanmış mumlar kullanıldı. Seçilen kutu, aynı anda aynı yönde ve fiyatın %8 içinde duran taze kutularla karşılaştırıldı (57 kayıt, ortalama 5,6 aday).

- **Seçilen kutu küçük ve genç:** en büyük dilimin ortancası 1,5 saat, yaşı 1 saat. 30 Aralık ETH örneği gibi 12 saat ve üstü, en az 4 dilimli olan yalnız %5.
- **Ayıran şey:** aynı uzaklık ve yaşta daha çok dilimin üst üste gelmesi (z 2,5). Çıkış gücü, kök ve karşı kutunun uzaklığı ayırmıyor. ChoCh ve trend aynı andaki adaylarda aynı olduğu için bu karşılaştırmayla ölçülemez.
- **Girişin kendi üstünlüğü görünmüyor:** dolan 58 işlemde ilk stoptan önce 1R görme %45 (yönü bilmeyen girişte %50), 2R %29 (%33), 3R %21 (%25). Stop ortancası %1,6, masraf işlem başına 0,11R. Kendi yönetimi (erken kapama, stop taşıma) listede yok; örnek küçük.
- **Genç kutu, 2020-23 sınaması** (emirden sonra 3 saat içinde dolanlar): işlem başına -0,075 / -0,123R, 2024-26 -0,102R. 12 saat ve üstünde +0,033 / -0,080 / +0,006R. Geçmedi, kurala eklenmedi.

# 27. tur: çıkış karşı kutuda (2026-12-30)

Fikir: elle paylaşılan işlemlerde pozisyon karşı kutuda kapanır (long satıcı kutusunda, short alıcı kutusunda). Listedeki giriş ve stoplar korunup yalnız çıkış değiştirildi.

**Algoritma** (girdi → çıktı; olmazsa ne olur)
1. Giriş, stop, yön, zaman → dolan işlem. 5 günde dolmazsa ya da fiyat ölçeği uymazsa kayıt dışı.
2. Dolum anına kadar kapanmış mumlar → taze karşı kutular (15dk-2hf, girişten en az %0,45 uzakta). Kutu yoksa o çıkış için ölçüm yok.
3. Çıkış türü → hedef: ilk kutu / 1s ve üstü / 4s ve üstü / üst üste en az 4 dilim; ayrıca yarısı kutuda, stop girişe.
4. 5dk mumlarla sonuç, 20 gün sınır. Masraf %0,15 + long fonlama. Aynı mumda stop ve hedef varsa stop sayılır.
5. Aynı coin, yön, stop oranı ve çıkışla 60 rastgele giriş (±30 gün) → fark.
6. Bütün coinlerde benzer giriş: 15dk-4s kutu, 3 saat içinde ilk dokunuş, 15dk ChoCh yönü, çıkış aynı (`arastirma/kutu27.py`). Eşik: 2020-21 ve 2022-23'te artı.

**Hatalar ve önlemler**

| Hata | Önlem | Durum |
|---|---|---|
| Gelecekten kutu sızması | yalnız dolumdan önce kapanan mumun kutusu | kodda var, ayrı otomatik testi EKSİK |
| Açıkken paylaşılan işlem zaten kârdadır (seçme yanlılığı) | ayrı gösterilir, bir de mesaj anındaki fiyattan oynatılır | ölçüldü |
| Kâr kartları yalnız kazananlar | başarı hesabına katılmaz, yalnız kapanış yeri için bakılır | ölçüldü |
| Değen emri dolu saymak | bütün coinlerde %0,05 aşma şartı; listede değme yeter (iyimser) | ölçüldü |
| Çok çıkış denemek | hiçbiri sonuca göre seçilmez, hepsi yazılır | uyuldu |

**Liste, masraf dahil**

| Çıkış | Girişten önce paylaşılan | Rastgele giriş | Açıkken paylaşılan, kendi girişinden | Aynı işlemler, mesaj anından |
|---|---|---|---|---|
| İlk kutu | 41 işlem, %51, +0,02R, toplam +1,0R | %53, -0,12R | 18 işlem, %78, +0,38R | 16 işlem, %69, -0,01R |
| 1s ve üstü | 39 işlem, %44, -0,10R, toplam -3,9R | %43, -0,11R | 16 işlem, %69, +0,78R | 14 işlem, %57, 0,00R |
| 4s ve üstü | 35 işlem, %29, -0,01R, toplam -0,5R | %33, -0,10R | 14 işlem, %64, +1,13R | 11 işlem, %45, +0,08R |
| 4+ dilim üst üste | 33 işlem, %33, -0,25R, toplam -8,4R | %35, -0,18R | 14 işlem, %71, +1,28R | 11 işlem, %55, +0,27R |

Yarısını kutuda alıp stopu girişe çekmek girişten önce paylaşılanlarda %29-51 isabet, -7,6R ile +0,5R arası. Rastgele girişten farkın hiçbiri anlamlı değil (|t| ≤ 0,7). Açıkken paylaşılanlar kârdayken seçildiği için başarı ölçüsü olamaz.

**Kapanış yeri:** fiyatı tutan 18 kâr kartının %94'ü bir karşı kutuya değerken kapanmış, ama benzer büyüklükte hareketlerde bu zaten %91. 1s ve üstü kutuda %67 (benzer hareketlerde %44). Fikirle uyumlu, örnek küçük.

**Bütün coinler** (işlem başına R; parantezde rastgele giriş)

| Giriş, çıkış | 2020-21 | 2022-23 | 2024-26 |
|---|---|---|---|
| Hepsi, ilk kutu | -0,178 (-0,136), %35 | -0,236 (-0,174), %35 | -0,205 (-0,161), %37 |
| 3+ dilim üst üste, ilk kutu | -0,128 (-0,104), %42 | -0,184 (-0,137), %41 | -0,160 (-0,132), %43 |
| 3+ dilim üst üste, 4s ve üstü | -0,151 (-0,096), %24 | -0,214 (-0,142), %25 | -0,173 (-0,133), %26 |

Geçmedi, bota eklenmedi. Karşı kutu makul bir çıkış yeri, ama giriş rastgeleden iyi olmadıkça tek başına kazandırmıyor.

# 28. tur: giriş fiyatı tam nereye oturuyor (2026-12-30)

**Algoritma** (girdi → çıktı; olmazsa ne olur)
1. Elle paylaşılan girişler + mesaj anına kadar kapanmış mumlar → kutu, boşluk (FVG), eski dip/tepe, kırılmış tepe, son ters mum, fib, ortalama, gün seviyesi, yuvarlak sayı. Veri yoksa kayıt dışı.
2. Giriş ve stop ile seviyelerin uzaklığı → isabet. Aynı işlemde çevredeki rastgele fiyatlarla karşılaştırılır.
3. En güçlü seviye → kural: bacağın dibi (15dk-2s, 3 mumluk pivot) → önceki tepe kapanışla kırılır → tepeden 0,618 geri çekilmeye limit → stop dibin %5 bacak boyu arkasında. Dip kırılırsa ya da 3 gün geçerse emir yok.
4. Kural önce işlemleri yakalama oranıyla, sonra bütün coinlerde 2020-23'te kârla sınanır. Geçmezse bota girmez.
5. ChoCh/BoS ve bacağın dibindeki formasyon aynı işlemlerde işaretlenir, aynı coinin rastgele anlarıyla karşılaştırılır, sonra süzgeç olarak sınanır.

**Hatalar ve önlemler**

| Hata | Önlem | Durum |
|---|---|---|
| Yoğun seviye her fiyata denk gelir | aynı işlemde 400-1500 rastgele fiyat | ölçüldü |
| Çok seviye denemek şans eseri isabet verir | 0,3-0,96 arası 19 oran tarandı, tepe tek ve keskin mi bakıldı | ölçüldü |
| Dolumdan sonra oluşan mumu bilmek | tepe, kırılım, yapı yalnız önceki mumdan; pivot 3 mum sonra onaylanır | kodda var, ayrı otomatik testi EKSİK |
| Değen emri dolu saymak | %0,05 aşma şartı | kodda var, ayrı otomatik testi EKSİK |
| Aynı mumda stop ve hedef | stop sayılır | kodda var, ayrı otomatik testi EKSİK |
| Kurala uyan işlemi sonuca göre seçmek | kural yakalama oranıyla donduruldu, sonra kâra bakıldı | uyuldu |

**Giriş yeri** (girişten önce paylaşılan 52 işlem)

| Yer (fiyattan ≤ %0,05) | İşlemler | Rastgele fiyat | z |
|---|---|---|---|
| 15dk-2s bacağın 0,618'i | %50 | %24 | 4,5 |
| Boşluğun uzak kenarı (30dk-2s) | %29 | %5 | 7,7 |
| Taze kutunun üst kenarı | %58 | %46 | 1,9 |

Oran taramasında tepe yalnız 0,618'de (15dk bacakta z 7,7; 0,58'de 2,0, 0,65'te 2,5). 0,618 girişi **ve** stopu aynı bacağın hemen arkasında olan işlem %38, rastgelede %7 (z 9,0); 0,5'te %15'e %4. Stop en sık son 24 saatin dibinin (%25'e %7) ve kutu alt kenarının hemen arkasında. 30 Aralık ETH örneği de böyle: 1533 → 1598,8 bacağının 0,618'i 1558,1.

**ChoCh/BoS ve formasyon** (52 işlem; parantezde aynı coinin rastgele anları)

- 15dk yapı işlem yönünde: %81 (%51). 15dk ChoCh 6 saatten taze: %48 (%24).
- 5dk'da ChoCh'tan sonra son 3 saatte BoS: %52 (%22); 15dk'da %31 (%11).
- Bacağın dibinde engulf: %81 (%56); en ayırıcı dilim 1s (%35'e %19) ve 2s (%23'e %11). Doji, at nalı, dip süpürme ayırmıyor. Dürbün hafif (%62'ye %48).
- 4s yapı ve yön ayırmıyor.

**Bütün coinler** (`arastirma/fib28.py`, `fib28b.py`, `fib28c.py`; hedef bacağın tepesi, işlem başına R, masraf dahil, parantezde rastgele an)

| Kural | 2020-21 | 2022-23 | 2024-26 |
|---|---|---|---|
| 0,618, bacak ≥ %1,5 | -0,107 (-0,058) | -0,135 (-0,076) | -0,120 (-0,075) |
| + 15dk ChoCh ≤ 6 saat + dipte 1-2s engulf | -0,144 (-0,096) | -0,169 (-0,112) | -0,143 (-0,099) |
| + 5dk BoS | -0,159 (-0,088) | -0,191 (-0,118) | -0,143 (-0,104) |
| 0,618 + 4s ve üstü kutu | -0,054 (-0,044) | -0,097 (-0,057) | -0,081 (-0,069) |
| 0,618 + 12s kutu + boşluk | -0,099 (-0,047) | -0,068 (-0,076) | -0,062 (-0,064) |

0,5R hedefle isabet %64-68, yine eksi (masrafsız başa baş %66,7). kutu_13 girişlerinin 0,618'e denk gelenleri iki eski dönemde tutarlı biçimde daha iyi değil: +0,357 / +0,112, 2024-26 -0,031. Geçmedi, bota eklenmedi.

Kurala tam uyan ve dolan 16 paylaşılan işlemin %56'sı stoptan önce bacağın tepesine vardı (başa baş %41), öteki 26'sının %31'i. 16 işlem kanıt için az. Giriş yöntemi çözüldü; aynı kurala uyan binlerce kurulum arasından seçimin ölçütü bilinmiyor.

# 29. tur: 0,618 tarifine hacim (2026-12-30)

**Ölçüler (ölçümden önce yazıldı).** Normal hacim: dipten önceki 7 günün 5dk ortalaması. Yalnız dolumdan önce kapanan mumlar.

| Ölçü | Tanım | Beklenen yön |
|---|---|---|
| H1 kırılım | önceki tepeyi kapanışla geçen mumla biten 15dk'nın hacmi / normal | yüksek |
| H2 itiş | dipten tepeye ortalama hacim / normal | yüksek |
| H3 dönüş | tepeden dolum anına ortalama hacim / itişin ortalaması | düşük |
| H4 dip | dibin 1s mumu ve sonrakinden büyüğü / normal | yüksek |
| H5 pay | itişte işlem yönündeki piyasa emirlerinin payı | yüksek |

**Algoritma** (girdi → çıktı; olmazsa ne olur)
1. 28. turun 0,618 dolumları (bacak ≥ %1,5) + 5dk hacim → H1-H5. 7 günlük geçmiş ya da ölçü yoksa kayıt dışı.
2. Tarife uyan paylaşılan işlemler → aynı coinde ±30 gün, benzer boydaki kurulumlarla karşılaştırma. Benzeri yoksa atlanır.
3. 2020-23: her ölçü için en uçtaki %50/30/20/10; H1+H2+H3 ve beşi birlikte %50/30; üç hedef (0,5R, bacak tepesi, uzantı); long, short, ikisi; yalın ve ChoCh+engulf'lü → aday. Şart: 2020-21 ve 2022-23 ayrı ayrı artı, birlikte haftalık kümeli t ≥ 2, ayda en az 5 işlem. Aday yoksa 2024-26 kural seçmek için kullanılmaz.
4. En yüksek t'li tek aday 2024-26'da bir kez denetlenir; artı ve t ≥ 1 ise kâğıt kola gider.

**Hatalar ve önlemler:** dolum mumunun hacmini bilmek (yalnız önceki mumlar), sıfır hacim (kayıt dışı), eşiği denetim döneminden seçmek (eşikler 2020-23 dağılımından), çok deneme (tek aday denetlenir, deneme sayısı yazılır). İlk ikisinin ayrı otomatik testi EKSİK.

**Paylaşılan işlemler:** tarife uyan 20 işlemden 17-19'u ölçüldü. Hiçbir ölçü benzer kurulumlardan ayrılmıyor: ortalama sıra H1 0,50, H2 0,48, H3 0,51, H4 0,50, H5 0,46 (0,50 = fark yok; |z| ≤ 0,6). Yani seçim hacimle açıklanmıyor.

**Bütün coinler, 2020-23** (long+short, hedef bacak tepesi, işlem başına R, masraf dahil; en uçtaki %10)

| Kural | 2020-21 | 2022-23 | Ayda işlem |
|---|---|---|---|
| Hacimsiz | -0,109 | -0,135 | 8150 |
| H1 kırılım | -0,079 | -0,101 | 815 |
| H2 itiş | -0,048 | -0,097 | 815 |
| H3 sakin dönüş | -0,131 | -0,154 | 815 |
| H4 dip | -0,057 | -0,088 | 815 |
| H5 pay | -0,124 | -0,140 | 815 |
| H1+H2+H3 (%30) | -0,092 | -0,149 | 719 |

450 denemenin hiçbiri şartı geçmedi, bu yüzden kurala bağlı denetim yapılmadı ve kâğıt kol eklenmedi. En iyi ortalama: long, dip hacmi en yüksek %10 (≥ 2,5 kat), hedef uzantı: 2020-21 +0,067R, 2022-23 -0,050R, birlikte +0,006R (t 0,2). Aynı ayarın 2024-26 sonucu yalnız bilgi için aşağıda; seçim yapılmadı. Long -0,057R (t -2,0, rastgele -0,029), ayda 1162 işlem, masrafsız +0,008R; short -0,047R. Hacim masrafsız sonucu başa başa getiriyor, masrafı karşılamıyor.

# 30. tur: 0,618 tarifi büyük hareketlerde (2026-12-30)

Neden: 28-29. turlarda kaybın çoğu masraf; stop büyüyünce masrafın R payı düşer. 15dk-2s bacaklar denendi. 12s ve üstü kutu üst üste (ETH kurgusu) 25. turda ölçüldü, ama büyük dilimde 0,618 bacağı ölçülmedi.

**Algoritma ve ayarlar (ölçümden önce yazıldı)**
1. 1s (stop ≥ %2,5), 4s, 12s, 1g mumlar → 3 mumluk pivotla onaylı dip, önceki onaylı tepenin kapanışla kırılması. Geçmişi 90 günden kısa coin kayıt dışı.
2. Tepeden 0,618 geri çekilmeye limit, %0,05 aşmayla dolum; stop dibin %5 bacak boyu arkasında, %1,5-40 arası. Emir ömrü 30 mum (en az 3 gün). Dip kırılırsa emir yok.
3. Hedef bacak tepesi ya da 0,27 uzantı, limit. En uzun süre 20 / 20 / 60 / 90 gün.
4. Masraf: hedefte çıkış %0,05 (iki limit), stop ya da süre %0,12; long fonlama günde %0,03. Limit hedefin de dolması için %0,05 aşma istenir.
5. Hacim: yok ya da dip mumu ≥ 2,5 kat (dilimin son 30 gününe göre). Long, short, ikisi. Toplam 48 ayar.
6. Şart: 2020-21 ve 2022-23 ayrı ayrı artı, birlikte haftalık kümeli t ≥ 3 (48 deneme için şans payı), en az 100 işlem. Geçen tek en iyi ayar 2024-26'da bir kez denetlenir: artı ve t ≥ 1 ise kâğıt kol.

**Hatalar ve önlemler:** kapanmamış büyük mumu kullanmak (pivot onayı mum kapanışından sonra), fonlamayı unutmak (uzun süren long'da eklenir), az işlemden sonuç çıkarmak (en az 100 işlem ve t ≥ 3), dönem sonunda açık kalan işlem (kayıt dışı, sayısı yazılır).

**Sonuç, 2020-23** (long, hedef bacak tepesi, işlem başına R, masraf dahil)

| Ölçek | Stop ortancası | Hacimsiz 20-21 / 22-23 | Dip ≥ 2,5 kat 20-21 / 22-23 |
|---|---|---|---|
| 1s, stop ≥ %2,5 | %4,3 | +0,053 / -0,034 | +0,115 / +0,023 |
| 4s | %5,2 | +0,125 / -0,029 | +0,247 / +0,040 |
| 12s | %8,9 | +0,251 / +0,008 | +0,373 / +0,195 |
| 1g | %12,1 | +0,279 / -0,032 | +0,323 / -0,003 |

Stop ortancası long ve short birlikte. Hacimsiz short bütün ölçeklerde iki dönemde de eksi. 48 ayardan şartı yalnız biri geçti: **12s, long, dip ≥ 2,5 kat, bacak tepesi**: 378 işlem, %54, +0,281R, t 3,0, ayda +2,2R. Aynı coinde rastgele long da +0,182R verdiği için üstünlük zayıf (fark t 1,3).

**2024-26 denetimi (bir kez):** 692 işlem, %39, -0,080R (t -1,0), ayda -1,6R, düşüş 106R; rastgele long +0,109R. Yıllara göre 2024 -0,03, 2025 -0,31, 2026 +0,03R. **Kaldı**; kâğıt kol eklenmedi. Büyük harekette masraf engeli kalkıyor, ama 2020-23 kazancı giriş yerinden çok o yılların yükselişinden geliyor.

# 31. tur: 0,618 girişinde hacim profili (2026-12-30)

Girişin durduğu fiyatta ne kadar hacim birikmiş (bacağın ve son 7 günün profili, en yoğun fiyata uzaklık, dip ile giriş arasındaki pay). Yalnız emirden önceki 5m mumlar. **Sonuç:** 378 denemenin 2020-23'te hiçbiri şartı (iki dönem artı, t ≥ 2, ayda ≥ 5 işlem) geçmedi; canlıya kural eklenmedi.

# 32. tur: elle paylaşılan işlemlerin izleri, çıkış karşı kutuda (2026-12-30)

Elle paylaşılan işlemler aynı coinin rastgele anlarından şurada ayrılıyor: giriş en az 5-6 dilimin kutusunda, 4s kutu ve engulf, stop 2-6s kutunun arkasında, dönüşte karşı taraf baskın, dipte hacim. Aynı izler bütün coinlerde arandı (`arastirma/fib32.py`): 126 deneme, **geçen yok**.

| 2020-23, long + short, karşı kutu ≥ 15dk | Ayda | İsabet | 2020-21 | 2022-23 | Masrafsız |
|---|---|---|---|---|---|
| Yalın 0,618 | 5445 | %44 | -0,077 | -0,156 | -0,011 |
| En az 6 dilim üst üste | 2471 | %45 | -0,069 | -0,156 | -0,002 |
| 4s engulf | 634 | %47 | -0,090 | -0,133 | -0,007 |
| Stop 2-6s kutunun arkasında | 2531 | %49 | -0,061 | -0,133 | -0,006 |
| Dip hacmi ≥ 2,5 kat (canlıdaki) | 455 | %50 | -0,045 | -0,068 | +0,016 |
| Bütün izler + dip hacmi | 55 | %55 | -0,059 | -0,088 | -0,008 |

Kullanıcının kararıyla `fib_1` yalnız Demo'da çalışır (`FIB_YONTEMI.md`); gerçek hesabın şartlarına sayılmaz. Canlı kod ile ölçüm kodu 4 coinde 12 gün karşılaştırıldı (`arastirma/fib_denk.py`): 213 dolumun 213'ü aynı an ve fiyatta.

# Eski modelde trend filtresi (A6) açık ve kapalı (2026-12-30)

30 yer, ayda R (en büyük düşüş):

| | 2020-21 | 2022-23 | 2024-Kasım 2026 |
|---|---|---|---|
| Filtre açık | +21,4 (82R) | +13,1 (91R) | +11,8 (142R) |
| Filtre kapalı | +10,8 (102R) | +9,5 (153R) | +2,4 (249R) |

Kapalı hali her dönemde daha az kazandırdı; kullanıcı kapatmayı seçti, açık hali kâğıtta yan yana izlenir (`golge.py`).

# Bütün işlemler +0,5R'de kapansaydı (2026-12-30)

Aynı giriş ve ilk stop; aynı mumda önce stop, dolum mumunda yalnız stop, masraf %0,15 + long fonlama.

| | İşlem | İsabet | İşlem başı R | Rastgele giriş |
|---|---|---|---|---|
| Elle paylaşılan, girişten önce | 48 | %73 | -0,038 (masrafsız +0,093) | %66, -0,146 |
| Bunların 0,618 tarifine uyanları | 10 | %50 | -0,361 | %65, -0,137 |
| Bütün coinler, dip hacmi ≥ 2,5 kat, 2020-21 / 2022-23 | 25.360 | %68,2 / %66,9 | -0,038 / -0,081 | %67,6 / %67,7, -0,049 / -0,070 |
| Bütün coinler, yalın, 2020-21 / 2022-23 | 280.536 | %66,2 / %65,5 | -0,101 / -0,134 | aynı |

0,5R hedefte masrafsız başa baş %66,7'dir; dar stoplarda masraf bunu %71-75'e çıkarır. Giriş isabeti rastgeleden ayrılmıyor. Canlıda her `fib_1` işleminin yanında `r_yarim` olarak izlenir (F15).

# 33. tur: stop olacak kurulumları girişten önce elemek (2026-12-31)

Soru: 0,618 kurulumlarında stop olanlar, girişten önce bilinenlerle ayrılabilir mi; giriş ve hedef limit olunca ve dar stoplar elenince +0,5R çıkış masrafı karşılar mı.

**Algoritma (ölçümden önce yazıldı)**

| # | Adım | Çıktı | Başarısız olursa |
|---|---|---|---|
| 1 | Kurulumlar: 15dk-2s bacak, 15dk ChoCh, 0,618 limit, stop %0,5-12, dolumda fiyat emri %0,05 aşar | dolan kurulumlar | Aşma yoksa işlem yok |
| 2 | Çıkış: +0,5R'de limit; fiyat hedefi de %0,05 aşmadan dolmaz. Aynı mumda önce stop, dolum mumunda yalnız stop, en çok 20 gün | kazandı / stop | Veri biterse kayıt dışı |
| 3 | Masraf: hedefte %0,05 (iki limit), stop ve sürede %0,12; long fonlama günde %0,03 | net R | – |
| 4 | Girişten önce bilinenler: üst üste dilim, 4s kutu / engulf, stopun önündeki kutu, dip hacmi, dönüşte karşı pay, stop genişliği (%, 24 saatlik ortalama muma göre), oynaklık, coin ve BTC trendi (4h EMA200), coin ve BTC'nin 24 saatlik gidişi, bacak boyu ve yaşı, saat | ölçüler | Eksik ölçü → kurulum elenir |
| 5 | Eşikler 2020-21'in %20/40/60/80 dilimlerinden. 1, 2 ve 3 şartlı kurallar yalnız 2020-21'de seçilir: 2020 ve 2021 ayrı ayrı artıya en yakın, ayda en az 20 işlem, en yüksek ortalama net R. Her uzunluktan **tek** kural kalır | en çok 3 kural | – |
| 6 | Sınav 2022-23, bir kez: net R > 0 ve haftalık kümeli t ≥ 2. Geçen olursa 2024-26'ya bir kez bakılır | geçti / kaldı | Kaldıysa bota eklenmez |
| 7 | Rapor: elenen stop, kaybedilen kazanan, masraf dahil R, rastgele giriş | tablo | – |

**Hatalar ve önlemler**

| Tür | Hata | Önlem | Test (`arastirma/fib33.py test`) |
|---|---|---|---|
| Veri | Dolum mumunu ya da sonrasını ölçüye katmak | Bütün ölçüler dolum mumundan önceki kapanmış mumlardan | gelecek değişince ölçü değişmez |
| Kural | Dokunmayı dolum saymak | Girişte ve hedefte %0,05 aşma | hedefe değip aşmayan mum |
| Kural | Aynı mumda hedefi stoptan önce saymak | Önce stop; dolum mumunda hedef yok | aynı mum, dolum mumu |
| Sayısal | Çok denemede şansla geçen kural | Seçim 2020-21, sınav 2022-23, uzunluk başına tek kural | EKSİK (yöntemle) |
| Sayısal | Aynı anda açılan işlemleri bağımsız saymak | Haftalık kümeli t | EKSİK (yöntemle) |
| Test-canlı | Limit hedef dolmaz, kaçan emir | %0,05 aşma; canlıda `r_yarim` izlenir | test_fib.py test_yarim_r |

**Sonuç: kaldı.** 10.208 deneme. Elenen stop ve kaybedilen kazanan, aynı dönemin bütün kurulumlarına göre.

| Kural (2020-21'de seçildi) | Dönem | Ayda | İsabet | Net R | t | Elenen stop | Kaybedilen kazanan | Rastgele |
|---|---|---|---|---|---|---|---|---|
| Hepsi | 2020-21 | 5787 | %64,8 | -0,076 | -14,5 | – | – | -0,073 |
| | 2022-23 | 5623 | %63,8 | -0,103 | -18,6 | – | – | -0,082 |
| Stop ≥ %3,25 | 2020-21 | 1158 | %69,3 | +0,023 | 2,2 | %83 | %79 | -0,003 |
| | 2022-23 | 474 | %67,9 | 0,000 | 0,0 | %93 | %91 | 0,000 |
| Stop ≥ 5,3 ortalama mum + oynak coin (5dk mum ≥ %0,84) | 2020-21 | 166 | %72,3 | +0,075 | 3,9 | %98 | %97 | +0,020 |
| | 2022-23 | 33 | %71,0 | +0,053 | 1,0 | >%99 | %99 | +0,028 |
| Üstteki + BTC 24 saatte işlemin tersine ≥ %1,8 | 2020-21 | 37 | %76,4 | +0,136 | 4,9 | >%99 | %99 | +0,025 |
| | 2022-23 | 6 | %70,9 | +0,053 | 0,5 | >%99 | >%99 | -0,096 |

Hiçbiri 2022-23'te t ≥ 2 vermedi; 2024-26'ya bakılmadı, bota kural eklenmedi. Stop olanlar önceden ayrılmıyor: eleyen her kural kazananı da neredeyse aynı oranda eliyor. Üst üste kutu, engulf, trend, alıcı payı ve BTC yönü tek başına net R'yi hiçbir beşte birde artıya geçirmiyor. Fark eden tek ölçü stop genişliği, o da masraf payından: %3,25'ten dar stoplar elenince kayıp sıfıra iniyor, kâr çıkmıyor.

Bilgi için (seçim yapılmadı), dip hacmi ≥ 2,5 kat ve stop ≥ %3,25: +0,5R çıkış +0,025 / -0,007R; karşı kutuda çıkış -0,018 / -0,023R (2020-21 / 2022-23). Stop ≥ %0,5 iken karşı kutu -0,045 / -0,068R idi.

# 34. tur: dürbünü engulf ya da at nalı mı güçlü kılıyor (2026-12-31)

Soru: girişte dürbünün yanında aynı yönde engulf ya da at nalı kutusu olması sonucu iyileştiriyor mu; hangi dilimde.

**Algoritma (ölçümden önce yazıldı)**

| # | Adım | Çıktı | Başarısız olursa |
|---|---|---|---|
| 1 | Girişler: (a) eski model, trend filtresi açık, sinyal kutusu dürbün; (b) 0,618 girişi, girişi içine alan 1s ve üstü dürbün kutusu; (c) elle paylaşılan, girişten önce bilinenler | girişler | Sonucu olmayan kayıt dışı |
| 2 | Destek: 1s-2hf dilimde, girişten önce kapanmış, kırılmamış, 60 günden genç, aynı yönde kutu. (a)'da ChoCh dibi ile giriş arasına, (b, c)'de giriş fiyatına denk gelir. **Taze:** sinyal kutusu oluşmadan önce ((b, c)'de girişten önce) değilmemiş | dilim başına destek | Kutu yok → desteksiz |
| 3 | At nalının son mumu tanım gereği engulf'tur; aynı mumdaki engulf at nalı sayılır, engulf desteği sayılmaz | çakışmasız destek | – |
| 4 | Gruplar: tek başına; engulf, at nalı, ikisi birden, doji. Dilim: 1-3s, 4-8s, 12s+, herhangi. Taze ve kırılmamış ayrı | gruplar | 30'dan az işlem → "az" |
| 5 | Ölçü: isabet, masraf dahil işlem başı R, destekli ile desteksiz farkı (haftalık kümeli t), botun yerleriyle aylık R | tablo | – |
| 6 | Seçim 2020-23: iki dönemde de destekli > desteksiz ve destekli > 0, farkın t'si ≥ 2, ayda ≥ 5 işlem. Geçenlerden t'si en yüksek **tek** kural 2024-26'da bir kez denetlenir | geçti / kaldı | Geçen yoksa 2024-26'ya bakılmaz |

**Hatalar ve önlemler**

| Tür | Hata | Önlem | Test (`arastirma/destek34.py test`) |
|---|---|---|---|
| Veri | Girişten sonra oluşan ya da kırılan kutuyu bilmek | Kutu kapanışı ve kırılma anı ≤ giriş anı | geleceği değiştirince destek değişmez |
| Kural | At nalını iki kez saymak | Adım 3 | aynı mumdaki engulf düşer |
| Kural | Destek şartı işlemi azaltır, işlem başı R yanıltır | Aylık R, botun yerleriyle ayrıca | EKSİK (yöntemle) |
| Sayısal | Çok grupta şansla geçen | İki dönem şartı, tek denetim | EKSİK (yöntemle) |

**34b: girişin önündeki karşı formasyonlar (ölçümden önce yazıldı).** Karşı yönde, 1s ve üstü, girişten önce kapanmış, kırılmamış ve hiç değilmemiş (taze) kutunun yakın kenarı girişin 0-0,5R ya da 0,5-1R önündeyse yol **kapalı**, yoksa **açık**. Engulf, at nalı, dürbün, doji ve dilim kovaları ayrı. Girişler: eski model (trend filtresi açık, bütün sinyaller) ve 0,618 (bütün kurulumlar; karşı kutu ve 0,5R çıkış). Geniş stop daha çok kutuyu 1R'nin içine sokar ve masraf payını düşürür; bu yüzden fark, stop genişliğinin onda birlik dilimleri içinde de ölçülür ve şart bu düzeltilmiş farkta aranır. Seçim ve denetim 34a ile aynı: "açık" iki dönemde de > "kapalı" ve > 0, düzeltilmiş farkın t'si ≥ 2; geçenlerden tek kural 2024-26'da bir kez. Veri hatalarının önlemi ve testi 34a'daki gibi (`destek34.py test`).

**Denetim (sonuca bakmadan yazıldı):** 34a'da t'si en yüksek kural "eski model, sinyal dürbün + kırılmamış, 4s ve üstü at nalı desteği" (fark t 2,6). 2024-Kasım 2026'da bir kez: destekli > desteksiz, destekli > 0 ve farkın t'si ≥ 1 ise geçer. 34b'de geçen kural yok, denetim yapılmaz.

**Sonuç 34a: kaldı.** 156 karşılaştırma; eski modelde 6'sı 2020-23 şartını geçti, 0,618'de hiçbiri. İşlem başı R, eski model, bütün dürbün adayları (yer sınırı yok):

| Dürbünün yanında (kırılmamış) | 2020-21 | 2022-23 | Olmayana göre fark, t |
|---|---|---|---|
| Hiçbiri (tek başına) | +0,138 | +0,210 | 0,3 |
| Engulf, herhangi dilim | +0,116 | +0,185 | 0,2 |
| Engulf 1-3s / 4-8s / 12s+ | +0,087 / +0,162 / +0,203 | +0,188 / +0,163 / +0,281 | -0,5 / 0,4 / 2,4 |
| At nalı, herhangi dilim | +0,181 | +0,215 | 2,1 |
| At nalı 1-3s / 4-8s / 12s+ | +0,050 / +0,349 / +0,301 | +0,212 / +0,181 / +0,264 | -0,2 / 2,1 / 1,8 |
| At nalı 4s ve üstü (seçilen) | +0,330 | +0,202 | 2,6 |
| Engulf + at nalı | +0,141 | +0,221 | 1,4 |
| Yalnız doji | +0,078 | +0,139 | -1,5 |

2024-Kasım 2026 denetimi (bir kez): 4s ve üstü at nalı destekli +0,065R, %52,7; desteksiz +0,034R, %52,5; farkın t'si 0,96 (şart 1). Botun yerleriyle:

| Ayda R (işlem) | 2020-21 | 2022-23 | 2024-Kasım 2026 |
|---|---|---|---|
| Bugünkü model, bütün sinyaller (filtre açık) | +21,4 (136) | +13,1 (108) | +11,8 (173) |
| Yalnız dürbün, engulf destekli | +15,7 (96) | +9,2 (86) | bakılmadı |
| Yalnız dürbün, 4s+ at nalı destekli | +12,9 (53) | +6,6 (54) | +7,3 (97) |

Yön üç dönemde de aynı ama küçük; destek şartı işlemi azalttığı için aylık kazancı düşürüyor. 0,618 girişinde destek farkı ya yok ya ters: engulf destekli -0,090 / -0,156R, desteksiz -0,037 / -0,146R.

**Sonuç 34b: kaldı.** 81 karşılaştırma, geçen yok. Eski modelde 0-1R yolu açık +0,092 / +0,184R, kapalı +0,119 / +0,109R (düzeltilmiş farkın t'si 0,5). 0,618'de de stop genişliği düzeltilince fark kalmıyor (t ≤ 1,5). Yolu açık şartı botun yerleriyle ayda +15,9 / +9,6R (şartsız +21,4 / +13,1R).

**Elle paylaşılan, girişten önce bilinen 48 işlem** (0,5R sütunu masraf dahil):

| | İşlem | 1R gören | 0,5R'de çıksa |
|---|---|---|---|
| Engulf var / yok | 33 / 15 | %58 / %40 | -0,04 / -0,04R |
| 4-8s engulf var / yok | 25 / 23 | %64 / %39 | +0,06 / -0,15R |
| At nalı var / yok | 22 / 26 | %59 / %46 | -0,12 / +0,03R |
| Dürbün + engulf + at nalı | 14 | %64 | +0,05R |
| 1R içinde taze karşı kutu var / yok | 15 / 33 | %53 / %52 | 0,00 / -0,06R |

4-8s engulf bu işlemlerde %52, aynı coinin rastgele anında %18. Fark bu kadar az işlemde şansla açıklanabilir (%64 ile %39, Fisher p = 0,15). Bota kural eklenmedi.

# 35. tur: beklerken ChoCh ters dönen emri silmek doğru mu? (2026-12-31)

**Neden:** 30 Aralık ETH vadelide botun kodu geriye oynatıldı. Bot 15:43'te (UTC+1) 1558,15'e long buldu (stop 1529,71, hedef 1604,47, dipte 2,85 kat hacim), ama iki şey engelledi: aynı coinde eski modelin long'u açıktı (F7, yalnız kâğıt) ve 16:45'te 15m ChoCh aşağı döndü (F9, emir silindi). Fiyat 18:50'de girişe geldi, 1548,37'den döndü, 01:00'den sonra hedefi geçti. Bir işlem kural değiştirmez; bu yüzden şart bütün coinlerde ölçüldü.

**Algoritma**
1. Girdi: 28 ve 31. turun 0,618 dolumları; bacak ≥ %1,5, stop ≥ %0,5, dipte ≥ 2,5 kat hacim. Ölçü yoksa kayıt dışı.
2. Dolum anındaki 15m ChoCh yönüne göre ikiye ayrılır: aynı yönde (bot emri tutar), ters (bot siler).
3. İkisinde de çıkış botunki: karşı kutu, masraf ve fonlama dahil. Karşı kutu yoksa kayıt dışı. Çıktı: dönem başına net R. Kod: `arastirma/choch35.py`.

**Hata kataloğu:** geleceği görme → ChoCh yalnız dolumdan önce kapanan mumlardan (31. tur verisi) · tek örneğe uydurma → karar 200 coinden, ETH'den değil · piyasa yönü → aynı coin ve yönde rastgele giriş yanında · 2024-26 temiz sınav değil → yalnız bilgi.

| Net R / işlem (isabet) | 2020-21 | 2022-23 | 2024-Kasım 2026 |
|---|---|---|---|
| ChoCh aynı yönde, emir durur | -0,045 (%50) | -0,068 (%50) | -0,091 (%49) |
| ChoCh ters döndü, bot siler | -0,006 (%67) | -0,048 (%65) | -0,040 (%66) |
| Ters dönenlerde yalnız long | +0,071 (%69) | -0,016 (%66) | -0,024 (%67) |

**Sonuç: kural değişmedi.** Silinen emirler tutulanlardan biraz daha az kaybettiriyor, ama onlar da 2022'den sonra eksi. Emirleri silmemek ETH gibi işlemleri yakalar, toplamı artıya geçirmez.
