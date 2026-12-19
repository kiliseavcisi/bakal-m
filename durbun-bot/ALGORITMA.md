# Mehmet modeli (MODEL=mustafa) — Algoritma ve Hata Kataloğu

Kural ayrıntıları ve sayılar: `FORMUL.md`. Bu belge akışı ve hataları tutar.

## 1. Amaç ve ölçüt
- Az ama sağlam işlem: ort. R ≥ +0.5, stop oranı ≤ %40, toplam R ≥ 78 (2 yıl, 80 coin geri test).
- Şu anki geri test (2026-12-15, kademeli kâr): 106 işlem, +0.47R, 50R, işlemlerin %62'si kârla kapanır, 8/8 çeyrek artı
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
- Dolum gerçekçiliği (2026-12-18): limit fiyatın seviyeyi %0.05 geçmesi şartıyla 106 işlem +0.35R (değince dolar
  sayılınca +0.41R), %0.1 şartıyla +0.21R. Önceki R sonuçları bu kadar iyimser.

## 2. Algoritma
| # | Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|---|
| 1 | Coin listesi + mumları çek (artımlı önbellek) | Binance klines | Kapanmış mumlar | Veri yok → o coin bu tur atlanır |
| 2 | Yön (bias = yapi15): 15m'de son kırılan pivot (2+2 mum, kapanışla) yönü. Formasyon düşüş diyorsa short, yükseliş diyorsa long | 15m (son 300 mum) | long / short / yok | Veri yok veya kırılım yok → işlem yok |
| 3 | Dürbün kutusu ara (30m…1w, taze) | HTF mumlar | Kutu (üst/alt) | Kutu yok → bekle |
| 4 | Likidite: bölgede ≥2 taze eşit tepe/dip | 5m…1d | sayı | Veri yok veya <2 → emir yok |
| 5 | 5m taze doji şartı | 5m | var/yok | Veri yok veya yok → emir yok |
| 6 | ChoCh kutunun İÇİNDE (LTF eşlemesi) | LTF mumlar | kırılım | Kutu dışı kırılım → geçersiz |
| 7 | Hacim ≥1.5×, denge > 0 | 15m | geçti/kaldı | Kaldı → emir yok |
| 8 | Giriş fib 0.618 limit, stop uç ±%0.1 (min %1, max %12) | ChoCh bacağı | emir planı | Stop sınır dışı → emir yok |
| 9 | Emir + stop borsaya (cüzdan açıksa) | plan | emir id'leri | Stop konamazsa → uyarı + tekrar, pozisyon korumasız kalmaz |
| 10 | Kademeli kâr, 10 gün: formasyon (kutu) boyunun 1 katında 1/3, 2 katında 1/3 kapat (boy yoksa 1R/2R; en az 0.3R), kalan 1/3 genel hedef 5R'de kapanır. Stop R'ye göre kayar: 1R'de −0.5R, 2R'de +0.5R, 3R'de +1.5R… Stop girişe hemen çekilmez: iğneyle girişe dönüp sonra hedefe giden işlem erken kapanmaz | fiyat | kısmi çıkışlar + son çıkış | TP emri konamazsa → sahibe uyarı, sonraki turda tekrar; pozisyon kayan stopla korunur. Stop taşınamazsa → eski stop geri, uyarı |
| 11 | Kayıt + Telegram mesajı | sonuç | csv/json, mesaj | Telegram yok → kayıt yine yazılır |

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
| 23 | Ağ | fapi / Telegram bu geliştirme ortamından erişilemiyor | Kullanıcı bilgisayarında Demo ile doğrulanır | — | ❌ doğrulanmadı |

## 4. Güvenli taraf kuralları
- Veri yok / eksik → o coinde emir yok.
- Şüpheli emir durumu → önce borsaya sor, sonra karar ver; körlemesine tekrar emir yok.
- IP yasağı → tüm Binance istekleri durur, süre bitince devam.
- Stop konamıyorsa → sahibe uyarı + tekrar deneme.

## 5. Test
`python -m pytest -q tests` (96 test).
