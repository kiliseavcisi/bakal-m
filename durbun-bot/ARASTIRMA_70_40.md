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

(ölçümden sonra doldurulur)
