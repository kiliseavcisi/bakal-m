# Mehmet modeli (MODEL=mustafa) — Algoritma ve Hata Kataloğu

> **Eski model.** Botun varsayılan motoru artık `sade.py`, belgesi [SADE_ALGORITMA.md](SADE_ALGORITMA.md).

Kural ayrıntıları ve sayılar: `FORMUL.md`. Bu belge akışı ve hataları tutar.

## 1. Amaç ve ölçüt
- Az ama sağlam işlem: ort. R ≥ +0.5, stop oranı ≤ %40, toplam R ≥ 78 (2 yıl, 80 coin geri test).
- **UYARI (2026-12-19, canlı kodla uzun sınav):** varsayılan ayarlar canlı fonksiyonlarla (cakisma_entry 4500/4500 aynı;
  Live sınıfı 8 coinde tekrar oynatıldı: tetik 246/246, işlem 7/7, R birebir) yeniden koşuldu. Komisyon dahil:
  tam varsayılan 81 coin 2025-02→2026-11: 352 işlem −0.20R/işlem (t −2.9), isabet %31; uzun dönem 200 coin 2020-2026
  (5m doji yerine 15m..1d doji): 1185 işlem −0.13R, gevşek varyant 7444 işlem −0.11R; her yıl eksi (2022 hariç bir
  varyantta), top ve yeni coinlerde eksi, aynı risk/çıkışla rastgele girişten iyi değil (−0.08R). Aşağıdaki "106 işlem
  +0.47R" ölçümü canlı kodla tekrarlanmıyor (aynı coin/dönemde canlı kod 352 işlem −0.20R). Sonuç: bu ayarlarla
  GERÇEK PARA YOK; bot kâğıt üstünde (CUZDAN_MOD=kapali/demo) kalır. Ayrıntı: araştırma raporu (ajan9).
- (ESKİ, tekrarlanamadı) Geri test (2026-12-15, kademeli kâr): 106 işlem, +0.47R, 50R, işlemlerin %62'si kârla kapanır, 8/8 çeyrek artı
  (IS +0.39 / OOS +0.58). Aynı işlemler yalnız kayan stopla: +0.83R, 88R, %45 kârlı. Kullanıcı kâr almayı seçti.
  Genel hedef 5R: 52R / +0.49R (IS +0.40 / OOS +0.60); 4R–7R aynı bölge. Yapısal hedef (karşı kutu) işlemlerin
  %97'sinde 2R'den yakın olduğu için genel hedef olarak kullanılamıyor.
  Kâr seviyeleri 1x/2x formasyon boyu (2026-12-16, kullanıcı bulgusu: işlemlerin %90'ı en az 1x boy gidiyor,
  ortanca hareket 4.9x boy): 64R / +0.60R (IS +0.61 / OOS +0.58), 6/8 çeyrek artı; 1R/2R ile 54R, 8/8.
  Stop 1.5R geriden (2026-12-16): 54R / +0.51R (IS +0.49 / OOS +0.54), 1R'de girişe çekme 52R; 1R sonrası en kötü sonuç net 0R.

- Bias 15m yapı (2026-12-18, kullanıcı kararı: Mustafa'nın işlemlerinin aynısı): Mustafa'nın girişi/stopu belli
  112 kripto işleminde, girişten önce paylaşılan 62 kurulumun yönü 15m son yapı kırılımıyla %84 aynı
  (1h %68, 4h %56, 4h EMA50 %66, 3 günlük hareket %53). Eski bias (günlük boşaltılmış bölge / 4h yapı) onun yönünü
  yazı-tura kadar tutuyordu; bot aynı anda ters sinyal veriyordu (APT long / BTC short). Bu değişikliğin kâr geri
  testi yapılmadı; ölçüt Mustafa'nın yönüyle uyum.
- Likidite süpürme (2026-12-19, kullanıcı bulgusu: işlemlerin mantığı ortak): girişine fiyat gelen 120 Mustafa
  işleminin 91'inde (%76) girişte 15m/1h eşit dip/tepe süpürülüp geri alınmış (geri alma medyan 0.3 saat, %80'i
  ≤ 2 saat). Yani nereye girdiğini bu kural açıklıyor. Ama her süpürmeye girmek kaybettiriyor: 3768 giriş, coin
  başına günde 2.6, ort −0.25R (HTF kutu şartıyla −0.28R, kutu ötesi stopla −0.24R); Mustafa'yla eşleşen 136
  girişte bile −0.40R. Mustafa'nın kendi giriş+stopu (2R hedef, 119 işlem) +0.16R, medyan stop %1.55: farkı
  hangi süpürmeyi seçtiği ve stop yeri, ikisi de bu veriden kurala dökülemedi. Kod eklendi, varsayılan KAPALI.
  Grup mesajlarındaki kural (kutuda alıcı/satıcı dengesi; önce lehte 15 dk kapanışla denge görülür, giriş
  sonraki geri çekilmede) taker verisiyle ölçüldü: süpürmeden önceki denge Mustafa'nın seçtiklerini ayırmıyor; geri almadan sonra
  denge onayı (0.55) −0.25R → −0.165R, min stop %1.5 ile −0.125R, %2 ile −0.17R (Mustafa'yla eşleşenler +0.02R).
  Hiçbir varyant artıya geçmedi (stop oranı ~%70).
- Güçlü 4h mumu (2026-12-19, bağımsız kural keşfi, Mustafa'dan değil): 80 coin, 2 yıl, 5m veriyle 6 kural ailesi
  (kırılım+geri test, süpürme, RSI, EMA geri çekilme, güçlü mum, sıkışma) denendi; üç ayrı sette (A 2025, A 2026,
  hiç görülmemiş 40 coin) artı kalan tek aile güçlü mum. Botun kendi kademeli çıkışıyla (1x/2x boy, iz, 5R),
  %0.05 delme dolumu ve komisyonla: gövde 2x / hacim 3x → 1155 işlem, A25 +0.15R, A26 +0.41R, B +0.09R, toplam
  +227R, 8 çeyreğin 6'sı artı. Komşu ayarlar da artı (2x/2x +0.04/+0.28/+0.08; 2.5x/3x +0.18/+0.54/+0.14).
  BTC 4h trendi kuralın parçası: BTC ters yöndeyken aynı sinyaller −0.33/−0.06/−0.32R. Bu yüzden bu kurulumda
  BTC trendi şart (kutu kurulumlarında BTC sadece uyarı kuralı değişmedi).
  Genişletilmiş test (aynı kod, 200 coin, 2020-2026, 5532 işlem): ortalama −0.02R; yıllar 2020 +0.09, 2021 −0.12,
  2022 +0.01, 2023 +0.06, 2024 −0.21, 2025 −0.20, 2026 +0.21. İlk doğrulama sadece 2025-26'ya bakmıştı; kural
  rejime bağlı, kalıcı avantaj yok → Varsayılan KAPALI (MUSTAFA_GUCLU=0). 5m/15m çözünürlük farkı sonucu değiştirmiyor
  (ortak 617 işlemde +0.25R / +0.18R).
- **Tek hacimli kutu kuralı (2026-12-22, kullanıcı kararı; 201 coin, 15m, 2020-2026, komisyonlu, kademeli çıkış):**
  çakışma yok, dürbün + at nalı, kırılım kutuda, fib 0.5 kutuda. Sadece kırılım hacmi şartıyla: eski kural −0.122R (n=8476),
  tek kutu −0.089R (17134), kutu hacmi ≥1.0 −0.086R (9980), ≥1.5 −0.100R (5095), ≥2.0 −0.075R (2789); aynı
  coin/yön/yıl/riskle rastgele giriş −0.01…−0.08R. Bias + doji + eşit seviye filtreleriyle (5m doji yerine 15m..1d, denge
  yok): ≥1.5 −0.162R (441; 2020-23 −0.18, 2024-26 −0.15). Giriş kutunun ortası olursa ≥1.5 −0.072R (3504). Hacim şartı
  sonucu artıya çevirmiyor → GERÇEK PARA YOK, kâğıtta izlenir. Test giriş kodu canlı kodla 2100/2100 aynı.
- **BOS (2026-12-22, kullanıcı kararı; aynı 201 coin testi, kutu hacmi ≥1.5):** filtresiz: yalnız ChoCh −0.100R (n=5095),
  ChoCh ya da BOS −0.110R (6849), yalnız BOS −0.106R (5230), ChoCh sonra BOS şart −0.109R (3701), BOS bacağı son
  salınımdan −0.097R (7517). Filtrelerle: yalnız ChoCh −0.162R (441), ikisi −0.106R (555; BOS girişleri +0.013R n=292,
  t 0.2 = gürültü), yalnız BOS −0.035R (440, t −0.5). Kutunun kendi TF'sinde son yapı BOS ve aynı yönde olması da
  artıya çevirmiyor (−0.067R, n=765). BOS işlem sayısını artırıyor, kural hâlâ zararda → kâğıtta kalır.
- **Doji kutuları (2026-12-22, kullanıcı kararı; kutu hacmi ≥1.5, ChoCh ya da BOS):** botun birebir filtreleri, 5m veri, 80
  coin 2025-26: doji'siz −0.223R (n=210), doji'li −0.125R (400), doji kutuları tek başına −0.074R (207). 200 coin 2020-26,
  filtresiz: −0.110R (6849) → −0.101R (11066), doji kutuları −0.090R (4603); filtrelerle (15m..1d doji) −0.106R (555) →
  −0.055R (1429). Rastgele giriş −0.03…−0.08R. Kayıp küçülüyor, artıya geçmiyor → kâğıtta kalır.
- **Stop çalışması (2026-12-22, H8):** aynı sinyaller, değişen tek şey stop yeri / çıkış. 200 coin 2020-26 filtresiz (n≈11-16 bin):
  şimdiki (en az %1) stop %68, −0.100R; en az %2 → %57, −0.076R (2020-23 −0.049, 2024-26 −0.096; iki dönemde de daha iyi);
  en az %3 → %50, −0.064R; kutunun ötesi → %59, −0.087R; uç+1 ATR → %62, −0.095R; kapanışla stop → %64, −0.126R;
  1R'de girişe çekme → %72, −0.104R; yakın hedef 0.5/1/2R → %36 ama −0.114R (kazançlar küçülür). Yaklaşık filtrelerle
  1422 işlem −0.049R → %2'de 1806 işlem −0.037R. Birebir canlı filtre (80 coin 2025-26): %70 / −0.125R (399) → %56 / +0.018R
  (518, t 0.2). Aynı risk ve çıkışla rastgele girişte de stop oranı aynı düşer (%67 → %56): düşüş giriş seçiminden değil stop
  mesafesinden gelir. Komisyon %1 stopta 0.10R, %2 stopta 0.05R; R'deki iyileşme bununla uyumlu. Sistem hâlâ kanıtlı kârda değil.
- **Dönüş mumu doji (H4c):** kutudaki ucu yapan mum doji ise 200 coin 2020-26 +0.024R (n=813, t 0.4), değilse −0.128R (6036);
  doji kutularında +0.003R (742) / −0.093R (4768); 5m veride +0.004R (176) / −0.114R (1049). Dört ayrı kesitte aynı yön ama
  seviye başa baş, kâr değil. Varsayılan: sadece mesajda işaret.
- Dolum gerçekçiliği (2026-12-18): limit fiyatın seviyeyi %0.05 geçmesi şartıyla 106 işlem +0.35R (değince dolar
  sayılınca +0.41R), %0.1 şartıyla +0.21R. Önceki R sonuçları bu kadar iyimser.

## 2. Algoritma
| # | Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|---|
| 1 | Coin listesi + mumları çek (artımlı önbellek) | Binance klines | Kapanmış mumlar | Veri yok → o coin bu tur atlanır |
| 2 | Yön (bias = yapi15): 15m'de son kırılan pivot (2+2 mum, kapanışla) yönü. Formasyon düşüş diyorsa short, yükseliş diyorsa long | 15m (son 300 mum) | long / short / yok | Veri yok veya kırılım yok → işlem yok |
| 3 | Tek kutu ara: dürbün + at nalı + doji (30m…1w, taze). İki kutunun çakışması ARANMAZ. Kutu hacimli olmalı (H1–H3) | HTF mumlar | Kutu (üst/alt) | Kutu yok / hacimsiz → bekle |
| 4 | Likidite: bölgede ≥2 taze eşit tepe/dip | 5m…1d | sayı | Veri yok veya <2 → emir yok |
| 5 | 5m taze doji şartı | 5m | var/yok | Veri yok veya yok → emir yok |
| 6 | ChoCh ya da BOS kutunun İÇİNDE (LTF eşlemesi, H4–H4b) | LTF mumlar | kırılım | Kutu dışı kırılım → geçersiz |
| 7 | Hacim ≥1.5×, denge > 0 | 15m | geçti/kaldı | Kaldı → emir yok |
| 8 | Giriş fib 0.5 limit, seviye kutunun içinde olmalı; stop uç ±%0.1 (min %1, max %12) | ChoCh bacağı | emir planı | Seviye kutu dışı → sonraki kırılım beklenir; stop sınır dışı → emir yok |
| 9 | Emir + stop borsaya (cüzdan açıksa) | plan | emir id'leri | Stop konamazsa → uyarı + tekrar, pozisyon korumasız kalmaz |
| 10 | Kademeli kâr, 10 gün: formasyon (kutu) boyunun 1 katında 1/3, 2 katında 1/3 kapat (boy yoksa 1R/2R; en az 0.3R), kalan 1/3 genel hedef 5R'de kapanır. Stop R'ye göre kayar: 1R'de −0.5R, 2R'de +0.5R, 3R'de +1.5R… Stop girişe hemen çekilmez: iğneyle girişe dönüp sonra hedefe giden işlem erken kapanmaz | fiyat | kısmi çıkışlar + son çıkış | TP emri konamazsa → sahibe uyarı, sonraki turda tekrar; pozisyon kayan stopla korunur. Stop taşınamazsa → eski stop geri, uyarı |
| 11 | Kayıt + Telegram mesajı | sonuç | csv/json, mesaj | Telegram yok → kayıt yine yazılır |

Tek hacimli kutu kuralı (2026-12-22, kullanıcı kararı; çakışma kuralı kaldırıldı):

| # | Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|---|
| H1 | Formasyon: dürbün, at nalı ve doji (H1b), her TF ayrı (MUSTAFA_FORMASYON=durbun,nal,doji) | HTF kapanmış mumlar | kutu + yön | Formasyon yok → bekle |
| H1b | Doji kutusu: gövde ≤ menzilin %10'u (MUSTAFA_DOJI > 0 ise o oran); kutu iğneden iğneye; yön = sonraki 12 mumda kutunun dışına ilk kapanış (üstü long, altı short); kutu o kapanışta doğar. Hacim = doji mumu / önceki 20 mum | HTF kapanmış mumlar | kutu + yön | 12 mumda kırılmazsa / menzil 0 / hacim yok → kutu yok |
| H2 | Kutu hacmi = formasyonun 4 mumunun ort. hacmi / önceki 20 mumun ort. hacmi | aynı mumlar | oran | 20 mum yok, hacim 0 ya da bozuk → oran yok |
| H3 | Oran ≥ MUSTAFA_KUTU_HACIM (1.5) ise kurulum açılır; 0 = şart kapalı | oran | tek kutu kurulumu | Oran yok / düşük → kurulum yok |
| H4 | Fiyat kutuya döner, kırılan dip/tepe kutunun İÇİNDE ve kapanışla kırılır (ChoCh) | LTF mumlar | kırılım | Uzak kenar kapanışla kırılırsa iptal |
| H4b | BOS da kırılım sayılır (MUSTAFA_KIRILIM=ikisi): kutudaki uçtan SONRA oluşan, kutunun içindeki son dip/tepe (2+2 mum) kapanışla ilk kez kırılır. Aynı mumda ChoCh varsa ChoCh sayılır. choch / bos = yalnız biri | LTF mumlar | kırılım + türü | Pivot yok / kutu dışı / önceki mum zaten kırmış → BOS sayılmaz |
| H4c | Dönüş mumu (kutudaki en uç iğneyi yapan LTF mumu) doji mi (gövde ≤ menzilin %10'u). MUSTAFA_DONUS_DOJI=isaret: mesajda yazar; sart: değilse emir yok; 0: bakılmaz | LTF mumlar | evet/hayır | Bilinmiyor + sart → emir yok |
| H5 | Fib 0.5 = kutudaki uç ile kırılıma kadarki karşı ucun ortası; bu seviye kutunun içinde olmalı | kırılım bacağı | limit seviyesi | Kutu dışında → o kırılım sayılmaz, süre içinde yenisi beklenir |
| H6 | Diğer filtreler, stop, dolum ve kademeli kâr aynen (adım 2, 4–7, 9–11) | — | emir | Biri eksik → emir yok |
| H6b | Kırılım kabul edilince kuralı (fib, fib_ici, kırılım türü) kurulumla saklanır; dolana kadar hep o kuralla hesaplanır | — | sabit giriş/stop | Kayıtta kural yoksa (eski sürüm emri) kayıtlı fib + yalnız ChoCh |
| H8 | Stop = dönüş ucunun %0.1 ötesi; girişe %2'den (MUSTAFA_MIN_RISK) yakınsa %2'ye genişletilir, %12'den uzaksa kurulum yok. Oran kabul edilen kurulumla saklanır (H6b) | uç, giriş | stop | Ayar okunamazsa %2 |
| H7 | Güncelleme: emri verilmemiş eski çakışma kurulumları silinir; hacmi bilinmeyen/yetersiz tek kutular silinip yeniden taranır | kayıtlı durum | temiz liste | Açık işlem ve verilmiş emirlere dokunulmaz |

Kurulum grafiği (GRAFIK=1, varsayılan açık; grafik.py), emir akışını hiç bekletmez:

| # | Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|---|
| C1 | Emir mesajı ve cüzdan emri gittikten SONRA kurulumun kopyası kuyruğa konur (tek işçi, en çok 20 iş) | kurulum + mumlar | iş | Kuyruk dolu → resim atlanır, emir etkilenmez |
| C2 | Bölgede kırılımdan önce doğmuş bütün formasyonlar (test edilmemiş, aynı yönlü) toplanır: dürbün, at nalı, doji kutuları (her TF), eşit tepe/dip, at nalı seviyesi | tarama mumları | liste | Bir TF alınamazsa o TF eksik, resimde yazar |
| C3 | Üst grafik: kutunun kendi zaman dilimi, formasyon mumları 1-4 numaralı, hacmi ve önceki 20 mum ortalaması | HTF mumları | çizim | Formasyon mumları pencerede yoksa üst grafik boş, not düşülür |
| C4 | Alt grafik: dokunuş, uç, kırılan dip/tepe (ChoCh/BOS), fib 0/0.5/1, giriş, stop, hedefler, stopun izleyeceği basamaklar | onay TF mumları | çizim | Mum yetersiz → resim yok, yazılı mesaj zaten gitti |
| C5 | Resmin altındaki yazı (en çok 1024 karakter): ne buldu, neden girdi (her şart değeriyle), diğer formasyonlar, yol ve iz | kayıt | yazı | Bilinmeyen değer yazılmaz, tahmin edilmez; resim gitmezse yazı tek başına gider |
| C6 | İşlem kapanınca aynı grafik gerçek mumlarla: giriş, stopun gerçek basamakları, çıkış, sonuç R | sonuç | resim | Aynı |

Süpürme girişi (MUSTAFA_SUPURME=1, varsayılan kapalı), kutu akışına paralel:

| # | Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|---|
| S1 | Eşit seviye bul (esit_seviyeler, pv 2, fark ≤ %0.1, arada 3..50 mum) | 15m / 1h son 300 mum | seviye, yön, oluşum | Veri yok → o TF bu tur atlanır |
| S2 | Tazelik: oluşumdan beri hiçbir mum seviyenin ötesine geçmemiş | aynı mumlar | takibe al (120 saat) | Süpürülmüş → alınmaz (geç sinyal yok) |
| S3 | Süpürme: onay TF'de (5m / 15m) iğne seviyenin ötesine | onay mumları | uç izlenir | 120 saatte yok → silinir |
| S4 | Geri alma: MUSTAFA_SUPURME_SAAT (12) içinde seviyenin berisinde kapanış | onay mumları | geri alma | Yok → gerçek kırılım, işlem yok |
| S4b | Denge onayı (MUSTAFA_SUPURME_DENGE 0.55): seviyenin berisinde kapanış + son 15 dk taker alış oranı lehte | onay mumları + taker | tetik | Onay yok / taker bilinmiyor → işlem yok |
| S5 | Limit seviyeye, stop uç %0.1 ötesi; risk %0.3..max_risk | tetik | emir | Risk dışı → işlem yok |
| S6 | Geri test 24 onay mumu; dolmadan 1R kaçarsa iptal | onay mumları | pozisyon | İptal mesajı |
| S7 | Bias/denge/doji/eşit/at nalı/hacim/ML filtreleri uygulanmaz; BTC uyarısı, açık işlem sınırları, min risk, geç sinyal kuralı aynen | — | — | — |

Güçlü 4h mumu girişi (MUSTAFA_GUCLU=1 ile açılır, varsayılan kapalı), kutu akışına paralel:

| # | Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|---|
| G1 | Coin ve BTC 4h kapanmış mumları al | son 300 mum | mum listeleri | Veri yok / kapanmamış mum → bu tur kurulum yok |
| G2 | Kapanışı ≤ 12 saat önce olan son 3 mumda güçlü mum ara: gövde > 2x önceki 20 gövde ort., hacim > 3x önceki 20 hacim ort., kapanış önceki 20 mumun en yükseği üstünde (long) / en düşüğü altında (short) | 4h mumlar | yön | < 21 mum / ortalama 0 → yok |
| G3 | Coin trendi: kapanış EMA50'nin doğru tarafında ve EMA50 10 mum öncesine göre aynı yönde | 4h kapanışlar (≥ 61 mum) | evet/hayır | Ters / yatay / az veri → yok |
| G4 | BTC trendi aynı mumda aynı kuralla aynı yön | BTC 4h | evet/hayır | Ters / veri yok → yok |
| G5 | Limit = mumun ortası, stop = mumun ucunun %0.1 ötesi, boy = mum boyu; risk ≤ max_risk | mum | kurulum (seen anahtarı) | Risk dışı → RISK_BUYUK |
| G6 | 5m'de mum kapanışından itibaren 12 saat (144 mum) içinde limite dokunuş = dolum; dolmadan 1R kaçarsa iptal; dolum mumunda stop görülürse STOP | 5m mumlar | pozisyon | İptal (süre / kaçtı) |
| G7 | Çıkış: botun ortak kademeli çıkışı (1x/2x boy, iz süren stop, 5R, en fazla tutma süresi) | 5m mumlar | sonuç R | — |
| G8 | Bias/denge/doji/eşit/at nalı/hacim/ML filtreleri ve "coinde başka bölge tetiklendi" kilidi uygulanmaz; açık işlem sınırları, min risk, geç sinyal kuralı aynen | — | — | — |

Rover girişi (MUSTAFA_ROVER=1 ile açılır, varsayılan KAPALI; sadece kâğıt işlem, cüzdana emir gitmez), kutu akışına paralel.
Kaynak: paylaşılan 264 kripto işleminin ortak kurgusu (rejim, kutu, 15m momentum, sabit stop, 0.5/1/1.5/2R çeyrek kapama).

| # | Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|---|
| R1 | Piyasa genişliği: taranan coinlerden 1h kapanışı EMA200'ün altında olanların oranı (saatte bir) | her coinin son 250 1h mumu | oran 0..1 | < 50 coinde geçerli veri → None, rover kurulumu yok |
| R2 | Rejim: oran ≥ 0.6 → sadece short, ≤ 0.4 → sadece long, arası → işlem yok | oran | yön | None / arada / yön MUSTAFA_YON dışında → yok |
| R3 | Tetik (15m, kapanmış son 2 mum): short için kapanış < EMA20, kapanış < önceki 12 mumun en düşüğü, kapanış − 3 mum önceki kapanış ≤ −1 ATR14 (long ayna) | 15m son 300 mum | tetik mumu | Veri yok / < 30 mum / ATR 0 → yok |
| R4 | Kutu: tetik anında son 72 saatte oluşmuş, aynı yönlü 30m/1h/2h/4h dürbün veya at nalı kutusu ve tetik kapanışı kutunun içinde | taramanın formasyon listesi | evet/hayır | Kutu yok → yok |
| R5 | Limit = tetik kapanışı, stop = kapanış ∓ 6×ATR14(15m); risk ≤ max_risk; min risk kuralı | tetik mumu | kurulum (seen anahtarı) | Risk dışı → RISK_BUYUK / atlandı |
| R6 | 15m'de 2 mum (30 dk) içinde limite dokunuş = dolum; dolmadan 1R kaçarsa iptal; dolum mumunda stop → STOP | 15m mumlar | pozisyon | İptal (süre / kaçtı / veri) |
| R7 | Çıkış: 0.5R, 1R, 1.5R, 2R'de 1/4 kapat; stop girişe ÇEKİLMEZ (BE yok); aynı mumda stop önce sayılır | 15m (+1m) mumlar | sonuç R | — |
| R8 | Bias/denge/doji/eşit/hacim/ML filtreleri, BTC uyarısı ve "coinde başka bölge tetiklendi" kilidi uygulanmaz; açık işlem sınırları, coin başına tek işlem aynen | — | — | — |

Uzun geri test (100 coin, 15m, 2020-2026, maliyet %0.12, sonraki açılıştan giriş): rover 33815 işlem −0.024R (t −4.6),
2020-23 −0.021R, 2024-26 −0.026R; kutusuz aynı tetik −0.012R; kutu içinde rastgele an −0.009R. Kurgu rastgeleden iyi
DEĞİL → varsayılan kapalı (katalog 61). Açılırsa yalnız kâğıt işlem olarak izlenir.

Draco modu (MUSTAFA_DRACO=1 ile açılır, varsayılan KAPALI; sadece kâğıt işlem, cüzdana emir gitmez), kutu akışına paralel.
Amaç: az stop, yüksek isabet. Kaynak: paylaşılan kripto botunun kuralları (25 işlem sınırı, coin ve yön başına 2, yön dengesi,
yakın hedef, geniş stop) + 2020-23 verisinde seçilen stop/hedef, trend şartı ve "alınmayacak işlem" elemesi (D3b).

| # | Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|---|
| D1 | Tetik: ana modelin kutu kurulumu kutunun içinde ChoCh/BOS kapanışı verdi (H1-H5; coin kilidinden sonra, bias/denge/doji/eşit/ML ve ana modelin açık işlem sınırından ÖNCE) | kurulum + onay TF mumları | tetik mumu | Tetik yok → yok |
| D2 | Kutu hacmi ≥ 1.5 ve kırılım mumu hacmi ≥ 1.5 (önceki 96 mum) | kurulum, mumlar | evet/hayır | Hacim bilinmiyor / düşük → yok |
| D3 | Güçlü trend, üçü birden işlem yönünde: coin 4h kapanışı EMA200'ün ötesinde, BTC 4h aynı, piyasa genişliği ≥ 0.6 (coinlerin en az %60'ı 1h EMA200'ün o tarafında) | 4h mumlar (600), saatlik genişlik | evet/hayır | Veri yok / < 200 mum / bayat (mum 2 periyottan, genişlik 1 saatten eski) → yok |
| D3b | Eleme: trend yürüyor ama kaçmamış. (1) coin 4h EMA50'den işlem yönünde en az %4 uzakta, (2) günlük EMA50'den en fazla %20 uzakta, (3) piyasa ısısı < 0.22. Isı = bütün coinlerde her 4 saatte bir sanal giriş (stop %12, hedef 0.35R, 1h mum); son 14 günde girilip son 7 günde kapananların ortalama R'si, yöne göre, saatte bir | 4h (600), günlük (300) ve 1h (350) mumlar | evet/hayır | Veri yok / az mum (günlük < 32) / bayat / sanal işlem < 500 → yok |
| D4 | Yer var mı: açık Draco < 25, aynı coin + yön < 2, \|long − short\| ≤ 7 | açık Draco işlemleri | evet/hayır | Yer yok → sinyal atlanır (sıraya alınmaz), günlük özette sayılır |
| D5 | Giriş: o anki 1m kapanış fiyatından piyasa girişi; tetik mumu kapanışından en geç 15 dk sonra | 1m mumlar | giriş fiyatı | 1m verisi yok / 3 dk'dan eski / geç kalındı → yok |
| D6 | Stop = max(%12, 1.05 × kırılımın doğal stop mesafesi), hedef = 0.25R (stop %12 ise fiyatta %3), tamamı kapanır, stop taşınmaz | giriş, uç iğne | pozisyon | Mesafe > %15 → yok |
| D7 | Takip: 1m (yoksa 15m) mum; aynı mumda stop ve hedef → stop sayılır; 14 günde kapanmazsa piyasadan kapatılır | mumlar | sonuç R (komisyon dahil) | Kapalı kalınan süre mumlarla kapatılamıyorsa (> 10 gün) işlem doğrulanamaz: sayılmadan silinir, mesaj gider |
| D8 | Kayıt ayrı dosyaya (canli_draco_mustafa.csv), istatistik ayrı; ana modelin işlem sınırı, istatistiği, ders ve ML verisine karışmaz | sonuç | satır + mesaj | — |

Uzun test (200 coin, 15m, 2020-2026, maliyet %0.1, D1-D7'nin aynısı; bütün eşikler 2020-23'te seçildi, 2024-26'da sınandı):

| | 2020-23 işlem | isabet | stop | işlem başı | 2024-26 işlem | isabet | stop | işlem başı |
|---|---|---|---|---|---|---|---|---|
| Elemesiz, hedef 0.35R (önceki ayar) | 1563 | %74.7 | %23.0 | +0.014R | 1615 | %73.1 | %24.3 | −0.006R |
| **Elemeli (D3b), hedef 0.25R** | 184 | %85.9 | %11.4 | **+0.087R** (t 2.7) | 229 | %86.9 | %12.2 | **+0.082R** (t 2.5) |
| Aynısı, +%0.1 ek masraf | 184 | | | +0.079R | 229 | | | +0.074R |
| D3b'nin elediği işlemler (0.35R) | 1447 | %74.2 | %23.4 | +0.006R | 1535 | %73.4 | %23.8 | −0.001R |

En büyük düşüş 5R, toplam +35R (6.5 yıl, yılda ~65 işlem). Başabaş için ~%81 isabet gerekir.
Sağlamlık: 120 komşu eşik birleşiminin 120'si de 2024-26'da artıda (kutu hacmi ≥ 1 havuzu, 0.35R; ortalama +0.073R); 0.35R
hedefle 2021-26 yıllarının hepsi artıda (2020'de 7 işlem, −0.04R). Kutusuz, aynı trend şartındaki girişlerde de çalışıyor
(her 4 saatte bir, 0.35R): 2020-23 +0.088R (63997, t 4.1), 2024-26 +0.091R (78266, t 3.3); elenenler +0.008R / −0.015R.
Yani avantaj kutudan değil bu elemeden geliyor; kutu sinyali aynı trendde rastgele girişle yaklaşık aynı.
Sınırlar: coin listesi bugünün büyük coinleri (listeden çıkanlar yok), işlemler aynı haftalarda kümelenir, 2024-26 verisine bu
projede daha önce de bakıldı. Bu yüzden önce kâğıtta doğrulanır: varsayılan kapalı ve sadece kâğıt.

D3 + D3b elemesi ana modelde de denendi, EKLENMEDİ (200 coin, ana modelin fib 0.5 limiti, en az %2 stop, kademeli çıkışı;
eşikler Draco'dakiyle aynı): elemesiz −0.046R (2020-23) / −0.093R (2024-26); elemeyle −0.180R (88 işlem) / −0.038R (136). Kural ana
modelin bias + eşit tepe/dip filtreleriyle birlikte 200 coinde 6.5 yılda 18 işlem bırakıyor.
Neden: kural birkaç günlük trend devamını seçiyor, dar stop bu süreyi taşıyamıyor. Kutusuz, kurala uyan anlarda 1R hedefle işlem
başı (2020-23 / 2024-26): stop %2 −0.006 / +0.028R, %5 +0.103 / +0.147R, %8 +0.161 / +0.187R, %12 +0.182 / +0.174R.
Draco'da uzak hedef de EKLENMEDİ: bot tetiğiyle 1R +0.265 / +0.108R (t 2.5 / 1.2) ama stop %28 / %36, 2025 ekside; geniş havuzda
(kutu hacmi ≥ 1) 2R ve 3R 2024-26'da ekside. İki havuzda ve iki dönemde de t ≥ 2.4 kalan tek ayar stop %12 + hedef 0.25R.

BTC ters yönde ise işlem engellenmez: sadece uyarı verilir, cüzdanda risk yarıya iner.

## 3. Hata kataloğu
Durum: ✅ önlem + test · ⚠️ önlem var, test yok · ❌ eksik

| # | Kategori | Hata | Önlem | Test | Durum |
|---|---|---|---|---|---|
| 1 | Veri | Kapanmamış mumla karar (geleceği görme) | Sadece kapanmış mum | test_structure::test_no_lookahead | ✅ |
| 2 | Veri | Filtre verisi gelmedi, filtre atlanıp emir açıldı | fail-closed: None → emir yok | (canlı kod yolu) | ⚠️ |
| 3 | Limit | Ağırlık sınırı aşımı (2400/dk) | Bütçe 1200/dk + başlık eşiği | test_hiz_siniri::test_agirlik_butcesi | ✅ |
| 4 | Limit | 429 sonrası ısrar → 418 IP ban | Ortak yasak süresi, tüm istekler durur | test_418…, test_429… | ✅ |
| 5 | Limit | Her taramada tüm mumları baştan çekmek | Artımlı önbellek | test_mum_onbellegi_artimli | ✅ |
| 6 | Zaman | Saat farkı (-1021) | Sunucu saatine eşitle, 1 tekrar | (cüzdan kodu) | ⚠️ |
| 7 | Ayar | Ayar göçü her sürümde tekrar çalışır | Sürümlü, tek seferlik adımlar | test_ayar_goc (4 test) | ✅ |
| 8 | Ayar | Güncellemede `.env` / `canli_*` üstüne yazılır | README uyarısı | — | ⚠️ kullanıcıya bağlı |
| 9 | Emir | Emir zaman aşımı ama borsada açılmış | clientOrderId ile sorgula, takibe al | test_emir_zaman_asimi_* | ✅ |
| 10 | Emir | Çift stop / stop hiç yok | Sorgula, yoksa koy | test_stop_zaman_asimi…, test_elle_silinen_stop… | ✅ |
| 11 | Emir | Kısmi dolumda korumasız pozisyon | Kısmi dolumda stop konur | test_kismi_dolumda_stop_konur | ✅ |
| 12 | Emir | Aynı coinde ikinci emir, günlük zarar aşımı | Engelle | test_ayni_coin_ikinci_emir_yok… | ✅ |
| 13 | Emir | Hassasiyet / min tutar | Borsa bilgisine göre yuvarla, küçükse atla | test_kucuk_bakiye_atlanir | ✅ |
| 14 | Emir | Aşırı kaldıraç | Üst sınıra düşür | test_kaldirac_cok_yuksekse… | ✅ |
| 15 | Güvenlik | Çekim izni açık anahtar | Bağlantı testinde uyarı | (baglanti_testi) | ⚠️ |
| 16 | Güvenlik | Anahtar dosyada açık metin | DPAPI şifreleme | test_anahtar_kaydet_oku | ✅ |
| 17 | Güvenlik | Token/sohbet repoya sızması | Commit yok kuralı (repo public) | — | ⚠️ kural |
| 18 | Yeniden başlatma | Botun bilmediği pozisyon | Açılışta bildir, dokunma | test_acilista_yabanci_pozisyon… | ✅ |
| 19 | Eşzamanlılık | İki pencere aynı Telegram'ı dinler | Kilit dosyası | — | ⚠️ |
| 20 | Acil | Her şeyi hemen kapatma | /acil, /devam | test_acil_durdurma… | ✅ |
| 21 | Mod | Gerçek mod yanlışlıkla açık | Onaysız kapalı | test_gercek_mod_onaysiz_kapali | ✅ |
| 22 | Test↔canlı | Kayma, komisyon, dolmayan limit | Demo mod ile ölçülecek | canli_islemler csv analizi | ❌ canlı veri bekleniyor |
| 24 | Dosya | Windows'ta durum dosyası kilitli (panel okuyor / antivirüs / OneDrive) → `PermissionError [WinError 5]`, tur yarıda kalır | `guvenli_dosya.atomik_yaz`: sürece özel tmp, fsync, ~3 sn artan beklemeyle tekrar; olmazsa tur çökmez, durum bellekte kalır, sonraki turda yazılır; 3 tur üst üste olmazsa sahibe uyarı | test_guvenli_dosya (4 test) | ✅ |
| 25 | Eşzamanlılık | Aynı klasörde iki bot aynı durum dosyasına yazar (son yazan kazanır) | Geçici dosyalar artık çakışmaz; tek kopya kilidi yok | — | ❌ eksik |
| 26 | Çıkış | Aynı mumda hem kâr seviyesi hem stop | Stop önce sayılır (kötümser) | test_kenar::test_kademe_ayni_mum_stop_once | ✅ |
| 27 | Çıkış | 10 gün dolunca kısmi kârlar unutulup R yanlış yazılır | `kalan_kapat`: alınan kâr + kalan oran × hareket | test_kenar::test_kademe_sure_kismi_kar_sayilir | ✅ |
| 28 | Yeniden başlatma | Kısmi kâr durumu kaybolur, TP iki kez sayılır | Durum `s.extra` (kn, kar, best, trail) içinde, mum mum devam | test_kenar::test_kademe_parca_parca_ayni_sonuc | ✅ |
| 29 | Emir | Borsada 1R/2R TP emri konamadı (ağ, hassasiyet) | Uyarı + her turda tekrar (en çok 5); pozisyon closePosition stopuyla korunur | test_cuzdan::test_kademe_tp_konamazsa_tekrar, test_kademe_1r_2r_kar_emirleri_ve_kayan_stop | ✅ |
| 30 | Emir | Adet 3'e bölünemeyecek kadar küçük | TP emri konmaz, tamamı kayan stopla; sahibe bilgi | test_cuzdan::test_kademe_kucuk_adet_tp_yok | ✅ |
| 32 | Çıkış | Genel hedef ile kayan stop aynı mumda | Stop önce sayılır | test_kenar::test_kademe_genel_hedefte_kalan_kapanir | ✅ |
| 33 | Çıkış | 1R görüp girişe dönen işlem BE'de kapanır, sonra fiyat hedefe gider | Stop 1R'de −0.5R (IZ_GERI=1.5), girişe 2R'den sonra geçer | test_kenar::test_kademe_girise_donus_stoplamaz_geri_1_5, test_kademe_1r_sonrasi_en_kotu_net_sifir | ✅ |
| 34 | Çıkış | Formasyon boyu bilinmiyor / çok küçük (seviye girişe yapışık) | Boy 0 → 1R/2R; en az 0.3R, artan sıra | test_kenar::test_kademe_boy_yoksa_1r_2r_ve_kucuk_boy_en_az_0_3r | ✅ |
| 35 | Yeniden başlatma | Sürüm değişince açık işlemin kâr seviyeleri kayar | Seviyeler ilk anda s.extra['kar_seviye']'ye yazılır; eski açık işlem eski seviyede kalır | test_kenar::test_kademe_eski_acik_islem_seviyesi_degismez | ✅ |
| 36 | Test↔canlı | Kâğıt ve borsa farklı seviyede kâr alır | Cüzdan aynı fonksiyonu (kar_seviyeleri) kullanır | test_cuzdan::test_kademe_formasyon_boyu_tp_fiyatlari | ✅ |
| 31 | Test↔canlı | Kâğıt 1R'yi saydı ama borsadaki limit dolmadı (iğne değip döndü) | Kâğıt sonucu ile borsa farkı Demo'da ölçülecek | — | ⚠️ |
| 37 | Veri | 15m bias verisi alınamadı | _bias None döner → emir yok (fail-closed) | test_bias15::test_bias_veri_yoksa_none_emir_yok | ✅ |
| 38 | Ayar | Bias yanlış zaman diliminden (1d/4h) okunur | yapi15 sadece 15m mumu çeker | test_bias15::test_bias_yapi15_15m_mumdan, test_yapi_yonu_15m_yukari_asagi | ✅ |
| 39 | Ayar / güncelleme | Eski .env bosyapi'de kalır | AYAR_GOC 20261218: bosyapi → yapi15 bir kez; sonra bilerek seçilen değer korunur | test_ayar_goc::test_bosyapi_yapi15e_gecer, test_yapi15_sonrasi_bilincli_bosyapi_korunur | ✅ |
| 40 | Kullanıcı | 15m kırılım henüz yok (yatay) | Yön 0 → işlem yok | test_bias15::test_yapi_yonu_15m_yukari_asagi | ✅ |
| 41 | Sayısal / test↔canlı | Süpürme girişi geri testte zararda (−0.25R) | Varsayılan kapalı; açmak bilinçli ayar | test_supurme::test_varsayilan_kapali | ✅ |
| 42 | Veri | Süpürme TF verisi alınamadı | O TF atlanır, hata listesine yazılır, kurulum açılmaz | test_supurme::test_tarama_veri_yoksa_kurulum_yok | ✅ |
| 43 | Yeniden başlatma / geç sinyal | Bot kapalıyken süpürülmüş eski seviyeden emir | Sadece taze seviye alınır; seen anahtarı tekrar açmaz | test_supurme::test_tarama_supurulmus_seviye_alinmaz, test_tarama_taze_seviye_alinir_tek_sefer | ✅ |
| 44 | Veri | Süpürme sonrası fiyat geri gelmiyor (gerçek kırılım) | Geri alma yoksa işlem yok | test_supurme::test_geri_alma_yoksa_islem_yok | ✅ |
| 45 | Sayısal | Süpürme ucu seviyeye çok yakın (dar stop) | Risk < %0.3 → RISK_BUYUK, işlem yok | test_supurme::test_risk_kucukse_islem_yok | ✅ |
| 46 | Ayar | MUSTAFA_SUPURME_TFS / _SAAT yazım hatası | Hatalı parça atlanır, uyarı; sayı aralık dışıysa varsayılan | test_supurme::test_sup_tfleri_hatali_parca, test_sayi_aralik | ✅ |
| 48 | Veri | Taker hacmi bilinmiyor (-1) ya da hacim 0 | Denge onayı verilmez → işlem yok | test_supurme::test_denge_taker_yoksa_onay_yok | ✅ |
| 49 | Sayısal | Geri alma var ama satıcılar baskın (long) | Onay beklenir; lehte kapanış gelmezse işlem yok | test_supurme::test_denge_onayi_bekler | ✅ |
| 47 | Ayar | Süpürme kurulumuna kutu filtreleri (bias vb.) uygulanır | `sup` dalı filtreleri atlar | Tekrar oynatma (4 coin, 8 gün) | EKSİK (birim test yok) |
| 50 | Veri / ağ | Coin ya da BTC 4h verisi alınamadı | Kurulum açılmaz, hata listesine yazılır | test_guclu::test_tarama_veri_yoksa_kurulum_yok | ✅ |
| 51 | Saat | Kapanmamış 4h mumu sinyal sayılır | Açılış + 4h > şimdi olan mum atılır | test_guclu::test_kapanmamis_mum_sayilmaz | ✅ |
| 52 | Sayısal | < 21 mum, ortalama gövde/hacim 0, EMA için < 61 mum | Sinyal yok | test_guclu::test_az_veri_sinyal_yok | ✅ |
| 53 | Test↔canlı | BTC ters yöndeyken sinyal (geri testte −0.3R) | BTC 4h trendi şart; BTC verisi yoksa kurulum yok | test_guclu::test_btc_ters_kurulum_yok | ✅ |
| 54 | Yeniden başlatma | Aynı mum iki kez / bot kapalıyken eski mumdan geç emir | seen anahtarı; 12 saatten eski mum alınmaz; geç sinyal kuralı | test_guclu::test_tarama_tek_sefer, test_eski_mum_alinmaz | ✅ |
| 55 | Veri | Limit dolmadan fiyat 1R kaçtı / 12 saatte gelmedi | İptal, işlem yok | test_guclu::test_kacarsa_iptal, test_sure_dolarsa_iptal | ✅ |
| 56 | Sayısal | Dolum mumunda stop da görüldü | STOP (iyimser sayılmaz) | test_guclu::test_dolum_mumunda_stop | ✅ |
| 57 | Sayısal | Stop max_risk'ten geniş | RISK_BUYUK, işlem yok | test_guclu::test_risk_buyukse_islem_yok | ✅ |
| 58 | Ayar | MUSTAFA_GUCLU_GOVDE / _HACIM yazım hatası | sayi(): aralık dışı → varsayılan, uyarı | test_guclu::test_ayar_varsayilan | ✅ |
| 59 | Veri | 5m verisi kurulumun başlangıcını kapsamıyor | Doğrulanamaz → iptal (fail-closed) | test_guclu::test_veri_kapsamazsa_iptal | ✅ |
| 60 | Test↔canlı | Geri test dolumu %0.05 delme istedi; canlı limit dokunuşta dolabilir | Bilinen fark: dokunuşta dolanlar daha zayıf işlemler; tekrar oynatmayla izlenecek | — | EKSİK (ölçüm canlıda) |
| 61 | Test↔canlı | Kısa dönemde (2 yıl) doğrulanan kural uzun dönemde (7 yıl) zararda: rejime bağlı kural canlıda para kaybeder | Kural en az 2020-2026 ve 200 coinde sınanmadan varsayılan açılmaz; güçlü mum varsayılan kapalı | test_guclu::test_ayar_varsayilan | ✅ |
| 62 | Test↔canlı | Belgedeki kârlılık ölçümü canlı kodla tekrarlanmıyor (106 işlem +0.47R ↔ canlı kod 352 işlem −0.20R) | Ölçümler canlı fonksiyonlarla ve tekrar oynatmayla yapılır; gerçek para modu ayrıca CUZDAN_ONAY=1 ister | (araştırma: canlı kod tekrar oynatma) | ✅ uyarı belgede; strateji kârlı değil |
| 63 | Ayar | MUSTAFA_FORMASYON=durbun mustafa modelinde etkisiz: at nalı kutularıyla da işlem açılıyor (%21) | Yok; sadece dürbünle sonuç daha kötü (−0.24R), bu yüzden düzeltme kârı artırmaz | — | EKSİK |
| 64 | Veri / ağ | Genişlik için yeterli coin verisi yok (ağ, yasak, yeni liste) | < 50 geçerli coin → genişlik None → rover kurulumu yok | test_rover::test_genislik_az_coin_none | ✅ |
| 65 | Sayısal | EMA200 için < 200 mum, ATR 0, < 30 15m mumu | O coin genişlikte sayılmaz; tetik yok | test_rover::test_genislik_az_mum_sayilmaz, test_tetik_az_veri | ✅ |
| 66 | Saat | Kapanmamış 15m mumu tetik sayılır / bot kapalıyken eski tetikten geç emir | Sadece kapanmış mum; kapanışı 30 dk'dan eski tetik alınmaz | test_rover::test_kapanmamis_ve_eski_tetik | ✅ |
| 67 | Yeniden başlatma | Aynı tetik iki kez kurulum açar | seen anahtarı rov:coin:mum:yön | test_rover::test_tarama_tek_sefer | ✅ |
| 68 | Ayar | MUSTAFA_ROVER yazım hatası / kutu TF'leri MUSTAFA_TFS'ten çıkarılmış | "1" dışı her değer kapalı; kutu yalnız taranan TF'lerden, yoksa kurulum yok | test_rover::test_ayar_varsayilan_kapali | ✅ |
| 69 | Test↔canlı | Geri test sonraki açılıştan piyasa girişi; canlı tetik kapanışına limit (30 dk) | Boşlukla kaçan dolmaz (iptal); fark kâğıt kayıtla izlenir | test_rover::test_limit_dolar_kacarsa_iptal | ✅ (fark ölçümü canlıda) |
| 70 | Test↔canlı | Cüzdan kendi TP merdivenini kurar (rover 0.5..2R, BE yok ile uyuşmaz) → gerçek emir yanlış yönetilir | Rover kurulumu cüzdana gitmez (kâğıt) | test_rover::test_cuzdan_rover_emri_vermez | ✅ |
| 71 | Sayısal | BE kapalıyken TP sonrası stop: kalan parçalar −1R sayılmalı | manage_hedefler(hedef_be=False): kalan × −1R | test_rover::test_be_yok_tp_sonrasi_stop | ✅ |
| 72 | Test↔canlı | Kurgu 2020-2026'da rastgeleden kötü (−0.024R) | Varsayılan kapalı; açılırsa kâğıt | test_rover::test_ayar_varsayilan_kapali | ✅ |
| 73 | Veri | Kutu hacmi hesaplanamaz (yeni coin, < 24 mum, hacim 0/NaN) → hacimsiz kutu hacimli sanılır | kutu_hacmi None döner, kurulum açılmaz | test_hacimli_kutu::test_kutu_hacmi_veri_yok, ::test_hacimsiz_kutu_acilmaz | ✅ |
| 74 | Veri | Büyük TF'lerde çekilen mum 20 + 4'ten az kalıp geçerli kutu elenir | TF başına en az 60 mum | test_hacimli_kutu::test_en_az_60_mum | ✅ |
| 75 | Sayısal | Fib 0.5 seviyesi kutunun dışında kalır (bacak kutudan taşmış) | Params.fib_ici: seviye kutu dışındaysa kırılım sayılmaz | test_hacimli_kutu::test_fib_kutu_disi_emir_yok | ✅ |
| 76 | Yeniden başlatma | Kayıtta bekleyen eski çakışma kurulumu yeni sürümde emir verir | _kutu_kurali_eski: emri verilmemişse silinir | test_hacimli_kutu::test_eski_cakisma_silinir | ✅ |
| 77 | Yeniden başlatma | Güncelleme açık işlemi / verilmiş emri siler | Pozisyonda ya da "emir" bildirilmişse dokunulmaz | test_hacimli_kutu::test_acik_isleme_dokunulmaz | ✅ |
| 78 | Ayar | Eski .env'deki MUSTAFA_FIB=0.618 / MUSTAFA_FORMASYON=durbun yeni kuralı ezer | ayar_goc 20261222 bir kez çevirir; sonradan bilerek seçilen korunur | test_ayar_goc::test_hacimli_kutu_gocu | ✅ |
| 79 | Kullanıcı hatası | Hacim/fib ayarı harf, virgül ya da aralık dışı → bot açılmaz | sayi(): varsayılana döner, uyarı yazar; panel aralığı denetler | test_hacimli_kutu::test_ayarlar | ✅ |
| 81 | Sayısal | Aynı BOS seviyesi her mumda yeniden "kırıldı" sayılır, geç giriş olur | Önceki kapanış seviyenin berisinde olmalı (ilk kırılım) | test_bos::test_bos_sadece_ilk_kirilim | ✅ |
| 82 | Veri | Seri başında pivot penceresi eksi sıraya düşer, yanlış pivot | Pivot sırası ≥ 2 şartı | test_bos::test_bos_seri_basi | ✅ |
| 83 | Ayar | MUSTAFA_KIRILIM yanlış yazılır | Uyarı + "ikisi" | test_bos::test_ayar | ✅ |
| 84 | Yeniden başlatma | Ayar/sürüm değişince verilmiş, dolmamış emrin girişi yeni kurala göre kayar; borsadaki emirle uyuşmaz | Kural kurulumda saklanır (_kural_sabitle) | test_bos::test_verilmis_emrin_kurali_degismez | ✅ |
| 85 | Veri | Doji kutusu yönü belli olmadan (dışına kapanış gelmeden) ya da gelecek mumla açılır | Oluşum = kırılım mumunun kapanışı; kırılım yoksa kutu yok | test_doji_kutu::test_yon_ve_olusum, ::test_kirilmayan_doji_yok | ✅ |
| 86 | Eşzamanlılık | Aynı kapanışta aynı TF'de doji ve dürbün: tek anahtar biri diğerini siler | Doji anahtarı/ilk kaydı ayrı (":doji") | test_doji_kutu::test_ayni_anda_durbun_ve_doji | ✅ |
| 87 | Veri | Fiyatı hiç oynamayan coin (menzil 0) ya da hacimsiz mum doji sanılır | menzil > 0 ve hacim oranı şart | test_doji_kutu::test_bozuk_mumlar | ✅ |
| 88 | Test↔canlı | Doji kutuları kapalı/ayrı test edilen rover girişini değiştirir | Rover'a doji kutusu verilmez | test_doji_kutu::test_rover_doji_gormez | ✅ |
| 89 | Ayar | Eski .env'de MUSTAFA_FORMASYON=durbun,nal → doji hiç aranmaz; başka modellerde "doji" yazılır | ayar_goc 20261222b bir kez çevirir; diğer modeller doji'yi yok sayar | test_doji_kutu::test_ayar, ::test_ayar_goc | ✅ |
| 90 | Veri | Dönüş mumu bilgisi yokken "sart" açık: şart sağlandı sanılır | Bilgi yok = doji değil → emir yok | test_doji_kutu::test_donus_doji_sarti | ✅ |
| 91 | Ayar | MUSTAFA_DONUS_DOJI yanlış yazılır | Uyarı + "isaret" | test_doji_kutu::test_donus_doji_ayari | ✅ |
| 92 | Kurulum | matplotlib yok (eski exe) → bot çöker | İçe aktarma korumalı; bir kez uyarı, yazılı mesaj sürer | test_grafik::test_matplotlib_yok | ✅ |
| 92b | Veri | Aynı iğneli iki mumdan doji olmayanı işaretlenir | Gövde ≤ %10 şartı da aranır | test_grafik::test_doji_yeri_govdeye_bakar | ✅ |
| 93 | Eşzamanlılık | Çizim/gönderim emri geciktirir ya da ana döngüyü çökertir | Emirden sonra, ayrı işçi, bütün hatalar yakalanır | test_grafik::test_hata_emri_etkilemez | ✅ |
| 94 | Ağ / limit | Telegram resmi reddeder, 429, ağ kopar | 429'da bekle, 2 deneme, sonra vazgeç; hata fırlatmaz | test_grafik::test_resim_gonderimi | ✅ |
| 95 | Eşzamanlılık | Çok sinyalde kuyruk ve bellek şişer | En çok 20 bekleyen iş | test_grafik::test_kuyruk_siniri | ✅ |
| 96 | Test↔canlı | Resimde kırılımdan SONRA doğan formasyon "neden" gibi görünür | Sadece kırılım anına kadar doğanlar listelenir | test_grafik::test_gelecek_formasyon_yok | ✅ |
| 97 | Sayısal | Resimdeki iz basamakları botun gerçek stopundan farklı | Basamaklar manage_yarim ile aynı formül, testte karşılaştırılır | test_grafik::test_iz_basamaklari | ✅ |
| 98 | Veri | Az mum, düz fiyat, dolmamış/bozuk mum çizimi çökertir | Alt sınırlar; çizilemiyorsa None | test_grafik::test_az_ve_duz_mum | ✅ |
| 99 | Yeniden başlatma | En az stop ayarı değişince borsadaki eski emrin stopu bottan ayrışır | Oran kurulumla saklanır; eski kayıtta kayıtlı stop korunur | test_stop_mesafesi::test_verilmis_emrin_stopu_degismez | ✅ |
| 100 | Ayar | MUSTAFA_MIN_RISK bozuk / "2" (yüzde sanılmış) yazılır | 0–0.05 dışı → uyarı + 0.02 | test_stop_mesafesi::test_ayar | ✅ |
| 101 | Test↔canlı | Kanıtlanmamış Draco modu kendiliğinden açılır | Yalnız MUSTAFA_DRACO tam "1" ise açık | test_draco::test_ayar_varsayilan_kapali | ✅ |
| 102 | Sırlar / para | Draco işlemi gerçek borsaya emir gönderir | Kayıt doğrudan kâğıt pozisyon açar; cüzdan "draco" kaydını ayrıca reddeder | test_draco::test_cuzdan_draco_emri_vermez, ::test_step_ucta_uca | ✅ |
| 103 | Veri | Coin/BTC 4h, genişlik ya da 1m verisi yok, eksik ya da bayat: trend doğrulanamaz | İşlem açılmaz | test_draco::test_veri_yoksa_islem_yok, ::test_ema_uzaklik | ✅ |
| 104 | Saat | Bot geç açılır, eski tetikten girilir | Tetik kapanışından 15 dk sonra giriş yok | test_draco::test_gec_tetik | ✅ |
| 105 | Eşzamanlılık | Aynı tetik her dakika yeniden işlem açar / aynı coin çok kez açılır | "seen" anahtarı coin+tetik+yön; coin+yön en fazla 2 | test_draco::test_ayni_tetik_bir_kez, ::test_portfoy_siniri | ✅ |
| 106 | Limit | Tek yöne yığılma, sınırsız işlem | 25 / 2 / yön farkı 7 | test_draco::test_portfoy_siniri | ✅ |
| 107 | Eşzamanlılık | Draco açıkları ana modelin işlem sınırını doldurur (ya da tersi) | İki sayım ayrı | test_draco::test_sinirlar_ayri | ✅ |
| 108 | Test↔canlı | Yüksek isabetli Draco sonuçları gerçek cüzdan şartını (100 işlem, +0.10R) ya da ML/ders verisini bozar | Ayrı dosya, ayrı istatistik; ders kaydı yok | test_draco::test_kayit_ayri_dosya | ✅ |
| 109 | Sayısal | Sıfır/ters risk, aşırı uzak doğal stop | Stop en az %12, > %15 ise işlem yok | test_draco::test_stop_mesafesi | ✅ |
| 110 | Yeniden başlatma | Ayar kapatılır ya da sürüm değişir: açık işlem sahipsiz kalır ya da hedefi kayar | Takip kayda bakar (ayara değil); hedef kayıtta saklı | test_draco::test_ayar_kapaninca_takip_surer | ✅ |
| 111 | Veri | Bot 10 günden uzun kapalı kaldı: aradaki stop görülmez, işlem kârlı sanılır | Boşluk varsa işlem sayılmadan silinir + mesaj | test_draco::test_veri_boslugu | ✅ |
| 113 | Veri | Isı ya da EMA50 uzaklığı hesaplanamaz / bayat / az örnek: aşırı kaçmış fiyattan girilir | İşlem açılmaz | test_draco::test_veri_yoksa_islem_yok, ::test_isi_az_ornek | ✅ |
| 114 | Test↔canlı | Isı hesabı gelecekteki mumu ya da henüz kapanmamış sanal işlemi sayar | Yalnız kapanmış 1h mumlar; sonuçlanmayan sayılmaz; testte elle hesapla karşılaştırılır | test_draco::test_isi_elle_hesap | ✅ |
| 112 | Kullanıcı | Yüksek isabet "kâr ediyor" sanılır | Mesajlarda isabetle birlikte toplam R ve başabaş uyarısı | test_draco::test_mesajlar | ✅ |
| 80 | Test↔canlı | Kural 2020-2026 testinde zararda (kutu hacmi ≥1.5: 5095 işlem −0.10R; filtrelerle 441 işlem −0.16R) | Kâğıt üstünde izlenir, CUZDAN_MOD kapalı/demo kalır | uzun test (scratch), otomatik test yok | ⚠️ kural zararda |
| 23 | Ağ | fapi / Telegram bu geliştirme ortamından erişilemiyor | Kullanıcı bilgisayarında Demo ile doğrulanır | — | ❌ doğrulanmadı |

## 4. Güvenli taraf kuralları
- Veri yok / eksik → o coinde emir yok.
- Şüpheli emir durumu → önce borsaya sor, sonra karar ver; körlemesine tekrar emir yok.
- IP yasağı → tüm Binance istekleri durur, süre bitince devam.
- Stop konamıyorsa → sahibe uyarı + tekrar deneme.

## 5. Test
`python -m pytest -q tests` (223 test).
