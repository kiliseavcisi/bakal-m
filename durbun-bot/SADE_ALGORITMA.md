# Sade kurgu — algoritma ve hata kataloğu

Botun varsayılan ve paneldeki tek motoru (`sade.py`). Eski modeller (`canli_test.py`) repoda durur, panelde yoktur.

**Tek cümle:** üst zaman diliminde formasyon → fiyat kutuya döner → kutunun içinde alt dilim kırılımı → onay hareketinin fib 0.5 seviyesine (kutunun içine) limit → stop içerideki son iğnenin ötesi → 3 TP.

## Adımlar

| # | Adım | Girdi | Çıktı | Başarısız olursa |
|---|---|---|---|---|
| A1 | Coin listesi: hacme göre ilk TOP_N vadeli coin, 6 saatte bir yenilenir | Binance | liste | Eski liste kullanılır; hiç yoksa tur atlanır |
| A2 | Üst dilim formasyonu (4h, 6h, 12h, 1d, 1w), son 7 kapanmış mumda: dürbün (K-K-Y-Y), at nalı (K-Y-K-Y, 4. mum 3.'yü yutar), doji (gövde ≤ %10) | kapanmış mumlar | kutu (alt, üst), yön (doji: yönsüz) | Coin/dilim atlanır, sayılır |
| A3 | Kutu içi kırılım (ChoCh), alt dilimde (4h→15m, 6h/12h/1d→1h, 1w→4h): formasyon kapandıktan sonra en çok 6 üst mum içinde fiyat kutuya değer; kutunun içindeki son swing tepesi (short'ta dibi; iki yanında 2'şer mum) kapanışla kırılır. Doji'de yönü bu kırılım verir | alt mumlar | yön, içerideki son iğne, iğneden sonraki en uç fiyat (kırılım mumu dahil) | Kutunun uzak kenarı kapanışla kırılırsa formasyon iptal |
| A3b | Büyük kutu baz: seçili dilimlerden daha büyük olanların en çok 6 mumluk, bozulmamış kutuları içinde giriş fiyatını kapsayan en büyüğü bulunur. O kutu içeriden kırılmadan (A3) küçük kutudan emir yok; kırıldıktan sonra yalnız onun yönünde emir var. Aynı anda gelen sinyallerde büyük dilim önce işlenir | A3-A4, büyük dilim mumları | izin var/yok | Büyük dilim verisi alınamadı → emir yok |
| A4 | Emir: içerideki son iğne ile kırılım hareketinin ucu arasının fib 0.5'ine limit; seviye kırılım mumunun kapanışında sabitlenir ve kutunun içinde olmalı. Sinyal en çok 15 dk eski, fiyat hâlâ seviyenin doğru tarafında | A3 | giriş fiyatı | Seviye kutunun dışında / geç / fiyat geri dönmüş → emir yok |
| A5 | Stop: kutuya dönüşten beri en uç iğne + nefes payı (alt dilim ATR14'ün yarısı); en az %1 (darsa genişletilir), en çok %12 | A3 | stop, 1R | > %12 → emir yok |
| A6 | Hedef: TP1/TP2/TP3 = 1R/2R/3R, her birinde 1/3 kapanır; stop taşınmaz | A5 | seviyeler | – |
| A7 | ⭐ işareti (eleme): coin ve BTC 4h EMA200'ün işlem yönünde + coin 4h EMA50'den en az %4, günlük EMA50'den en çok %20 uzakta + piyasa ısısı < 0.22 + kutu ve kırılım hacmi ≥ 1.5 | 4h, 1d, 1h mumlar | ⭐ var/yok | Veri yok / bayat → ⭐ yok |
| A8 | Yer: aynı coinde grup (⭐ / ⭐'sız) başına 1 kayıt, grup başına en çok 20 | açık kayıtlar | emir | Yer yok → atlanır, günlük özette sayılır |
| A9 | Takip (dakikada bir, 1m mumla): dolum (fiyat kenarı %0.05 geçince) → aynı mumda önce stop → TP'ler. Emir 10 üst mum, işlem 20 gün geçerli | 1m mumlar | sonuç R | Veri yok → o tur atlanır, kaldığı mumdan sürer |
| A10 | Kayıt + mesaj + (cüzdan açıksa) borsa emri. **Borsaya sadece ⭐ işlemler gider** | A4-A9 | CSV, Telegram | Yazılamazsa sahibine uyarı |

`SADE_ISLEM=yildizli` seçilirse ⭐'sız işlemler hiç açılmaz.

## Geçmiş test

**Bu giriş (kutu içi, fib 0.5, büyük kutu baz, 2026-12-22j) ⭐ elemesiyle birlikte ölçülmedi.** Kural kullanıcının tarifiyle kondu; sonuç kâğıtta izlenecek.
Bilinenler: benzer kutu içi girişler eski modelde elemesiz 2020-2026'da eksiydi (`ALGORITMA.md` 1. bölüm).

Önceki giriş (kutudan çıkınca kenara limit, stop formasyonun ucu; 200 coin, komisyon %0.1, grup başına en çok 20 kayıt):

| | 2020-23 işlem | işlem başı | 2024-26 işlem | işlem başı |
|---|---|---|---|---|
| Çıplak (hepsi) | 6158 | −0.032R (t −1.6) | 4255 | −0.027R (t −1.1) |
| ⭐ (A7) | 472 | +0.136R (t 1.4) | 605 | +0.231R (t 2.7) |

Bu sayılar yeni giriş için geçerli değildir. ⭐ hacim şartı iki dönem de görülerek eklenmişti.

## Hata kataloğu

| # | Alan | Hata | Önlem | Test (`tests/test_sade.py`) |
|---|---|---|---|---|
| 1 | Veri | Kapanmamış mumla formasyon/kırılım | Yalnız kapanmış mumlar | test_kapanmamis_mum |
| 2 | Veri | Mum eksik / az / fiyat bozuk | Bir kez daha denenir, olmazsa coin atlanır, diğerleri sürer | test_anlik_kopma_tekrar_denenir, test_veri_yok_coin_atlanir |
| 3 | Veri | ⭐ verisi yok ya da bayat | ⭐ verilmez, borsaya gitmez | test_yildiz_veri_yoksa_yok |
| 4 | Ağ | Tek coinde hata bütün taramayı durdurur | Coin bazında yakalanır; %20'den çoğu hatalıysa sahibine saatte bir uyarı | test_veri_yok_coin_atlanir |
| 5 | Limit/ban | Binance 429/418 | `data.py` bütün istekleri durdurur; tarama kesilir, sonra tekrar denenir | test_ban_taramayi_keser |
| 6 | Saat | Geç fark edilen sinyal | 15 dakikadan eskiyse emir yok | test_gec_sinyal |
| 7 | Saat | Bilgisayar uykudan kalkar | Takip kaldığı mumdan sürer (gerekirse 15m mumla) | test_uyku_sonrasi_takip |
| 8 | Ayar | Yanlış TP / dilim / coin sayısı | Geçersizse varsayılan, log'a yazılır | test_ayar_hatali |
| 9 | Sırlar | Token log'a/ekrana düşer | Log'a token yazılmaz; anahtar DPAPI ile saklanır | test_token_loga_yazilmaz |
| 10 | Yeniden başlatma | Aynı sinyal iki kez | `gorulen` anahtarı durum dosyasında | test_ayni_sinyal_bir_kez |
| 11 | Yeniden başlatma | Durum dosyası bozuk | Yedeğe alınır, temiz başlanır, sahibine haber | test_bozuk_durum |
| 12 | Eşzamanlılık | İki bot aynı klasörde | İşletim sistemi dosya kilidi; ikinci bot başlamaz | test_iki_bot |
| 13 | Eşzamanlılık | Panel durum dosyasını yarım okur | Atomik yazma | test_guvenli_dosya |
| 14 | Sayısal | Stop sıfır / ters / aşırı | %1–%12 dışına çıkamaz | test_stop_sinirlari |
| 15 | Sayısal | Aynı mumda stop ve TP | Önce stop sayılır | test_ayni_mumda_once_stop |
| 16 | Test↔canlı | Bot testten farklı davranır | Bot kodu geçmiş anlarda bağımsız yazılmış ikinci bir kodla karşılaştırıldı: 26 coinde 5037/5037 kurulum aynı, 12595 anda fazladan sinyal 0 (2026-12-22; büyük kutu kuralı A3b bu karşılaştırmada yok, birim testleri var) | elle tekrar oynatma (2026-12-22) |
| 17 | Test↔canlı | Kâğıt stopu sabit, borsa TP1'de girişe çekiyor | `tur=sade` için cüzdan stopu taşımaz | test_cuzdan_stop_tasimaz |
| 18 | Kullanıcı | Eski bottan borsada pozisyon kaldı | Açılışta sahibine liste; bot dokunmaz | test_eski_pozisyon_uyarisi |
| 19 | Kullanıcı | Zararlı bölüm gerçek parayla açılır | Borsaya sadece ⭐ gider | test_borsaya_sadece_yildizli |
| 20 | Mesaj | Grafik çizilemez | Yazı olarak gider | test_grafik_hatasi |
| 21 | Veri | Listeden kalkan coinde açık kayıt | 3 gün veri gelmezse kayıt silinir, sahibine haber; borsa kaydı kapatılır | test_veri_gelmeyen_kayit |
| 22 | Eşzamanlılık | Borsada süre dolunca kapatma başarısız | `kapat` işareti, her turda yeniden denenir | test_cuzdan_sure_doldu_tekrar_dener |
| 23 | Kullanıcı | Panelde yanlış ayar | Kaydedilmez, alanın altında yazar | test_panel_ayar_kontrol |
| 24 | Veri | Formasyondan önceki dip/tepe ya da kutu dışı seviye kırılım sanılır | Kırılan tepe ve fib seviyesi kutunun içinde olmalı; kutuya dönmeden kırılım sayılmaz | test_seviye_kutu_icinde, test_fib_kutu_disinda |
| 26 | Veri | Dolara sabit coin (RWUSD gibi) taranır, anlamsız emir | Adı USD ile biten coinler listeden çıkar | test_dolar_coinleri_yok |
| 25 | Kullanıcı | Kural değişti, eski girişin sonuçları yenisiyle toplanır (gerçek hesap şartı yanlış açılır) | Eski sonuç dosyası arşivlenir, eski kuralla açılmış kayıt kapanınca bildirilir ama sayılmaz; sayaç sıfırdan başlar | test_eski_sonuclar_arsivlenir, test_eski_kural_kaydi_sayilmaz |
| 27 | Mantık | Küçük kutudan büyük kutuya ters işlem | A3b: büyük kutu yön vermeden ya da ters yönde emir yok | test_buyuk_yon, test_buyuk_kutu_baz |
| 28 | Ağ | Büyük dilimin verisi alınamaz, kural sessizce atlanır | Emir verilmez, coin hatalı sayılır | test_buyuk_kutu_verisi_yoksa_emir_yok |
