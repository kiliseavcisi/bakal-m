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
