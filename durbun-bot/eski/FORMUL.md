# Mehmet modeli: algoritma (sürüm 2026-12-12c)

Grubun paylaştığı işlemler, kurallar ve grafikler incelenerek kurulan, geri testle ayarlanan algoritma.
Konuşma içeriği, ekran görüntüleri ve alıntılar bu depoda tutulmaz. Kısaca: **yol (bias) → bölge (kutu) →
bölgede likidite → küçük zaman diliminde kırılım (ChoCh) → Fibonacci geri çekilmesine giriş → iz süren stop.**

Aşağıda short anlatılıyor; long için her şeyin tersi.

## 1. Yol (bias): coin nereye gitmek istiyor?
`MUSTAFA_BIAS=bosyapi` (varsayılan)
- **Günlük boşaltılmış bölge:** gövdesi önceki 14 günün ortalama mum boyunun 1,25 katından büyük günlük mum güçlü
  bir harekettir. Hareketin çıktığı bölge = önceki günün iğneden iğneye aralığı + güçlü mumun açılışı. Fiyat 60 gün
  içinde bu bölgeye geri dönerse yol o hareketin yönüdür (aşağı boşaltılan bölgeye yükselen fiyat → short).
- Bölge yoksa **4h piyasa yapısı:** son kapanışla kırılan pivot (3+3 mum) dip ise yol aşağı. (`bos` = sadece bölge:
  tüm şartlarla 31 işlem +1,23R ama toplam 38R; bosyapi 106 işlem +0,83R, toplam 88R.)
- İşlem yolun yönünde değilse açılmaz. BTC işlemi engellemez; BTC ters trenddeyse (4h EMA200) mesajda uyarı,
  cüzdanda yarım risk (`CUZDAN_BTC_TERS_RISK=0.5`).

## 2. Bölge (kutu)
- 30m, 1h, 2h, 4h, 6h, 12h, 1d, 1w grafikte **dürbün** formasyonu (tek kutu yeter) veya birden fazla zaman diliminin
  kutularının çakıştığı bölge. Kutu en fazla 10 gün eski.
- Kutu **taze** olmalı (oluştuktan sonra fiyat girmemiş). Kutunun uzak kenarı kapanışla kırılırsa kurulum iptal.
- Bölgede **taze doji** kutusu şart (5m-1d, gövde ≤ menzilin %10'u); bunlardan biri **5m** doji olmalı.
- Bölgede **likidite** şart: en az 2 taze **eşit tepe** (short) / **eşit dip** (long). Eşit tepe = iki pivot tepe
  (2+2 mum) arasındaki fark ≤ %0,1, aralarında 3-50 mum ve aradaki fiyat ikisinin üstüne çıkmamış (5m-1d).
  Taze = oluştuktan sonra fiyat girmemiş: stoplar hâlâ orada, fiyat bölgeye gelince bu stopları alıp döner.
  (`MUSTAFA_ESIT=2`, `MUSTAFA_DOJI_ZORUNLU=5m`; ikisi birlikte 301 işlem +0,26R → 106 işlem +0,83R, stop oranı
  %46 → %38, yeni 40 coin +0,28 → +1,04R, 8/8 çeyrek artı, toplam R 78 → 88.)
- Bölgedeki uç mumun (tepe/dip, likiditenin alındığı mum) hacmi kırılımdan önceki 20 mumun ortalamasının en az
  1 katı şartı (`MUSTAFA_UC_HACIM=1.0`, varsayılan kapalı): 106 işlem +0,83R → 73 işlem +1,01R, stop %38 → %33,
  ama toplam R 88 → 74.
- Bölgede taze **at nalı seviyesi** (renkleri sırayla değişen 4 mumun aynı fiyatta üst üste binen gövdeleri, 5m-1h)
  varsa mesajda "güçlü kurulum" yazar (şart değil).

## 3. Bölgede likidite ve kırılım (ChoCh)
- Fiyat bölgeye girer; bölgedeki en uç tepe izlenir (alıcıların stopları burada alınır).
- Kutunun zaman dilimine göre küçük zaman diliminde (30m-4h kutu → 15m, 6h-1d → 1h, 1w → 4h) bölgeye
  bölgedeki tepeden önceki son dip kapanışla kırılır: **ChoCh**. **Kırılan dip kutunun içinde olmalı**; kutunun
  dışında (short için kutunun altında) yapılan kırılım sayılmaz. Kutuya dönüşten sonra en fazla 96 saat beklenir.
  (`MUSTAFA_GIRIS=ic`, varsayılan. Eski `ic2` = kutunun dışında kalan dip de olabilir: 682 işlem +0,234R,
  yeni 40 coin +0,165R; `ic` 301 işlem +0,259R, yeni 40 coin +0,281R. Kırılım kapanışının da kutuda olması
  şartı daha kötü: +0,174R.)
- Kırılım mumunun hacmi son 24 saatin ortalamasının en az 1,5 katı; son 24 saatte satıcılar baskın
  (taker alış-satış dengesi işlem yönünde > 0).

## 4. Giriş, stop, çıkış
- **Giriş:** kırılım hareketinin (bölgedeki tepe → kırılım sonrası dip) 0,618 Fibonacci geri çekilmesine limit emir;
  6 saatte dolmazsa iptal. Fiyat dolmadan 1R gerisine kaçarsa iptal.
- **Stop:** bölgedeki tepenin %0,1 üstü; en az %1 (daha darsa %1'e genişletilir), en fazla %12.
- **Çıkış:** iz süren stop: fiyat +1R'yi geçince stop girişe, +2R'de +1R'ye ... (her tam R'de bir basamak);
  en uzun 10 gün.

## 5. Otomatik işlem (cüzdan)
`CUZDAN_MOD=demo` (önce sahte parayla) / `gercek` (panelden onay gerekir). Kâğıt bot emir verince borsaya aynı
limit emir gider; dolunca stop konur, iz süren stop borsada taşınır; kâğıt kurulum iptal olursa borsa emri iptal.
Hata durumları ve korumalar `cuzdan.py` başındaki açıklamada; Telegram'da sahip `/acil` (hepsini kapat, yeni emir
yok) ve `/devam` yazabilir.

## Geri test özeti (80 coin, 2025-2026, ücret dahil; yeni 40 coin ayrıca dışarıda bırakılmış test)

| Aşama | İşlem | Ort. R | Yeni 40 coin |
|---|---|---|---|
| Kutu + ChoCh + fib giriş, filtresiz | 14159 | −0,04 | −0,06 |
| + hacim + denge + taze doji | 1361 | +0,08 | +0,04 |
| + yol (eski: 4h EMA50) | 622 | +0,18 | +0,11 |
| **+ yol (boşaltılmış bölge / 4h yapı)** | 673 | **+0,24** | **+0,19** |
| aynı, BTC de aynı yönde | 399 | +0,37 | +0,21 |
| aynı, BTC ters | 283 | +0,05 | +0,10 |
| ChoCh kutunun içinde (`ic`) | 301 | +0,26 | +0,28 |
| **+ likidite (≥2 taze eşit tepe/dip) + 5m doji (varsayılan)** | 106 | **+0,83** | **+1,04** |
| + uç mum hacmi ≥ 1× (kapalı) | 73 | +1,01 | +1,19 |

BTC tersken yarım risk: toplam 159R → 153R, en büyük düşüş 41R → 35R (getiri/düşüş 3,9 → 4,4).

Grubun paylaştığı 146 işlem/kurulumla karşılaştırma: kutuların hepsinde bot da bir dürbün kutusu görüyor;
yön, kutu eşleştiğinde %83 aynı. Grubun girişlerinin çoğu 5m/15m kutudan ve ChoCh beklemeden yapıldığı için
bot bunların çoğunu birebir almıyor; bu girişleri aynen kopyalamak geri testte eksi verdi (−0,08 / −0,21R).

Denenip eklenmeyenler: kutuyu ilk dokunuşta giriş dolmazsa ikinci kez kullanmak (105 ek işlem +0,10R; ilk dokunuş
işlemlerinin yerini aldığı için yeni 40 coinde ortalama +0,165 → +0,130R) · at nalını giriş kutusu yapmak (her
tanımda eksi) · likidite süpürmeyi şart koşmak (daha kötü) · 15m ve 45m kutular (ortalamayı düşürüyor) · bias olarak
pahalı/ucuz bölge, haftalık yapı, günlük EMA'lar.
